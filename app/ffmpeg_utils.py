"""ffmpeg-i tapmak (PATH-da ýa-da gapdaldaky 'ffmpeg' papkasynda) we
elýeterliligine görä hil (format) opsiýalaryny gurmak."""

import os
import shutil
import sys
from typing import Dict, Optional, Tuple

from .utils import base_dir


def find_local_ffmpeg() -> Optional[str]:
    """ffmpeg.exe faýlyny şu ýerlerde gözleýär (nobat bilen):
    1) PyInstaller --add-data bilen gaplanan bolsa - wagtlaýyn _MEIPASS papkasy
    2) .py skriptiň ýa-da .exe faýlyň gapdalyndaky "ffmpeg" papkasy
       (ffmpeg/bin/ffmpeg.exe ýa-da ffmpeg/ffmpeg.exe)
    3) Gönümel gapdalyndaky ffmpeg.exe
    """
    search_dirs = []

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        search_dirs.append(meipass)

    search_dirs.append(base_dir())

    for d in search_dirs:
        candidates = [
            os.path.join(d, "ffmpeg", "bin", "ffmpeg.exe"),
            os.path.join(d, "ffmpeg", "ffmpeg.exe"),
            os.path.join(d, "ffmpeg.exe"),
        ]
        for candidate in candidates:
            if os.path.isfile(candidate):
                return os.path.dirname(candidate)
    return None


def check_ffmpeg() -> Tuple[bool, Optional[str], Dict[str, str]]:
    """ffmpeg bar-ýoklugyny barlap, (available, location, quality_options) gaýtarýar."""
    system_ffmpeg = shutil.which("ffmpeg")
    local_ffmpeg_dir = None if system_ffmpeg else find_local_ffmpeg()
    available = bool(system_ffmpeg or local_ffmpeg_dir)
    location = local_ffmpeg_dir

    if available:
        # FFmpeg bar bolsa: Video we sesi aýratyn göçürip, birleşdirip bilýär
        quality_options = {
            "4K (2160p)": "bestvideo[height<=2160]+bestaudio/best[height<=2160]",
            "2K (1440p)": "bestvideo[height<=1440]+bestaudio/best[height<=1440]",
            "Iň gowy hil (auto)": "bestvideo+bestaudio/best",
            "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
            "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]",
            "480p": "bestvideo[height<=480]+bestaudio/best[height<=480]",
            "360p": "bestvideo[height<=360]+bestaudio/best[height<=360]",
            "240p (Pes hil / Trafik tyşşyt)": "bestvideo[height<=240]+bestaudio/best[height<=240]",
            "Diňe ses (MP3)": "bestaudio/best",
            "Diňe ses (M4A / Asyl hil)": "bestaudio[ext=m4a]/bestaudio",
        }
    else:
        # FFmpeg ýok bolsa: Diňe öňünden birleşdirilen (single format) videolary alyp bilýär
        quality_options = {
            "4K (2160p)": "best[height<=2160]",
            "2K (1440p)": "best[height<=1440]",
            "Iň gowy hil (auto)": "best",
            "1080p": "best[height<=1080]",
            "720p": "best[height<=720]",
            "480p": "best[height<=480]",
            "360p": "best[height<=360]",
            "240p (Pes hil / Trafik tyşşyt)": "best[height<=240]",
            "Diňe ses (M4A)": "bestaudio",
        }
        
    return available, location, quality_options


# Ilki dinamiki barlag geçirýäris
FFMPEG_AVAILABLE, FFMPEG_LOCATION, QUALITY_OPTIONS = check_ffmpeg()


def refresh_ffmpeg() -> Tuple[bool, Optional[str], Dict[str, str]]:
    """FFmpeg ýagdaýyny täzeden barlap, modul ulylyklaryny täzeleýär."""
    global FFMPEG_AVAILABLE, FFMPEG_LOCATION, QUALITY_OPTIONS
    FFMPEG_AVAILABLE, FFMPEG_LOCATION, QUALITY_OPTIONS = check_ffmpeg()
    return FFMPEG_AVAILABLE, FFMPEG_LOCATION, QUALITY_OPTIONS

