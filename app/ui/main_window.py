"""Esasy programma penjiresi (App klasy)."""

import concurrent.futures
import os
import threading
import webbrowser
from pathlib import Path

import customtkinter as ctk
from tkinter import filedialog, messagebox

from .. import config
from .. import updater
from ..download_task import DownloadTask
from ..ffmpeg_utils import FFMPEG_AVAILABLE, QUALITY_OPTIONS
from ..tray import TrayManager, tray_available
from .update_dialog import UpdateDialog

try:
    import yt_dlp
except ImportError:
    yt_dlp = None

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title(f"{config.APP_NAME}  v{config.APP_VERSION}")
        self.geometry(config.WINDOW_SIZE)
        self.minsize(*config.WINDOW_MIN_SIZE)

        self.out_dir = str(Path.home() / "Downloads")
        self.executor = None
        self._executor_workers = None
        self.active_tasks = []

        self.tray = TrayManager(on_show=self._on_tray_show, on_exit=self._on_tray_exit)

        self._build_ui()

        # Programma açylanda awtomatik täzelenme barlagy (arka fonda, sessiz)
        self.after(1200, lambda: self._check_for_updates(manual=False))

    # ------------------------------------------------------------------
    def _build_ui(self):
        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(20, 10))

        title_col = ctk.CTkFrame(header, fg_color="transparent")
        title_col.pack(side="left")

        ctk.CTkLabel(
            title_col, text=f"🎬 {config.APP_NAME}",
            font=ctk.CTkFont(size=24, weight="bold")
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_col, text="Çalt, köp-linkli we sazlanyp bolýan ýükleýji",
            font=ctk.CTkFont(size=12), text_color="gray"
        ).pack(anchor="w")

        # Sag tarap: worker slider + täzelenme barlag düwmesi
        right_col = ctk.CTkFrame(header, fg_color="transparent")
        right_col.pack(side="right")

        top_right_row = ctk.CTkFrame(right_col, fg_color="transparent")
        top_right_row.pack(anchor="e")

        self.update_btn = ctk.CTkButton(
            top_right_row, text="🔄 Täzelenmäni barla", width=170, height=26,
            fg_color="#3a3a3a", hover_color="#4a4a4a",
            command=lambda: self._check_for_updates(manual=True),
        )
        self.update_btn.pack(anchor="e")

        self.worker_value_label = ctk.CTkLabel(
            right_col, text=f"⚡ Worker: {config.DEFAULT_WORKERS}",
            font=ctk.CTkFont(size=13, weight="bold")
        )
        self.worker_value_label.pack(anchor="e", pady=(8, 0))

        self.worker_slider = ctk.CTkSlider(
            right_col, from_=config.MIN_WORKERS, to=config.MAX_WORKERS_LIMIT,
            number_of_steps=config.MAX_WORKERS_LIMIT - config.MIN_WORKERS,
            width=180, command=self._on_worker_change,
        )
        self.worker_slider.set(config.DEFAULT_WORKERS)
        self.worker_slider.pack(anchor="e", pady=(4, 0))

        # URL giriş meýdany
        input_frame = ctk.CTkFrame(self)
        input_frame.pack(fill="x", padx=24, pady=10)

        input_header_row = ctk.CTkFrame(input_frame, fg_color="transparent")
        input_header_row.pack(fill="x", padx=12, pady=(12, 4))

        ctk.CTkLabel(
            input_header_row,
            text="Wideo linkleri (her setirde bir link, birnäçesini goýup bilersiňiz):",
            anchor="w",
        ).pack(side="left")

        btn_row = ctk.CTkFrame(input_header_row, fg_color="transparent")
        btn_row.pack(side="right")

        ctk.CTkButton(
            btn_row, text="📋 Paste", width=80, height=26,
            fg_color="#3a3a3a", hover_color="#4a4a4a",
            command=self._paste_urls,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            btn_row, text="🗑 Clear", width=80, height=26,
            fg_color="#3a3a3a", hover_color="#4a4a4a",
            command=self._clear_urls,
        ).pack(side="left")

        self.url_box = ctk.CTkTextbox(input_frame, height=90)
        self.url_box.pack(fill="x", padx=12, pady=(0, 2))
        self.url_box.bind("<KeyRelease>", self._update_link_counter)

        self.link_counter_label = ctk.CTkLabel(
            input_frame, text="0 link ýazyldy", anchor="e",
            font=ctk.CTkFont(size=11), text_color="gray"
        )
        self.link_counter_label.pack(fill="x", padx=12, pady=(0, 8))

        options_row = ctk.CTkFrame(input_frame, fg_color="transparent")
        options_row.pack(fill="x", padx=12, pady=(0, 12))

        ctk.CTkLabel(options_row, text="Hil:").pack(side="left", padx=(0, 6))
        self.quality_var = ctk.StringVar(value=list(QUALITY_OPTIONS.keys())[0])
        self.quality_menu = ctk.CTkOptionMenu(
            options_row, values=list(QUALITY_OPTIONS.keys()), variable=self.quality_var, width=180
        )
        self.quality_menu.pack(side="left", padx=(0, 20))

        self.folder_btn = ctk.CTkButton(
            options_row, text="📁 Ýatda saklanjak ýer saýla", command=self._choose_folder, width=200
        )
        self.folder_btn.pack(side="left")

        self.download_btn = ctk.CTkButton(
            options_row, text="⬇ Ýüklemäni başlat", command=self._start_downloads,
            fg_color="#1f8b4c", hover_color="#166a3a", width=160
        )
        self.download_btn.pack(side="right")

        self.folder_label = ctk.CTkLabel(
            input_frame, text=f"Ýatda saklanjak ýer: {self.out_dir}",
            anchor="w", font=ctk.CTkFont(size=11), text_color="gray"
        )
        self.folder_label.pack(fill="x", padx=12, pady=(0, 10))

        # Ýükleme sanawy (her wideo üçin setir)
        list_header_row = ctk.CTkFrame(self, fg_color="transparent")
        list_header_row.pack(fill="x", padx=24, pady=(10, 4))

        ctk.CTkLabel(
            list_header_row, text="Ýükleme ýagdaýy", font=ctk.CTkFont(size=15, weight="bold")
        ).pack(side="left")

        ctk.CTkButton(
            list_header_row, text="🧹 Sanawy arassala", width=140, height=26,
            fg_color="#3a3a3a", hover_color="#4a4a4a",
            command=self._clear_finished_rows,
        ).pack(side="right")

        self.scroll_frame = ctk.CTkScrollableFrame(self)
        self.scroll_frame.pack(fill="both", expand=True, padx=24, pady=(0, 20))

        if yt_dlp is None:
            messagebox.showerror(
                "Kitaphana ýok",
                "yt-dlp kitaphanasy tapylmady.\nTerminalda şuny işlediň:\n\npip install yt-dlp",
            )

        if not FFMPEG_AVAILABLE:
            warn_row = ctk.CTkFrame(self, fg_color="transparent")
            warn_row.pack(fill="x", padx=24, pady=(0, 10))

            warn = ctk.CTkLabel(
                warn_row,
                text=(
                    "⚠ ffmpeg tapylmady (ne PATH-da, ne-de gapdaldaky 'ffmpeg' papkasynda) — "
                    "diňe taýýar (progressive) formatlar elýeterli, MP3 öçürildi."
                ),
                text_color="#e0a020",
                font=ctk.CTkFont(size=11),
                wraplength=560,
                justify="left",
            )
            warn.pack(side="left", fill="x", expand=True)

            ctk.CTkButton(
                warn_row, text="📥 ffmpeg ýükle (Google Drive)", width=190, height=26,
                fg_color="#e0a020", hover_color="#b7801a", text_color="black",
                command=lambda: webbrowser.open(config.FFMPEG_DOWNLOAD_URL),
            ).pack(side="right", padx=(10, 0))

    # ------------------------------------------------------------------
    # Täzelenme (update) barlagy
    # ------------------------------------------------------------------
    def _check_for_updates(self, manual: bool):
        if manual:
            self.update_btn.configure(state="disabled", text="🔄 Barlanýar...")

        def worker():
            info = updater.check_for_update()
            self.after(0, lambda: self._on_update_check_done(info, manual))

        threading.Thread(target=worker, daemon=True).start()

    def _on_update_check_done(self, info, manual: bool):
        if manual:
            self.update_btn.configure(state="normal", text="🔄 Täzelenmäni barla")

        if info is not None:
            UpdateDialog(self, info)
        elif manual:
            messagebox.showinfo(
                "Täzelenme ýok",
                f"Iň soňky wersiýany ulanýarsyňyz (v{config.APP_VERSION}).",
            )
        # awtomatik barlagda täzelenme tapylmasa - hiç zat görkezilmeýär (sessiz)

    # ------------------------------------------------------------------
    def _on_worker_change(self, value):
        workers = int(round(value))
        self.worker_value_label.configure(text=f"⚡ Worker: {workers}")

    # ------------------------------------------------------------------
    def _paste_urls(self):
        try:
            clip = self.clipboard_get()
        except Exception:
            messagebox.showinfo("Bellik", "Clipboard-da tekst tapylmady.")
            return
        if not clip.strip():
            return
        current = self.url_box.get("1.0", "end").strip()
        combined = (current + "\n" + clip.strip()) if current else clip.strip()
        self.url_box.delete("1.0", "end")
        self.url_box.insert("1.0", combined.strip() + "\n")
        self._update_link_counter()

    # ------------------------------------------------------------------
    def _clear_urls(self):
        self.url_box.delete("1.0", "end")
        self._update_link_counter()

    # ------------------------------------------------------------------
    def _update_link_counter(self, event=None):
        raw = self.url_box.get("1.0", "end").strip()
        count = len([u for u in raw.splitlines() if u.strip()])
        label = "1 link ýazyldy" if count == 1 else f"{count} link ýazyldy"
        self.link_counter_label.configure(text=label if count else "0 link ýazyldy")

    # ------------------------------------------------------------------
    def _clear_finished_rows(self):
        still_active = []
        for task in self.active_tasks:
            if task.is_active():
                still_active.append(task)
            else:
                try:
                    task.row["frame"].destroy()
                except Exception:
                    pass
        self.active_tasks = still_active

    # ------------------------------------------------------------------
    def _choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.out_dir)
        if folder:
            self.out_dir = folder
            self.folder_label.configure(text=f"Ýatda saklanjak ýer: {self.out_dir}")

    # ------------------------------------------------------------------
    def _add_row(self, url: str, task: DownloadTask):
        row_frame = ctk.CTkFrame(self.scroll_frame)
        row_frame.pack(fill="x", pady=6, padx=4)

        title_label = ctk.CTkLabel(
            row_frame, text=url, anchor="w", font=ctk.CTkFont(size=13, weight="bold")
        )
        title_label.pack(fill="x", padx=10, pady=(8, 2))

        progress = ctk.CTkProgressBar(row_frame)
        progress.set(0)
        progress.pack(fill="x", padx=10, pady=4)

        bottom_row = ctk.CTkFrame(row_frame, fg_color="transparent")
        bottom_row.pack(fill="x", padx=10, pady=(0, 8))

        status_label = ctk.CTkLabel(
            bottom_row, text="Nobatda...", anchor="w", font=ctk.CTkFont(size=11), text_color="gray"
        )
        status_label.pack(side="left", fill="x", expand=True)

        btns = ctk.CTkFrame(bottom_row, fg_color="transparent")
        btns.pack(side="right")

        pause_btn = ctk.CTkButton(
            btns, text="⏸", width=36, height=24,
            fg_color="#3a3a3a", hover_color="#4a4a4a",
            command=task.toggle_pause,
        )
        pause_btn.pack(side="left", padx=(0, 4))

        stop_btn = ctk.CTkButton(
            btns, text="⏹", width=36, height=24,
            fg_color="#8b1f1f", hover_color="#6a1616",
            command=task.request_stop,
        )
        stop_btn.pack(side="left")

        return {
            "frame": row_frame,
            "title": title_label,
            "progress": progress,
            "status": status_label,
            "pause_btn": pause_btn,
            "stop_btn": stop_btn,
        }

    # ------------------------------------------------------------------
    def _get_executor(self):
        desired = int(round(self.worker_slider.get()))
        if self.executor is None or self._executor_workers != desired:
            if self.executor is not None:
                # Öňki executor-y ýapýarys - eýýäm başlan ýüklemeler arka fonda
                # tamamlanar, diňe täze tabşyryklar täze executor-a gider.
                self.executor.shutdown(wait=False)
            self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=desired)
            self._executor_workers = desired
        return self.executor

    # ------------------------------------------------------------------
    def _start_downloads(self):
        if yt_dlp is None:
            messagebox.showerror("Ýalňyşlyk", "Ilki 'pip install yt-dlp' işlediň.")
            return

        raw = self.url_box.get("1.0", "end").strip()
        urls = [u.strip() for u in raw.splitlines() if u.strip()]

        if not urls:
            messagebox.showwarning("Bellik", "Iň azyndan bir wideo linkini ýazyň.")
            return

        os.makedirs(self.out_dir, exist_ok=True)
        executor = self._get_executor()

        for url in urls:
            task = DownloadTask(url, self.out_dir, self.quality_var.get())
            row_widgets = self._add_row(url, task)
            task.set_row(row_widgets)
            self.active_tasks.append(task)
            executor.submit(task.run)

        self.url_box.delete("1.0", "end")
        self._update_link_counter()

    # ------------------------------------------------------------------
    # Penjirani ýapmak: ýüklemeler dowam edýän bolsa tray-a gizle
    # ------------------------------------------------------------------
    def on_close(self):
        active = [t for t in self.active_tasks if t.is_active()]

        if not active:
            self._shutdown_and_destroy()
            return

        if tray_available():
            self.withdraw()  # penjirani gizle, programma arka fonda dowam edýär
            if not self.tray.is_running:
                self.tray.start()
        else:
            proceed = messagebox.askyesno(
                "Ýüklemeler dowam edýär",
                f"{len(active)} ýükleme heniz gutarmady. Häzir ýapsaňyz, olar bes ediler.\n\n"
                "Dowam etdirip ýapmak isleýärsiňizmi?\n\n"
                "(Bellik: 'pip install pystray pillow' gursaňyz, programma ýapylanda "
                "ýüklemeler bes edilmän, tray-a (ýaşyryn) geçer.)",
            )
            if proceed:
                self._shutdown_and_destroy()
            # "Ýok" saýlansa - hiç zat etme, penjire açyk galýar

    # Tray-dan çagyrylýan callback-lar (pystray özi aýratyn thread-de işleýär,
    # şonuň üçin Tk metodlaryny .after(0, ...) arkaly esasy thread-e geçirýäris)
    def _on_tray_show(self):
        self.after(0, self._show_from_tray)

    def _on_tray_exit(self):
        self.after(0, self._force_exit_from_tray)

    def _show_from_tray(self):
        self.tray.stop()
        self.deiconify()
        self.lift()
        self.focus_force()

    def _force_exit_from_tray(self):
        self.tray.stop()
        self._shutdown_and_destroy()

    # ------------------------------------------------------------------
    def _shutdown_and_destroy(self):
        for t in self.active_tasks:
            t.stopped = True
            t.pause_event.set()  # duruzylan bolsa - oýarýarys, bes bolup bilsin
        if self.executor is not None:
            self.executor.shutdown(wait=False, cancel_futures=True)
        self.tray.stop()
        self.destroy()