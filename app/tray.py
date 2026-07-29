"""Windows system tray ikony dolandyrmak (pystray arkaly, islege bagly)."""

import os
import threading
from typing import Callable, Optional

from . import config
from .utils import base_dir

try:
    import pystray
    from PIL import Image, ImageDraw
except Exception:
    # ImportError (kitaphana gurlanok) ýa-da başga backend-ýüklenme ýalňyşygy
    # (mysal üçin Linux-da GTK ýok bolsa) - ikisinde-de tray-y öçürip goýarys.
    pystray = None
    Image = None
    ImageDraw = None


def tray_available() -> bool:
    return pystray is not None


def load_tray_icon_image():
    """downloader.ico faýlyny (skript/exe gapdalynda) tapyp ulanýar,
    tapylmasa ýönekeý ýasalan ikon gaýtarýar. PIL ýok bolsa None."""
    if Image is None:
        return None

    ico_path = os.path.join(base_dir(), "downloader.ico")
    if os.path.isfile(ico_path):
        try:
            return Image.open(ico_path)
        except Exception:
            pass

    # Ýönekeý emeli ikon (ýaşyl tegelegiň içinde ak "▶" nyşany)
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((2, 2, 62, 62), fill=(31, 139, 76, 255))
    draw.polygon([(24, 18), (24, 46), (48, 32)], fill=(255, 255, 255, 255))
    return img


class TrayManager:
    """Tray ikonyny başladýar/ýapýar; UI bilen diňe çagyryş funksiýalary
    (callback) arkaly gatnaşyk edýär - göni Tk widget-lerine degmeýär."""

    def __init__(self, on_show: Callable[[], None], on_exit: Callable[[], None]):
        self.on_show = on_show
        self.on_exit = on_exit
        self.icon = None
        self._thread: Optional[threading.Thread] = None

    @property
    def is_running(self) -> bool:
        return self.icon is not None

    def start(self):
        if not tray_available() or self.icon is not None:
            return

        image = load_tray_icon_image()
        if image is None:
            return  # PIL-siz ikon ýasalyp bilinmez

        menu = pystray.Menu(
            pystray.MenuItem("Penjirani görkez", lambda icon, item: self.on_show(), default=True),
            pystray.MenuItem("Ählisini bes edip çyk", lambda icon, item: self.on_exit()),
        )
        self.icon = pystray.Icon("ytdownloader", image, config.APP_NAME, menu)
        self._thread = threading.Thread(target=self.icon.run, daemon=True)
        self._thread.start()

        threading.Timer(0.8, self._notify).start()

    def _notify(self):
        if self.icon is None:
            return
        try:
            self.icon.notify(
                "Ýüklemeler arka fonda dowam edýär. Görkezmek üçin tray ikonyna basyň.",
                config.APP_NAME,
            )
        except Exception:
            pass

    def stop(self):
        if self.icon is not None:
            try:
                self.icon.stop()
            except Exception:
                pass
            self.icon = None
