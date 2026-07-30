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
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable, Optional, Tuple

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


def get_update_dest_path() -> str:
    """Ýüklenerjek täze faýlyň ýoluny gaýtarýar."""
    return os.path.join(base_dir(), f"{config.UPDATE_ASSET_NAME}.new")


def check_existing_update(update_info: UpdateInfo) -> Tuple[bool, int]:
    """
    Öň ýüklenen .new faýly barlaýar.
    Gaýtarýar: (is_complete, existing_bytes)
    - (True, size) - faýl bar we doly ýüklendi
    - (False, size) - faýl hiç ýok (0) ýa-da bölekleýin ýüklendi (>0)
    """
    dest_path = get_update_dest_path()
    if os.path.isfile(dest_path):
        try:
            size = os.path.getsize(dest_path)
            if update_info.asset_size > 0 and size == update_info.asset_size:
                return True, size
            if update_info.asset_size > 0 and size > update_info.asset_size:
                # Artykmaç ýa-da zaýalanan faýl - täzeden başlaýarys
                os.remove(dest_path)
                return False, 0
            return False, size
        except OSError:
            pass
    return False, 0


def download_update(
    update_info: UpdateInfo,
    progress_callback: Optional[Callable[[int, int], None]] = None,
    cancel_event=None,
    pause_event=None,
) -> str:
    """
    Täze .exe-ni "<UPDATE_ASSET_NAME>.new" ady bilen ýükleýär.
    Ozal bölekleýin ýüklenen bolsa (HTTP Range arkaly) dowam etdirýär.
    Pause we Cancel goldawy bar.
    """
    dest_path = get_update_dest_path()
    is_complete, existing_bytes = check_existing_update(update_info)

    if is_complete:
        if progress_callback:
            progress_callback(existing_bytes, update_info.asset_size)
        return dest_path

    headers = {"User-Agent": config.APP_NAME}
    mode = "wb"
    if existing_bytes > 0:
        headers["Range"] = f"bytes={existing_bytes}-"
        mode = "ab"

    req = urllib.request.Request(update_info.url, headers=headers)
    
    try:
        resp = urllib.request.urlopen(req, timeout=30)
    except urllib.error.HTTPError as e:
        # Server Range kabul etmese ýa-da ýalňyşlyk bersä - täzeden 0-dan başlaýarys
        if e.code in (416, 400):
            existing_bytes = 0
            mode = "wb"
            req = urllib.request.Request(update_info.url, headers={"User-Agent": config.APP_NAME})
            resp = urllib.request.urlopen(req, timeout=30)
        else:
            raise

    with resp:
        # Server 206 Partial Content gaýtarmasa (gönümel 200), Range kabul edilmedi diýmek
        if resp.status == 200 and existing_bytes > 0:
            existing_bytes = 0
            mode = "wb"

        content_len = resp.headers.get("Content-Length")
        total = (int(content_len) + existing_bytes) if content_len else update_info.asset_size
        downloaded = existing_bytes

        if progress_callback:
            progress_callback(downloaded, total)

        chunk_size = 256 * 1024
        with open(dest_path, mode) as f:
            while True:
                if cancel_event is not None and cancel_event.is_set():
                    raise RuntimeError("Ýükleme ulanyjy tarapyndan bes edildi")

                # Pause garaşyşy
                if pause_event is not None:
                    while pause_event.is_set():
                        if cancel_event is not None and cancel_event.is_set():
                            raise RuntimeError("Ýükleme ulanyjy tarapyndan bes edildi")
                        import time
                        time.sleep(0.2)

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
    Täze wersiýany gurýar we häzirki programmany ýapýar.
    - Temp papkasynda gizlin updater bat-faýl döredip işledýär.
    - tasklist-de executable ady (IMAGENAME) boýunça prosesleriň doly ýapylmagyna garaşýar.
    - os._exit(0) arkaly programmany birden ýapyp, .exe faýlynyň gulpuny boşadýar.
    - move /y arkaly täze .exe-ni könesiniň üstüne atomiki çalyşýar we täzesini açýar.
    """
    if not os.path.isfile(new_file_path):
        return

    if not getattr(sys, "frozen", False):
        # .py (dev) rejiminde: täze ýüklenen .exe faýlyny göni açýarys
        try:
            os.startfile(new_file_path)
        except Exception:
            subprocess.Popen([new_file_path], shell=True)
        os._exit(0)

    current_exe = sys.executable
    exe_name = os.path.basename(current_exe)
    pid = os.getpid()
    temp_dir = tempfile.gettempdir()
    bat_path = os.path.join(temp_dir, f"yt_update_{pid}.bat")

    bat_content = f"""@echo off
setlocal
:: 1. Executable ady boýunça doly ýapylmagyna garaşýarys (max 15 sekunt)
set RETRY_WAIT=0
:wait_loop
timeout /t 1 /nobreak >nul
tasklist /FI "IMAGENAME eq {exe_name}" 2>nul | find /i "{exe_name}" >nul
if not errorlevel 1 (
    set /a RETRY_WAIT+=1
    if %RETRY_WAIT% leq 15 goto wait_loop
)

:: Extra 1 sekunt OS file lock release üçin
timeout /t 1 /nobreak >nul

:: 2. Täze exe-ni köne exe-niň üstüne göçürýäris (retries up to 30 times)
set RETRY_MOVE=0
:move_loop
move /y "{new_file_path}" "{current_exe}" >nul 2>&1
if errorlevel 1 (
    timeout /t 1 /nobreak >nul
    set /a RETRY_MOVE+=1
    if %RETRY_MOVE% leq 30 goto move_loop
)

:: 3. Wagtlaýyn .new faýl galan bolsa öçürýäris
if exist "{new_file_path}" del /f /q "{new_file_path}" >nul 2>&1

:: 4. Täzelenen programmany işledýäris
start "" "{current_exe}"

:: 5. Bu bat faýly öçürýäris
del "%~f0" & exit
"""

    with open(bat_path, "w", encoding="utf-8") as f:
        f.write(bat_content)

    creationflags = (
        getattr(subprocess, "DETACHED_PROCESS", 0)
        | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    )

    subprocess.Popen(
        ["cmd.exe", "/c", bat_path],
        creationflags=creationflags,
        close_fds=True,
    )

    # os._exit(0) çagyrýarys - Tkinter SystemExit-i tutmazlygy üçin prosesi birden ýapýar!
    os._exit(0)


