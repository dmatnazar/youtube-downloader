"""ffmpeg-i tapmak (PATH-da ýa-da gapdaldaky 'ffmpeg' papkasynda) we
elýeterliligine görä hil (format) opsiýalaryny gurmak."""

import os
import shutil
import sys
from typing import Optional

from .utils import base_dir


def find_local_ffmpeg() -> Optional[str]:
    """ffmpeg\\bin\\ffmpeg.exe faýlyny şu ýerlerde gözleýär (nobat bilen):
    1) PyInstaller --add-data bilen gaplanan bolsa - wagtlaýyn _MEIPASS papkasy
    2) .py skriptiň ýa-da .exe faýlyň gapdalyndaky "ffmpeg" papkasy
    """
    search_dirs = []

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        search_dirs.append(meipass)

    search_dirs.append(base_dir())

    for d in search_dirs:
        candidate = os.path.join(d, "ffmpeg", "bin", "ffmpeg.exe")
        if os.path.isfile(candidate):
            return os.path.dirname(candidate)
    return None


# Ilki sistemadaky (PATH) ffmpeg-i barla, tapylmasa - gapdaldaky "ffmpeg" papkasyny barla
_system_ffmpeg = shutil.which("ffmpeg")
_local_ffmpeg_dir = None if _system_ffmpeg else find_local_ffmpeg()

FFMPEG_AVAILABLE: bool = bool(_system_ffmpeg or _local_ffmpeg_dir)
FFMPEG_LOCATION: Optional[str] = _local_ffmpeg_dir  # None bolsa yt-dlp ozal PATH-dan gözler

# ffmpeg bar bolsa - aýry wideo/ses akymlaryny birleşdirip iň gowy hili alýar.
# ffmpeg ýok bolsa - eýýäm birleşdirilen (progressive) faýly gönümel saýlaýar,
# şonuň üçin merge gerek bolmaýar we programma ýalňyşyksyz işleýär.
if FFMPEG_AVAILABLE:
    QUALITY_OPTIONS = {
        "Iň gowy hil (auto)": "bestvideo+bestaudio/best",
        "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
        "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]",
        "480p": "bestvideo[height<=480]+bestaudio/best[height<=480]",
        "Diňe ses (MP3)": "bestaudio/best",
    }
else:
    # merge_output_format we FFmpegExtractAudio ulanylmaz, MP3 hem işlemez
    QUALITY_OPTIONS = {
        "Iň gowy hil (auto)": "best",
        "1080p": "best[height<=1080]",
        "720p": "best[height<=720]",
        "480p": "best[height<=480]",
    }
