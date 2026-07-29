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
