"""Her bir wideo ýüklemesini dolandyrýan wezipe (task) klasy.
Pause/Resume/Stop-y threading.Event arkaly amala aşyrýar."""

import os
import threading

from . import ffmpeg_utils
from .utils import sanitize_filename

try:
    import yt_dlp
except ImportError:
    yt_dlp = None


class DownloadTask:
    """
    Ýagdaýlar (state): pending -> running -> (paused <-> running) -> finished / error / stopped
    """

    def __init__(self, url: str, out_dir: str, quality_key: str, on_network_error=None):
        self.url = url
        self.out_dir = out_dir
        self.quality_key = quality_key
        self.on_network_error = on_network_error
        self.row = None  # set_row() bilen dolýar: {"title","progress","status","pause_btn","stop_btn","frame"}

        self.state = "pending"
        self.stopped = False
        self.pause_event = threading.Event()
        self.pause_event.set()  # başda "işleýär" (bosaklanmadyk) ýagdaýda

    def set_row(self, row_widgets: dict):
        self.row = row_widgets

    # ------------------------------------------------------------------
    # Ulanyjynyň düwme basmalary (esasy UI thread-den çagyrylýar)
    # ------------------------------------------------------------------
    def toggle_pause(self):
        if self.state not in ("running", "paused"):
            return  # tamamlanan/ýalňyşlykly/bes edilen ýükleme üçin täsirsiz

        if self.pause_event.is_set():
            # häzir işleýär -> duruzýarys
            self.pause_event.clear()
            self.state = "paused"
            self.row["status"].configure(text="⏸ Duruzyldy")
            self.row["pause_btn"].configure(text="▶")
        else:
            # häzir duruzylan -> dowam etdirýäris
            self.pause_event.set()
            self.state = "running"
            self.row["status"].configure(text="Dowam etdirilýär...")
            self.row["pause_btn"].configure(text="⏸")

    def request_stop(self):
        if self.state in ("finished", "error", "stopped"):
            return
        self.stopped = True
        self.pause_event.set()  # eger duruzylan bolsa - oýaryp, bes etmäge mümkinçilik ber
        self.row["status"].configure(text="⏹ Bes edilýär...")
        self.row["pause_btn"].configure(state="disabled")
        self.row["stop_btn"].configure(state="disabled")

    def is_active(self) -> bool:
        return self.state in ("pending", "running", "paused")

    # ------------------------------------------------------------------
    # yt-dlp callback-y (arka fon thread-inden çagyrylýar)
    # ------------------------------------------------------------------
    def progress_hook(self, d):
        if self.stopped:
            raise yt_dlp.utils.DownloadError("Ulanyjy tarapyndan bes edildi")

        # Duruzylan bolsa - şu ýerde bloklanyp garaşýar (real pause/resume)
        self.pause_event.wait()

        if self.stopped:
            raise yt_dlp.utils.DownloadError("Ulanyjy tarapyndan bes edildi")

        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes", 0)
            pct = (downloaded / total) if total else 0
            speed = d.get("speed") or 0
            speed_mb = speed / (1024 * 1024)
            self._update_ui(
                progress=pct,
                status=f"Ýüklenýär... {pct*100:.0f}%  ({speed_mb:.1f} MB/s)",
            )
        elif d["status"] == "finished":
            self._update_ui(progress=1.0, status="Gaýtadan işlenýär...")

    def _update_ui(self, progress=None, status=None, title=None):
        def apply():
            if progress is not None:
                self.row["progress"].set(progress)
            if status is not None:
                self.row["status"].configure(text=status)
            if title is not None:
                self.row["title"].configure(text=title)

        self.row["progress"].after(0, apply)

    def _finalize_buttons(self):
        def apply():
            try:
                self.row["pause_btn"].configure(state="disabled")
                self.row["stop_btn"].configure(state="disabled")
            except Exception:
                pass

        self.row["progress"].after(0, apply)

    def run(self):
        self.state = "running"
        ffmpeg_available, ffmpeg_location, quality_options = ffmpeg_utils.check_ffmpeg()
        is_audio_only = self.quality_key == "Diňe ses (MP3)"
        fmt = quality_options.get(self.quality_key, "best")

        ydl_opts = {
            "format": fmt,
            "outtmpl": os.path.join(self.out_dir, "%(title)s.%(ext)s"),
            "progress_hooks": [self.progress_hook],
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
        }

        if ffmpeg_available:
            ydl_opts["merge_output_format"] = "mp4" if not is_audio_only else None
            if ffmpeg_location:
                ydl_opts["ffmpeg_location"] = ffmpeg_location
            if is_audio_only:
                ydl_opts["postprocessors"] = [
                    {
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": "192",
                    }
                ]
        # ffmpeg ýok bolsa: format eýýäm "best"/"best[height<=...]" bolany
        # üçin merge ýa-da audio-extract gerek bolmaýar, göni ýüklener.

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=False)
                title = sanitize_filename(info.get("title", self.url))
                self._update_ui(title=title, status="Başlaýar...")
                ydl.download([self.url])
            self.state = "finished"
            self._update_ui(progress=1.0, status="✅ Tamamlandy")
        except Exception as e:
            if self.stopped:
                self.state = "stopped"
                self._update_ui(status="⏹ Bes edildi")
            else:
                self.state = "error"
                err_str = str(e)
                net_keywords = [
                    "unable to download", "connection", "network", "timeout",
                    "timed out", "http error 403", "http error 429", "proxy",
                    "blocked", "geoblocked", "gai_error", "name resolution",
                    "ssl", "unreachable", "socket", "urllib", "refused"
                ]
                is_net_err = any(kw in err_str.lower() for kw in net_keywords)
                if is_net_err:
                    self._update_ui(status="⚠️ Tor ýalňyşlygy: VPN/Proxy ulanyň!")
                    if self.on_network_error:
                        self.on_network_error(self.url, err_str)
                else:
                    self._update_ui(status=f"❌ Ýalňyşlyk: {err_str[:60]}")
        finally:
            self._finalize_buttons()
