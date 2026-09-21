"""
Umumy konstantalar we sazlamalar.
Täze relize goýberen wagtyňyz APP_VERSION-y ýokarlandyrmagy unutmaň —
programma GitHub-daky iň soňky "release" bilen deňeşdirip täzelenme barlaýar.
"""

APP_NAME = "YouTube Downloader"
APP_VERSION = "1.3.6"  # <-- HER RELIZDE ÝOKARLANDYRYŇ (mysal: "1.2.0")

# ---------------------------------------------------------------------------
# GitHub täzelenme (auto-update) sazlamalary
# ---------------------------------------------------------------------------
# Bulary öz GitHub ulanyjy adyňyza we repo adyňyza görä üýtgediň:
GITHUB_OWNER = "dmatnazar"
GITHUB_REPO = "youtube-downloader"

GITHUB_API_LATEST_RELEASE = (
    f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
)

# GitHub-yň "Releases" bölümine goşan .exe faýlyňyzyň ADY şuňa gabat gelmeli
# (Release ýasanyňyzda bu ady ulanyp faýl ýükläň):
UPDATE_ASSET_NAME = "YouTubeDownloader.exe"

# ---------------------------------------------------------------------------
# ffmpeg
# ---------------------------------------------------------------------------
# ffmpeg juda uly bolany üçin GitHub-a ýüklenmeýär (.gitignore-de bar).
# Google Drive-dan elle ýükläp, "ffmpeg/" papka ady bilen goýmaly:
FFMPEG_DOWNLOAD_URL = (
    "https://drive.google.com/drive/folders/1QV0HInBAfVWNO-4o3PXfKFz5ySibNfwh?usp=drive_link"
)

# ---------------------------------------------------------------------------
# Ýükleme (download) sazlamalary
# ---------------------------------------------------------------------------
# DEFAULT_WORKERS — programma açylanda RAM-a görä hasaplanýar (utils.get_default_workers)
MIN_WORKERS = 1
MAX_WORKERS_LIMIT = 64  # ulanyjynyň saýlap biljek iň ýokary worker sany

# ---------------------------------------------------------------------------
# Penjire ölçegleri
# ---------------------------------------------------------------------------
WINDOW_SIZE = "920x700"
WINDOW_MIN_SIZE = (820, 580)