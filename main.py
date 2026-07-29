"""
YouTube Downloader - Windows üçin
=================================
Girişnokat (entry point). Ähli logika "app" paketiniň içinde, modul-modul
bölünen görnüşde ýerleşýär (app/config.py, app/updater.py, app/tray.py,
app/download_task.py, app/ffmpeg_utils.py, app/ui/...).

Işletmek:
    python main.py

.exe faýl ýasamak (Windows-da, ikon we ffmpeg bilen bile) - README.md-de
doly düşündirişi bar. Gysgaça:
    pip install pyinstaller
    pyinstaller --noconsole --onefile --name YouTubeDownloader --icon=downloader.ico main.py
"""

from app.ui.main_window import App


def main():
    app = App()
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()


if __name__ == "__main__":
    main()
