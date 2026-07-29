"""Täzelenme barlanaýanda/tapylanda görkezilýän Toplevel dialog penjiresi."""

import sys
import threading

import customtkinter as ctk
from tkinter import messagebox

from .. import config
from .. import updater


class UpdateDialog(ctk.CTkToplevel):
    """
    UpdateInfo bilen açylýar; "Täzele" basylsa - ýüklemäni başladyp,
    progress bar görkezýär, tamamlanansoň (exe rejiminde) programmany
    awtomatik täzeleýär we gaýtadan başladýar.
    """

    def __init__(self, master, update_info: "updater.UpdateInfo"):
        super().__init__(master)
        self.update_info = update_info
        self.cancel_event = threading.Event()
        self.download_thread = None

        self.title("Täzelenme elýeterli")
        self.geometry("440x360")
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()

        self._build_ui()

        # Penjirani ekranyň ortasyna golaý ýerleşdir
        self.update_idletasks()
        x = master.winfo_x() + (master.winfo_width() // 2) - (self.winfo_width() // 2)
        y = master.winfo_y() + (master.winfo_height() // 2) - (self.winfo_height() // 2)
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    # ------------------------------------------------------------------
    def _build_ui(self):
        ctk.CTkLabel(
            self, text="🚀 Täze wersiýa elýeterli!",
            font=ctk.CTkFont(size=18, weight="bold")
        ).pack(pady=(20, 4))

        ctk.CTkLabel(
            self,
            text=f"Häzirki wersiýa: {config.APP_VERSION}   →   Täze wersiýa: {self.update_info.version}",
            font=ctk.CTkFont(size=13),
        ).pack(pady=(0, 10))

        notes_frame = ctk.CTkFrame(self)
        notes_frame.pack(fill="both", expand=True, padx=20, pady=(0, 10))

        ctk.CTkLabel(
            notes_frame, text="Näme täzelendi:", anchor="w",
            font=ctk.CTkFont(size=12, weight="bold")
        ).pack(fill="x", padx=10, pady=(8, 2))

        notes_box = ctk.CTkTextbox(notes_frame, height=110)
        notes_box.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        notes_box.insert("1.0", self.update_info.notes or "(Beýany goşulmandyr)")
        notes_box.configure(state="disabled")

        self.progress = ctk.CTkProgressBar(self)
        self.progress.set(0)
        self.progress.pack(fill="x", padx=20, pady=(0, 4))

        self.status_label = ctk.CTkLabel(
            self, text="", font=ctk.CTkFont(size=11), text_color="gray"
        )
        self.status_label.pack(fill="x", padx=20, pady=(0, 10))

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=(0, 20))

        self.cancel_btn = ctk.CTkButton(
            btn_row, text="Ýatyr", width=100,
            fg_color="#3a3a3a", hover_color="#4a4a4a",
            command=self._on_cancel,
        )
        self.cancel_btn.pack(side="left")

        self.update_btn = ctk.CTkButton(
            btn_row, text="⬇ Täzele", width=140,
            fg_color="#1f8b4c", hover_color="#166a3a",
            command=self._start_download,
        )
        self.update_btn.pack(side="right")

    # ------------------------------------------------------------------
    def _on_cancel(self):
        self.cancel_event.set()
        self.destroy()

    # ------------------------------------------------------------------
    def _start_download(self):
        self.update_btn.configure(state="disabled", text="Ýüklenýär...")
        self.cancel_btn.configure(text="Bes et")
        self.status_label.configure(text="Başlaýar...")

        self.download_thread = threading.Thread(target=self._download_worker, daemon=True)
        self.download_thread.start()

    def _download_worker(self):
        def on_progress(downloaded: int, total: int):
            pct = (downloaded / total) if total else 0
            mb_down = downloaded / (1024 * 1024)
            mb_total = (total / (1024 * 1024)) if total else 0
            self.after(0, lambda: self._update_progress(pct, mb_down, mb_total))

        try:
            new_path = updater.download_update(
                self.update_info, progress_callback=on_progress, cancel_event=self.cancel_event
            )
        except Exception as e:
            err_msg = str(e)  # 'e' except blokdan çykansoň pozulýar, şoň üçin öňünden saklaýarys
            if not self.cancel_event.is_set():
                self.after(0, lambda msg=err_msg: self._on_download_error(msg))
            return

        self.after(0, lambda: self._on_download_finished(new_path))

    def _update_progress(self, pct: float, mb_down: float, mb_total: float):
        self.progress.set(pct)
        if mb_total:
            self.status_label.configure(
                text=f"Ýüklenýär... {pct*100:.0f}%  ({mb_down:.1f} / {mb_total:.1f} MB)"
            )
        else:
            self.status_label.configure(text=f"Ýüklenýär... {mb_down:.1f} MB")

    def _on_download_error(self, message: str):
        self.status_label.configure(text=f"❌ Ýalňyşlyk: {message[:80]}")
        self.update_btn.configure(state="normal", text="⬇ Täzeden synanyş")
        self.cancel_btn.configure(text="Ýap")

    def _on_download_finished(self, new_path: str):
        self.progress.set(1.0)

        if getattr(sys, "frozen", False):
            self.status_label.configure(text="✅ Ýüklendi. Programma täzelenip, gaýtadan başlaýar...")
            self.update_idletasks()
            self.after(600, lambda: updater.apply_update_and_restart(new_path))
        else:
            self.status_label.configure(text="✅ Ýüklendi.")
            messagebox.showinfo(
                "Ýükleme tamamlandy",
                ".py rejiminde awtomatik çalyşyp bolmaýar.\n\n"
                f"Täze faýl şu ýerde: {new_path}\n\n"
                "Programmany ýapyp, öňki .exe-iň ýerine bu faýly el bilen goýuň "
                "(ýa-da .exe wersiýasyny ulanyň).",
            )
            self.destroy()
