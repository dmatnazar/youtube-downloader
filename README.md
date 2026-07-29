# YouTube Downloader (Windows üçin) — Modular wersiýa

Python bilen ýazylan, owadan interfeýsli (customtkinter), çalt işleýän
(worker thread pool) we **awtomatik özi-özüni täzeleýän** (GitHub Releases
arkaly) YouTube ýükleýji programma.

## 📁 Taslama gurluşy (Modular Architecture)

```
ytdownloader/
│   main.py               ← Girişnokat, diňe programmany başladýar
│   requirements.txt
│   README.md
│   downloader.ico         ← Siziň goýan ikonyňyz
│
├───ffmpeg/                ← Siziň goýan ffmpeg (bin/ffmpeg.exe we ş.m.)
│   └───bin/
│           ffmpeg.exe
│
└───app/                   ← Ähli programma logikasy şu paketiň içinde
    │   __init__.py
    │   config.py           ← Wersiýa, GitHub sazlamalary, worker limitleri
    │   utils.py             ← base_dir(), sanitize_filename()
    │   ffmpeg_utils.py      ← ffmpeg tapmak, hil (format) opsiýalary
    │   download_task.py     ← DownloadTask klasy (pause/resume/stop logikasy)
    │   updater.py           ← GitHub täzelenme barlagy + ýükleme + gurnama
    │   tray.py              ← Windows tray ikony dolandyryjy (pystray)
    │
    └───ui/                 ← Grafiki interfeýs bölegi
            __init__.py
            main_window.py    ← Esasy penjire (App klasy)
            update_dialog.py  ← "Täze wersiýa bar" dialog penjiresi
```

**Näme üçin şeýle bölündi:**
- `config.py` — ähli sazlamalar bir ýerde, başga faýllara degmän üýtgedip bolýar
- `updater.py` — täzelenme logikasy UI-dan doly aýry, synap görmek/üýtgetmek aňsat
- `download_task.py` — ýükleme logikasy UI-dan aýry, näçe ýer islese-de ulanyp bolýar
- `tray.py` — pystray bilen baglanyşykly ähli kod bir ýerde jemlenen
- `ui/` — diňe görnüşe (interfeýse) degişli kod, logikany garyşdyrmaýar

## ✨ Aýratynlyklary

- 🎨 Häzirki zaman, garaňky temaly UI (customtkinter)
- ⚡ Worker sanyny özüňiz sazlap bilýän slider (1-8 aralygynda)
- 📥 Birnäçe linki bir gezekde goýup, hemmesini nobat bilen ýüklemek
- 📋 Paste we 🗑 Clear düwmeleri
- ⏸ / ▶ Duruzmak-dowam etdirmek — her ýükleme üçin aýratyn, real wagtda
- ⏹ Bes etmek — her ýükleme üçin aýratyn
- 🧹 Tamamlanan ýüklemeleri sanawdan arassalamak
- 🛡 Howpsuz ýapylyş — ýüklemeler dowam edýän wagty ýapsaňyz, tray-a gizlener
- 🔄 **Awtomatik täzelenme barlagy** — programma her açylanda GitHub-dan täze
  wersiýa barmy diýip barlaýar (sessiz, arka fonda)
- 🔍 **"🔄 Täzelenmäni barla" düwmesi** — islän wagtyňyz elle barlamak üçin
- ⬇ Täze wersiýa tapylsa: düşündiriş (changelog) bilen dialog çykýar,
  "Täzele" basylsa ýükleme progress bar bilen görkezilýär, gutarandan soň
  programma **awtomatik täzelenip, gaýtadan başlaýar** (.exe rejiminde)
- 🎚 Hil saýlamak: 1080p, 720p, 480p ýa-da diňe ses (MP3)
- 📁 Ýatda saklanjak papkany saýlamak
- 📊 Her wideo üçin aýratyn progress bar we tizlik görkezmesi

## 🔧 Gurnamak

```bash
pip install -r requirements.txt
```

`pystray` we `pillow` **islege bagly** — bolmasa-da programma işleýär, diňe
tray-a gizlenmek mümkinçiligi bolmaz.

## ▶️ Işletmek

```bash
python main.py
```

## 🔄 Täzelenme (Auto-Update) ulgamyny sazlamak — GitHub bilen

Bu iň möhüm bölek — programmaňyzy GitHub arkaly täzeledip bilmek üçin
şu ädimleri ýerine ýetiriň:

### 1-nji ädim — `app/config.py`-y sazlaň

```python
GITHUB_OWNER = "dmatnazar"   # mysal: "matnazar"
GITHUB_REPO = "SENIN_REPO_ADYN"               # mysal: "youtube-downloader"
UPDATE_ASSET_NAME = "YouTubeDownloader.exe"   # Release-e goşjak .exe faýlyň ADY
```

### 2-nji ädim — Her täze wersiýa üçin `APP_VERSION`-y ýokarlandyryň

`app/config.py`-daky `APP_VERSION = "1.1.0"` setirini her relizde
ýokarlandyryň (mysal: `"1.2.0"`). Programma bu san bilen GitHub-daky iň
soňky "tag" san arasyndaky tapawudy deňeşdirýär.

