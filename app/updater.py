"""
GitHub Releases arkaly awtomatik täzelenme (auto-update) ulgamy.

Işleýşi:
1) check_for_update() - GitHub API-den iň soňky "release"-i alyp,
   APP_VERSION bilen deňeşdirýär. Täze wersiýa bar bolsa UpdateInfo gaýtarýar.
2) download_update() - .exe faýlyny wagtlaýyn ada ýükleýär, progress_callback
   arkaly ýüklenen/jemi baýt sanyny UI-a habar berýär.
3) apply_update_and_restart() - .exe rejiminde işlände: häzirki .exe-ni
   täzesi bilen çalyşýan kiçijik .bat skript ýasap işledýär we programmany
   ýapýar; .bat skript programma doly ýapylanyny garaşyp, çalşyp, gaýtadan
   başladýar.

Bellik: .py skript hökmünde (frozen däl) işlände öz-özüni çalyşyp bilmeýär -
diňe täze faýly ýükläp, ulanyja elle çalyşmagy maslahat berýär.
"""

import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable, Optional

from . import config
from .utils import base_dir


@dataclass
class UpdateInfo:
    version: str
    url: str
    notes: str
    asset_size: int


def _parse_version(v: str):
    """'v1.2.3' -> (1, 2, 3) ýaly deňeşdirip bolýan tuple-a öwürýär."""
    v = v.strip()
    if v.lower().startswith("v"):
        v = v[1:]
    parts = []
    for piece in v.split("."):
        digits = ""
        for ch in piece:
            if ch.isdigit():
                digits += ch
            else:
                break
        parts.append(int(digits) if digits else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def is_newer(remote_version: str, local_version: str) -> bool:
    return _parse_version(remote_version) > _parse_version(local_version)


def check_for_update(timeout: int = 8) -> Optional[UpdateInfo]:
    """GitHub-dan iň soňky relizi barlaýar.
    Interneti ýok bolsa ýa-da repo tapylmasa - sessiz None gaýtarýar (programma
    işlemesini bes etmeli däl)."""
    try:
        req = urllib.request.Request(
            config.GITHUB_API_LATEST_RELEASE,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": config.APP_NAME,
            },
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None

    tag = data.get("tag_name", "") or ""
    if not tag or not is_newer(tag, config.APP_VERSION):
        return None

    asset_url = None
    asset_size = 0
    for asset in data.get("assets", []) or []:
        if asset.get("name") == config.UPDATE_ASSET_NAME:
            asset_url = asset.get("browser_download_url")
            asset_size = asset.get("size", 0)
            break

    if not asset_url:
        # Release bar, ýöne gerekli .exe faýly goşulmandyr
        return None

    return UpdateInfo(
        version=tag,
        url=asset_url,
        notes=(data.get("body") or "").strip(),
        asset_size=asset_size,
    )


def download_update(
    update_info: UpdateInfo,
    progress_callback: Optional[Callable[[int, int], None]] = None,
    cancel_event=None,
) -> str:
    """
    Täze .exe-ni "<UPDATE_ASSET_NAME>.new" ady bilen häzirki programmanyň
    gapdalyna ýükleýär. Ýüklenen faýlyň doly ýoluny gaýtarýar.
    """
    dest_path = os.path.join(base_dir(), f"{config.UPDATE_ASSET_NAME}.new")

    req = urllib.request.Request(update_info.url, headers={"User-Agent": config.APP_NAME})
    with urllib.request.urlopen(req, timeout=30) as resp:
        total = int(resp.headers.get("Content-Length") or update_info.asset_size or 0)
        downloaded = 0
        chunk_size = 256 * 1024

        with open(dest_path, "wb") as f:
            while True:
                if cancel_event is not None and cancel_event.is_set():
                    raise RuntimeError("Ýükleme ulanyjy tarapyndan bes edildi")
                chunk = resp.read(chunk_size)
                if not chunk:
                    break
                f.write(chunk)
                downloaded += len(chunk)
                if progress_callback:
                    progress_callback(downloaded, total)

    return dest_path


def apply_update_and_restart(new_file_path: str):
    """
    Diňe .exe (PyInstaller --onefile) rejiminde işleýär.
    Häzirki .exe-ni täzesi bilen çalyşýan .bat skript ýasap işledýär,
    soň şu programmany ýapýar (bat skript ýapylanyny garaşyp çalşyk eder).
    """
    if not getattr(sys, "frozen", False):
        raise RuntimeError(
            "apply_update_and_restart() diňe .exe (frozen) rejiminde işleýär."
        )

    current_exe = sys.executable
    pid = os.getpid()
    bat_path = os.path.join(base_dir(), "_yt_downloader_update.bat")

    bat_content = (
        "@echo off\n"
        ":wait\n"
        f'tasklist /FI "PID eq {pid}" | find "{pid}" >nul\n'
        "if not errorlevel 1 (\n"
        "    timeout /t 1 /nobreak >nul\n"
        "    goto wait\n"
        ")\n"
        f'move /y "{new_file_path}" "{current_exe}"\n'
        f'start "" "{current_exe}"\n'
        'del "%~f0"\n'
    )

    with open(bat_path, "w", encoding="utf-8") as f:
        f.write(bat_content)

    creationflags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
        subprocess, "CREATE_NO_WINDOW", 0
    )
    subprocess.Popen(
        ["cmd", "/c", bat_path],
        creationflags=creationflags,
        close_fds=True,
    )
    sys.exit(0)
