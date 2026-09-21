"""Esasy programma penjiresi (App klasy)."""

import concurrent.futures
import os
import threading
import webbrowser
from pathlib import Path

import customtkinter as ctk
from tkinter import filedialog, messagebox

from .. import config
from .. import ffmpeg_utils
from .. import updater
from ..download_task import DownloadTask
from ..tray import TrayManager, tray_available
from ..utils import base_dir, get_default_workers
from .update_dialog import UpdateDialog

try:
    import yt_dlp
except ImportError:
    yt_dlp = None

try:
    from PIL import Image
except ImportError:
    Image = None

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# Icon ölçegi (CTkButton bilen gowy görnüş üçin)
ICON_SIZE = (22, 22)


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
        self.warn_frame = None
        self.net_warn_frame = None
        self._icons = {}  # ýüklenen CTkImage-ler

        self.tray = TrayManager(on_show=self._on_tray_show, on_exit=self._on_tray_exit)

        # Öňki täzelenmelerden galan wagtlaýyn .old faýllary arassalamak
        updater.cleanup_old_updates()

        self._load_icons()
        self._build_ui()

        # Programma açylanda awtomatik täzelenme barlagy (arka fonda, sessiz)
        self.after(1200, lambda: self._check_for_updates(manual=False))

    # ------------------------------------------------------------------
    def _load_icons(self):
        """icons/ papkasyndan .ico faýllary ýükleýär (bolmasa None)."""
        if Image is None:
            return
        icons_dir = os.path.join(base_dir(), "icons")
        mapping = {
            "download": "download.ico",
            "open_folder": "open_folder.ico",
            "refresh": "refresh.ico",
        }
        for key, fname in mapping.items():
            path = os.path.join(icons_dir, fname)
            if os.path.isfile(path):
                try:
                    img = Image.open(path)
                    # .ico-da birnäçe ölçeg bolup biler – iň gowusyny saýlaýarys
                    if hasattr(img, "size") and (img.size[0] > ICON_SIZE[0] or img.size[1] > ICON_SIZE[1]):
                        resample = getattr(Image, "Resampling", Image).LANCZOS
                        img = img.resize(ICON_SIZE, resample)
                    self._icons[key] = ctk.CTkImage(light_image=img, dark_image=img, size=ICON_SIZE)
                except Exception:
                    pass

    def _icon(self, name: str):
        return self._icons.get(name)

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
            title_col, text="Has çalt ýokary tizlikde ýükleýji, siz bilen biz güýçli :)",
            font=ctk.CTkFont(size=12), text_color="gray"
        ).pack(anchor="w")

        # Sag tarap: worker slider + täzelenme barlag düwmesi
        right_col = ctk.CTkFrame(header, fg_color="transparent")
        right_col.pack(side="right")

        top_right_row = ctk.CTkFrame(right_col, fg_color="transparent")
        top_right_row.pack(anchor="e")

        self.update_btn = ctk.CTkButton(
            top_right_row, text="Täzelenmäni barla", width=170, height=26,
            fg_color="#3a3a3a", hover_color="#4a4a4a",
            command=lambda: self._check_for_updates(manual=True),
        )
        self.update_btn.pack(anchor="e")

        # RAM-a görä default worker sany (mysal: 4 GB → 8, 16 GB → 32, max 64)
        self._default_workers = get_default_workers(config.MAX_WORKERS_LIMIT)

        self.worker_value_label = ctk.CTkLabel(
            right_col, text=f"⚡ Worker: {self._default_workers}",
            font=ctk.CTkFont(size=13, weight="bold")
        )
        self.worker_value_label.pack(anchor="e", pady=(8, 0))

        self.worker_slider = ctk.CTkSlider(
            right_col, from_=config.MIN_WORKERS, to=config.MAX_WORKERS_LIMIT,
            number_of_steps=config.MAX_WORKERS_LIMIT - config.MIN_WORKERS,
            width=180, command=self._on_worker_change,
        )
        self.worker_slider.set(self._default_workers)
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
            btn_row, text="Paste", width=80, height=26,
            fg_color="#3a3a3a", hover_color="#4a4a4a",
            command=self._paste_urls,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            btn_row, text="Clear", width=80, height=26,
            fg_color="#3a3a3a", hover_color="#4a4a4a",
            command=self._clear_urls,
        ).pack(side="left")

        self.url_box = ctk.CTkTextbox(input_frame, height=90)
        self.url_box.pack(fill="x", padx=12, pady=(0, 2))
        self.url_box.bind("<KeyRelease>", self._update_link_counter)
        # Dist (.exe) rejimde Ctrl+V köplenç işleýänok — aýratyn bind gerek
        self.url_box.bind("<Control-v>", self._on_ctrl_v)
        self.url_box.bind("<Control-V>", self._on_ctrl_v)
        # Enter basylanda ýüklemäni başlat (link bar bolsa)
        self.url_box.bind("<Return>", self._on_enter_start)
        self.url_box.bind("<KP_Enter>", self._on_enter_start)

        self.link_counter_label = ctk.CTkLabel(
            input_frame, text="0 link ýazyldy", anchor="e",
            font=ctk.CTkFont(size=11), text_color="gray"
        )
        self.link_counter_label.pack(fill="x", padx=12, pady=(0, 8))

        options_row = ctk.CTkFrame(input_frame, fg_color="transparent")
        options_row.pack(fill="x", padx=12, pady=(0, 12))

        ctk.CTkLabel(options_row, text="Hil:").pack(side="left", padx=(0, 6))
        self.quality_var = ctk.StringVar(value=list(ffmpeg_utils.QUALITY_OPTIONS.keys())[0])
        self.quality_menu = ctk.CTkOptionMenu(
            options_row, values=list(ffmpeg_utils.QUALITY_OPTIONS.keys()), variable=self.quality_var, width=180
        )
        self.quality_menu.pack(side="left", padx=(0, 16))

        # Tor (Internet / Proxy) saýlawy
        ctk.CTkLabel(options_row, text="Tor:").pack(side="left", padx=(0, 6))
        self.network_var = ctk.StringVar(value="System Internet")
        self.network_menu = ctk.CTkOptionMenu(
            options_row,
            values=["System Internet", "System Proxy"],
            variable=self.network_var,
            width=150,
        )
        self.network_menu.pack(side="left", padx=(0, 16))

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

        # FFmpeg warning belligi (eger FFmpeg tapylmasa)
        if not ffmpeg_utils.FFMPEG_AVAILABLE:
            self._create_warn_frame()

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

    def _open_app_folder(self):
        from ..utils import base_dir
        try:
            os.startfile(base_dir())
        except Exception as e:
            messagebox.showerror("Ýalňyşlyk", f"Papka açyp bolmady: {e}")

    def _create_warn_frame(self):
        if self.warn_frame is not None:
            return

        self.warn_frame = ctk.CTkFrame(
            self,
            fg_color="#2b2315",
            border_color="#b7801a",
            border_width=1,
            corner_radius=10,
        )
        self.warn_frame.pack(fill="x", padx=24, pady=(0, 10))

        text_frame = ctk.CTkFrame(self.warn_frame, fg_color="transparent")
        text_frame.pack(side="left", fill="x", expand=True, padx=14, pady=12)

        warn_title = ctk.CTkLabel(
            text_frame,
            text="⚠️  FFmpeg tapylmady  ·  Ýokary hil & MP3 üçin gerek",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#e0a020",
            anchor="w",
        )
        warn_title.pack(fill="x")

        warn_sub = ctk.CTkLabel(
            text_frame,
            text=(
                "FFmpeg-i ýükläp, unzipläp 'ffmpeg' ady bilen programmaň ýanynda goýuň.\n"
                "Soňra täzeden barla düwmesine basyň. (Papkany aç → ffmpeg goý → Täzeden barla)"
            ),
            font=ctk.CTkFont(size=11),
            text_color="#d0c0a0",
            anchor="w",
            justify="left",
            wraplength=480,
        )
        warn_sub.pack(fill="x", pady=(4, 0))

        btn_frame = ctk.CTkFrame(self.warn_frame, fg_color="transparent")
        btn_frame.pack(side="right", padx=12, pady=10)

        # --- Icon-only düwmeler (tekst ýok) ---
        # Icon bar bolsa diňe surat, ýok bolsa emoji fallback
        download_img = self._icon("download")
        folder_img = self._icon("open_folder")
        refresh_img = self._icon("refresh")

        btn_download = ctk.CTkButton(
            btn_frame,
            text="" if download_img else "📥",
            image=download_img,
            width=36,
            height=36,
            fg_color="#e0a020",
            hover_color="#c48a12",
            text_color="black",
            corner_radius=8,
            command=lambda: webbrowser.open(config.FFMPEG_DOWNLOAD_URL),
        )
        btn_download.pack(side="left", padx=(0, 6))
        self._add_tooltip(btn_download, "FFmpeg ýükle")

        btn_folder = ctk.CTkButton(
            btn_frame,
            text="" if folder_img else "📂",
            image=folder_img,
            width=36,
            height=36,
            fg_color="#3a3a3a",
            hover_color="#4a4a4a",
            corner_radius=8,
            command=self._open_app_folder,
        )
        btn_folder.pack(side="left", padx=(0, 6))
        self._add_tooltip(btn_folder, "Papkany aç")

        btn_refresh = ctk.CTkButton(
            btn_frame,
            text="" if refresh_img else "🔄",
            image=refresh_img,
            width=36,
            height=36,
            fg_color="#3a3a3a",
            hover_color="#4a4a4a",
            corner_radius=8,
            command=self._recheck_ffmpeg,
        )
        btn_refresh.pack(side="left")
        self._add_tooltip(btn_refresh, "Täzeden barla")

    def _add_tooltip(self, widget, text: str):
        """Hover-da çykýar, syçan aýrylsa ýitýär."""
        tip = {"win": None}

        def hide(_event=None):
            if tip["win"] is not None:
                try:
                    tip["win"].destroy()
                except Exception:
                    pass
                tip["win"] = None

        def show(_event=None):
            hide()  # öňki bar bolsa arassala
            # düwmäniň üstünde däl, ýokarsynda aç
            x = widget.winfo_rootx() + widget.winfo_width() // 2
            y = widget.winfo_rooty() - 34
            tw = ctk.CTkToplevel(widget)
            tw.wm_overrideredirect(True)
            tw.attributes("-topmost", True)
            label = ctk.CTkLabel(
                tw,
                text=text,
                font=ctk.CTkFont(size=11),
                fg_color="#2a2a2a",
                text_color="#eeeeee",
                corner_radius=6,
            )
            label.pack(padx=8, pady=4)
            tw.update_idletasks()
            w = tw.winfo_width()
            tw.geometry(f"+{x - w // 2}+{y}")
            tip["win"] = tw
            # tooltip-iň özünden hem çykanda ýitir
            tw.bind("<Leave>", hide)

        widget.bind("<Enter>", show)
        widget.bind("<Leave>", hide)
        widget.bind("<ButtonPress>", hide)  # basylanda hem ýitsin 

    def _recheck_ffmpeg(self):
        available, loc, options = ffmpeg_utils.refresh_ffmpeg()
        if available:
            self.quality_menu.configure(values=list(options.keys()))
            self.quality_var.set(list(options.keys())[0])
            if hasattr(self, "warn_frame") and self.warn_frame:
                self.warn_frame.pack_forget()
                self.warn_frame.destroy()
                self.warn_frame = None
            messagebox.showinfo(
                "FFmpeg Tapyldy",
                "✅ FFmpeg üstünlikli tapyldy! 4K, 2K, 1080p we MP3 opsiýalary işjeňleşdirildi.",
            )
        else:
            messagebox.showwarning(
                "FFmpeg Heniz Tapylmady",
                "⚠️ FFmpeg papkasy heniz tapylmady.\n\n"
                "Ädim-ädim gözükdirme:\n"
                "1. 📥 (ýükle) düwmesinden FFmpeg-i göçürip alyň.\n"
                "2. Arhiwden çykaryp, papka 'ffmpeg' adyny beriň.\n"
                "3. 📂 (papkany aç) düwmesine basyň we açylan ýere\n"
                "   (YouTubeDownloader.exe ýanyna) goýuň.\n"
                "   (ffmpeg/bin/ffmpeg.exe ýa-da ffmpeg/ffmpeg.exe bolmaly)\n"
                "4. Soň 🔄 (täzeden barla) düwmesine basyň.",
            )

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
    def _on_ctrl_v(self, event=None):
        """Ctrl+V — clipboard-dan paste (dist .exe-de hem işleýär)."""
        self._paste_urls()
        return "break"  # default paste-iň ikilenç işlemeýäniniň öňüni alýar

    def _on_enter_start(self, event=None):
        """Enter basylanda — link bar bolsa ýüklemäni başlatýar."""
        raw = self.url_box.get("1.0", "end").strip()
        if any(u.strip() for u in raw.splitlines()):
            self._start_downloads()
            return "break"  # täze setir goşulmasyn
        return None  # boş bolsa adatça Enter (setir) işleýär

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

    def _remove_task(self, task: DownloadTask):
        """Diňe şu ýüklemäni sanawdan aýyrýar (işleýän bolsa öň bes edýär)."""
        if task.is_active():
            task.request_stop()
        try:
            if task.row and task.row.get("frame"):
                task.row["frame"].destroy()
        except Exception:
            pass
        self.active_tasks = [t for t in self.active_tasks if t is not task]

    def _retry_task(self, task: DownloadTask):
        """
        Ýalňyşlykly ýüklemäni täzeden synaýar.
        Häzirki UI sazlamalaryny alýar (Tor: System Internet / System Proxy, hil, papka)
        — şeýlelik bilen proxy üýtgedip täzeden ýükläp bilersiňiz.
        """
        if task.is_active():
            return  # eýýäm işleýär
        if yt_dlp is None:
            messagebox.showerror("Ýalňyşlyk", "Ilki 'pip install yt-dlp' işlediň.")
            return

        os.makedirs(self.out_dir, exist_ok=True)
        task.prepare_retry(
            out_dir=self.out_dir,
            quality_key=self.quality_var.get(),
            network_mode=self.network_var.get(),
        )
        executor = self._get_executor()
        executor.submit(task.run)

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
        stop_btn.pack(side="left", padx=(0, 4))

        # Ýalňyşlykdan soň peýda bolýar — täzeden synamak
        retry_btn = ctk.CTkButton(
            btns, text="🔄", width=36, height=24,
            fg_color="#1f6a8b", hover_color="#165a6a",
            command=lambda t=task: self._retry_task(t),
            state="disabled",
        )
        # Başda gizlenen — diňe error/stopped soň pack edilýär

        # Diňe şu ýüklemäni sanawdan aýyr
        remove_btn = ctk.CTkButton(
            btns, text="✖", width=36, height=24,
            fg_color="#5a3a1a", hover_color="#7a4a20",
            command=lambda t=task: self._remove_task(t),
        )
        remove_btn.pack(side="left")

        return {
            "frame": row_frame,
            "title": title_label,
            "progress": progress,
            "status": status_label,
            "pause_btn": pause_btn,
            "stop_btn": stop_btn,
            "retry_btn": retry_btn,
            "remove_btn": remove_btn,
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
            task = DownloadTask(
                url,
                self.out_dir,
                self.quality_var.get(),
                on_network_error=self._show_network_warning,
                network_mode=self.network_var.get(),
            )
            row_widgets = self._add_row(url, task)
            task.set_row(row_widgets)
            self.active_tasks.append(task)
            executor.submit(task.run)

        self.url_box.delete("1.0", "end")
        self._update_link_counter()

    # ------------------------------------------------------------------
    def _show_network_warning(self, url: str, err_msg: str):
        def apply():
            if hasattr(self, "net_warn_frame") and self.net_warn_frame is not None:
                return

            self.net_warn_frame = ctk.CTkFrame(
                self,
                fg_color="#2b2315",
                border_color="#b7801a",
                border_width=1,
                corner_radius=8,
            )
            self.net_warn_frame.pack(fill="x", padx=24, pady=(0, 10))

            text_frame = ctk.CTkFrame(self.net_warn_frame, fg_color="transparent")
            text_frame.pack(side="left", fill="x", expand=True, padx=12, pady=10)

            title = ctk.CTkLabel(
                text_frame,
                text="🌐 Internet / VPN duýduryşy",
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color="#e0a020",
                anchor="w",
            )
            title.pack(fill="x")

            sub = ctk.CTkLabel(
                text_frame,
                text=(
                    "Wideo ýüklenip bilmedi (403 / tor ýalňyşlygy).\n"
                    "Maslahat: 1) pip install -U yt-dlp  2) Tor: System Proxy / System Internet synanyň\n"
                    "3) VPN ulanyň  4) Käbir wideolar browser cookies talap edýär."
                ),
                font=ctk.CTkFont(size=11),
                text_color="#d0c0a0",
                anchor="w",
                justify="left",
                wraplength=520,
            )
            sub.pack(fill="x", pady=(2, 0))

            btn = ctk.CTkButton(
                self.net_warn_frame,
                text="Düşündim (Ýap)",
                width=110,
                height=28,
                fg_color="#3a3a3a",
                hover_color="#4a4a4a",
                command=self._dismiss_network_warning,
            )
            btn.pack(side="right", padx=12, pady=10)

        self.after(0, apply)

    def _dismiss_network_warning(self):
        if hasattr(self, "net_warn_frame") and self.net_warn_frame:
            self.net_warn_frame.pack_forget()
            self.net_warn_frame.destroy()
            self.net_warn_frame = None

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