### 3-nji ädim — .exe ýasaň (aşakdaky bölüme serediň) we GitHub-a ýükläň

1. GitHub repo-ňyzda **Releases** → **"Draft a new release"**
2. **Tag**: `v1.2.0` ýaly goýuň (öňündäki "v" harpy bolsun ýa-da bolmasyn,
   ikisi-de işleýär — kod muny özi tanaýar)
3. **Release title** we **description** ýazyň (bu "description" ulanyja
   "Näme täzelendi" bölüminde görkeziler)
4. **Attach binaries** ýerine ýasan `.exe` faýlyňyzy süýräň — faýlyň ady
   `config.py`-daky `UPDATE_ASSET_NAME` bilen **gabat gelmeli**
   (mysal: `YouTubeDownloader.exe`)
5. **"Publish release"** basyň

Indi ulanyjylaryň programmasy açylanda (ýa-da "🔄 Täzelenmäni barla"
basanda) awtomatik bu relizi tapyp, täzelenme teklip eder.

### Täzelenmäniň işleýiş tertibi

1. `updater.check_for_update()` → GitHub API-den `/releases/latest` alýar,
   `tag_name`-y `APP_VERSION` bilen deňeşdirýär
2. Täze bolsa → `UpdateDialog` açylýar (wersiýa, düşündiriş, "Täzele" düwmesi)
3. "Täzele" basylsa → `.exe` faýly wagtlaýyn ada (`*.exe.new`) ýüklenýär,
   progress bar göni göz öňünde täzelenýär
4. Gutaransoň (.exe rejiminde işlände) → kiçijik `.bat` skript ýasalyp
   işledilýär: ol programmanyň doly ýapylanyny garaşýar, köne `.exe`-ni
   täzesi bilen çalyşýar, we programmany gaýtadan başladýar
5. `.py` skript hökmünde (frozen däl) işlände — özüni awtomatik çalyşyp
   bilmeýär, şonuň üçin diňe ýüklenen faýlyň ýerini görkezip, el bilen
   çalyşmagy maslahat berýär

## 📦 .exe faýl ýasamak (ikon we ffmpeg bilen bile)

Taslama papkaňyz şeýle bolmaly:

```
YourProject\
│   main.py
│   requirements.txt
│   downloader.ico
│   app\ ...
│
└───ffmpeg\
    └───bin\
            ffmpeg.exe
```

### 1-nji usul — .exe ýanyndaky "ffmpeg" papkasy bilen bile paýlaşmak (maslahat berilýän)

```bash
pip install pyinstaller
pyinstaller --noconsole --onefile --name YouTubeDownloader --icon=downloader.ico main.py
```

`dist\YouTubeDownloader.exe` ýasalandan soň, **`ffmpeg` papkasyny** hem
`dist` papkasynyň içine göçüriň.

> ⚠️ **Möhüm**: `.exe` faýlyň ady GitHub-a goýjak `UPDATE_ASSET_NAME` bilen
> gabat gelmese-de düzgün işleýär (täzelenme ulgamy `sys.executable` arkaly
> häzirki işleýän `.exe`-iň ýoluny özi tapýar) — diňe **GitHub-a
> ýüklejek faýlyň ady** `config.py`-daky `UPDATE_ASSET_NAME` bilen
> gabat gelmeli.

### 2-nji usul — ffmpeg-i .exe-iň içine gaplamak

```bash
pyinstaller --noconsole --onefile --name YouTubeDownloader --icon=downloader.ico --add-data "ffmpeg;ffmpeg" main.py
```

Taýýar `.exe` faýl `dist\` papkasynda peýda bolar.

## 🖥 Ulanylyşy

1. Programmany açyň — birnäçe sekuntdan awtomatik täzelenme barlanýar (sessiz)
2. Ýokarky meýdana bir ýa-da birnäçe YouTube linkini goýuň (📋 Paste bilen
   clipboard-dan çalt goýup bolýar)
3. Hil derejesini we worker sanyny (slider bilen) saýlaň
4. Ýatda saklanjak papkany saýlaň
5. "⬇ Ýüklemäni başlat" basyň
6. Her wideo üçin aýratyn progress bar, ⏸ Pause/▶ Resume we ⏹ Stop
   düwmeleri peýda bolar
7. Islendik wagt "🔄 Täzelenmäni barla" basyp, elle täzelenme barlap bilersiňiz
8. Ýüklemeler dowam edýän wagty penjirä ýapsaňyz — programma tray-a gizlener

## ⚠️ Belli bir zatlar

- Kod diňe şahsy/kanuny maksatlar üçin niýetlenendir; awtorlyk hukugy
  goralýan mazmuny ýüklände degişli kanunlara we YouTube-yň hyzmat
  şertlerine eýeriň.
- `app/config.py`-daky `MAX_WORKERS_LIMIT`, `DEFAULT_WORKERS` ýaly
  bahalary isleýşiňiz ýaly üýtgedip bilersiňiz.
- Täzelenme ulgamy diňe **jemgyýetçilik (public)** GitHub repo-lar bilen
  synalgy — hususy (private) repo ulansaňyz, GitHub API-e token
  (Authorization header) goşmaly bolarsyňyz.
