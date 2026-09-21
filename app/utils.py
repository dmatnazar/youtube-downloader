"""Umumy kömekçi funksiýalar (faýl ýollary, ady arassalamak we ş.m.)."""

import os
import re
import sys


def base_dir() -> str:
    """
    .exe (PyInstaller --onefile) hökmünde işlese - .exe faýlyň ýerleşýän papkasyny,
    .py skript hökmünde işlese - taslamanyň düýp papkasyny (bu faýlyň iki derejeli
    ýokarsyny, ýagny "app" papkasynyň ata-babasyny) gaýtarýar.
    """
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    # bu faýl: <taslama>/app/utils.py -> dirname -> <taslama>/app -> dirname -> <taslama>
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sanitize_filename(name: str) -> str:
    """Faýl adynda bolup bilmejek nyşanlary '_' bilen çalyşýar."""
    return re.sub(r'[\\/*?:"<>|]', "_", name)


def get_system_ram_gb() -> float:
    """
    Sistemiň jemi RAM mukdaryny GB-da gaýtarýar.
    Windows-da ctypes bilen, beýleki OS-larda /proc ýa-da fallback.
    """
    # 1) Windows GlobalMemoryStatusEx
    if sys.platform == "win32":
        try:
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return stat.ullTotalPhys / (1024 ** 3)
        except Exception:
            pass

    # 2) Linux /proc/meminfo
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    kb = int(line.split()[1])
                    return kb / (1024 ** 2)
    except Exception:
        pass

    # 3) psutil (eger gurulan bolsa)
    try:
        import psutil
        return psutil.virtual_memory().total / (1024 ** 3)
    except Exception:
        pass

    return 4.0  # bilmedik bolsa 4 GB hasapla


def get_default_workers(max_limit: int = 64) -> int:
    """
    RAM-a görä default worker sany:
      workers ≈ RAM_GB * 2  (mysal: 4 GB → 8, 16 GB → 32)
      iň az 1, iň köp max_limit (64)
    """
    ram_gb = get_system_ram_gb()
    workers = int(round(ram_gb * 2))
    return max(1, min(max_limit, workers))
