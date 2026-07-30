import os
import sys
import threading

import customtkinter as ctk
from tkinter import messagebox

from .. import config
from .. import updater


class UpdateDialog(ctk.CTkToplevel):
    """
    UpdateInfo bilen açylýar;
    - Öň ýüklene faýl bar bolsa okamaly/dowam etmeli.
    - Ýükleme wagty Pause/Resume goldawy.
    - Ýüklenip tamamlanansoň "🛠 Gursa (Täzele)" düwmesi çykyp, bashlanan ýerinde çalyşýar.
    """

    def __init__(self, master, update_info: "updater.UpdateInfo"):
        super().__init__(master)
        self.update_info = update_info
        self.cancel_event = threading.Event()
        self.pause_event = threading.Event()  # set bolsa -> Pause (duruzyldy)
        self.download_thread = None
        self.downloaded_path = None
        self.is_finished = False

        self.title("Täzelenme elýeterli")
        self.geometry("460x370")
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()

        self._build_ui()
        self._check_existing()

        # Penjirani ekranyň ortasyna golaý ýerleşdir
        self.update_idletasks()
        x = master.winfo_x() + (master.winfo_width() // 2) - (self.winfo_width() // 2)
        y = master.winfo_y() + (master.winfo_height() // 2) - (self.winfo_height() // 2)
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    # ------------------------------------------------------------------
    def _check_existing(self):
        is_complete, existing_bytes = updater.check_existing_update(self.update_info)
        self.downloaded_path = updater.get_update_dest_path()
        if is_complete:
            self.is_finished = True
            self.progress.set(1.0)
            self.status_label.configure(
                text="✅ Täzelenme faýly eýýäm doly ýüklendi!", text_color="#1f8b4c"
            )
            self._show_install_button()
        elif existing_bytes > 0:
            total_size = self.update_info.asset_size
            pct = (existing_bytes / total_size) if total_size else 0
            mb_down = existing_bytes / (1024 * 1024)
            mb_total = (total_size / (1024 * 1024)) if total_size else 0
            self.progress.set(pct)
            self.status_label.configure(
                text=f"Öňki bölekleýin ýükleme bar ({mb_down:.1f} / {mb_total:.1f} MB). Dowam etdirip bilersiňiz."
            )
            self.update_btn.configure(text="⬇ Dowam etdir")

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

        self.btn_row = ctk.CTkFrame(self, fg_color="transparent")
        self.btn_row.pack(fill="x", padx=20, pady=(0, 20))

        self.cancel_btn = ctk.CTkButton(
            self.btn_row, text="Ýatyr", width=90,
            fg_color="#3a3a3a", hover_color="#4a4a4a",
            command=self._on_cancel,
        )
        self.cancel_btn.pack(side="left")

        self.pause_btn = ctk.CTkButton(
            self.btn_row, text="⏸ Duruz", width=90,
            fg_color="#3a3a3a", hover_color="#4a4a4a",
            command=self._toggle_pause,
        )
        # Başda duruz düwmesi görünmeýär (diňe ýükleme başlanda çykýar)

        self.update_btn = ctk.CTkButton(
            self.btn_row, text="⬇ Täzelenmäni ýükle", width=170,
            fg_color="#1f8b4c", hover_color="#166a3a",
            command=self._on_action_click,
        )
        self.update_btn.pack(side="right")

    # ------------------------------------------------------------------
    def _on_action_click(self):
        if self.is_finished:
            self._apply_install()
        else:
            self._start_download()

    def _toggle_pause(self):
        if self.pause_event.is_set():
            # Häzir paused -> Dowam etdirýäris
            self.pause_event.clear()
            self.pause_btn.configure(text="⏸ Duruz")
            self.status_label.configure(text="Ýüklenýär...")
        else:
            # Häzir running -> Duruzýarys
            self.pause_event.set()
            self.pause_btn.configure(text="▶ Dowam et")
            self.status_label.configure(text="⏸ Duruzylyp dur...")

    def _on_cancel(self):
        self.cancel_event.set()
        self.pause_event.clear()
        self.destroy()

    # ------------------------------------------------------------------
    def _start_download(self):
        self.update_btn.configure(state="disabled", text="Ýüklenýär...")
        self.cancel_btn.configure(text="Bes et")
        self.pause_btn.pack(side="left", padx=(8, 0))
        self.pause_btn.configure(state="normal", text="⏸ Duruz")
        self.pause_event.clear()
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
                self.update_info,
                progress_callback=on_progress,
                cancel_event=self.cancel_event,
                pause_event=self.pause_event,
            )
        except Exception as e:
            err_msg = str(e)
            if not self.cancel_event.is_set():
                self.after(0, lambda msg=err_msg: self._on_download_error(msg))
            return

        self.after(0, lambda: self._on_download_finished(new_path))

    def _update_progress(self, pct: float, mb_down: float, mb_total: float):
        if not self.pause_event.is_set():
            self.progress.set(pct)
            if mb_total:
                self.status_label.configure(
                    text=f"Ýüklenýär... {pct*100:.0f}%  ({mb_down:.1f} / {mb_total:.1f} MB)"
                )
            else:
                self.status_label.configure(text=f"Ýüklenýär... {mb_down:.1f} MB")

    def _on_download_error(self, message: str):
        if self.pause_btn.winfo_ismapped():
            self.pause_btn.pack_forget()
        self.status_label.configure(text=f"❌ Ýalňyşlyk: {message[:80]}")
        self.update_btn.configure(state="normal", text="⬇ Täzeden synanyş")
        self.cancel_btn.configure(text="Ýap")

    def _on_download_finished(self, new_path: str):
        self.downloaded_path = new_path
        self.is_finished = True
        self.progress.set(1.0)
        self.status_label.configure(text="✅ Täzelenme üstünlikli ýüklendi!", text_color="#1f8b4c")
        self._show_install_button()

    def _show_install_button(self):
        if self.pause_btn.winfo_ismapped():
            self.pause_btn.pack_forget()
        self.cancel_btn.configure(text="Ýap")
        self.update_btn.configure(
            state="normal",
            text="🛠 Gursa (Täzele)",
            fg_color="#1f8b4c",
            hover_color="#166a3a",
            command=self._apply_install,
        )

    def _apply_install(self):
        if not self.downloaded_path or not os.path.isfile(self.downloaded_path):
            messagebox.showerror("Ýalňyşlyk", "Täzelenme faýly tapylmady. Täzeden ýükläň.")
            return

        if getattr(sys, "frozen", False):
            self.status_label.configure(text="🚀 Programma täzelenip, gaýtadan başlaýar...")
            self.update_idletasks()
            updater.apply_update_and_restart(self.downloaded_path)
        else:
            messagebox.showinfo(
                "Ýükleme tamamlandy",
                ".py rejiminde awtomatik çalyşyp bolmaýar.\n\n"
                f"Täze faýl şu ýerde:\n{self.downloaded_path}\n\n"
                "Programmany ýapyp, öňki .exe-iň ýerine bu faýly el bilen goýuň "
                "(ýa-da .exe wersiýasynda ulanyň).",
            )
            self.destroy()

