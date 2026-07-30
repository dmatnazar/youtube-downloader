import os
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk

# Sazlamalar
CONFIG_FILE = os.path.join("app", "config.py")
EXE_NAME = "YouTubeDownloader.exe"
DIST_EXE_PATH = os.path.join("dist", EXE_NAME)
ICON_PATH = "downloader.ico"


class ReleaseApp(tk.Tk):

    def __init__(self):
        super().__init__()

        self.title("YouTubeDownloader - Release Manager")
        self.geometry("560x540")
        self.resizable(False, False)

        # Penjire arka fon reňki (Dark Mode)
        self.configure(bg="#1e1e2e")

        # App ikonkasy
        if os.path.exists(ICON_PATH):
            try:
                self.iconbitmap(ICON_PATH)
            except Exception:
                pass

        # Dark Theme Sazlamalary (TTK Styles)
        self.setup_dark_theme()
        self.create_widgets()

    def setup_dark_theme(self):
        """TTK widgetlerini doly Dark Mode geçirýär"""
        self.style = ttk.Style(self)
        self.style.theme_use("clam")

        # Umumy reňkler
        BG_COLOR = "#1e1e2e"
        CARD_BG = "#24273a"
        TEXT_COLOR = "#cad3f5"
        ACCENT_COLOR = "#8b5cf6"

        # Frame & Label styles
        self.style.configure("TFrame", background=BG_COLOR)
        self.style.configure("Card.TFrame", background=CARD_BG)

        self.style.configure(
            "TLabel", background=BG_COLOR, foreground=TEXT_COLOR
        )
        self.style.configure(
            "Card.TLabel", background=CARD_BG, foreground=TEXT_COLOR
        )
        self.style.configure(
            "Header.TLabel",
            background=BG_COLOR,
            foreground="#c6a0f6",
            font=("Segoe UI", 13, "bold"),
        )
        self.style.configure(
            "SubHeader.TLabel",
            background=BG_COLOR,
            foreground="#a6adc8",
            font=("Segoe UI", 9),
        )

        # Entry Style
        self.style.configure(
            "TEntry",
            fieldbackground="#181825",
            foreground="#ffffff",
            insertcolor="#ffffff",
            borderwidth=0,
        )

        # Progress Bar Style
        self.style.configure(
            "Horizontal.TProgressbar",
            troughcolor="#181825",
            background="#a6e3a1",
            thickness=6,
        )

    def create_widgets(self):
        # 1. Header Section
        header_frame = tk.Frame(self, bg="#1e1e2e", padx=20, pady=12)
        header_frame.pack(fill="x")

        ttk.Label(
            header_frame,
            text="🚀 GitHub Release Manager",
            style="Header.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            header_frame,
            text="Awtomatiki build, git tag we GitHub reliz dolandyryşy",
            style="SubHeader.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        # Divider (Seredilýän çyzyk)
        tk.Frame(self, bg="#313244", height=1).pack(
            fill="x", padx=20, pady=(0, 10)
        )

        # 2. Card Content (Esasy Form)
        card_frame = tk.Frame(self, bg="#24273a", padx=15, pady=15)
        card_frame.pack(fill="x", padx=20, pady=5)

        # Wersiýa Girizmek
        ttk.Label(
            card_frame,
            text="🏷️ Täze Wersiýa (vX.X.X):",
            style="Card.TLabel",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")

        self.version_entry = ttk.Entry(
            card_frame, font=("Segoe UI", 10), width=35
        )
        self.version_entry.pack(fill="x", pady=(5, 12), ipady=3)

        curr_ver = self.get_current_version()
        if curr_ver:
            self.version_entry.insert(0, curr_ver)

        # Release Notes Girizmek
        ttk.Label(
            card_frame,
            text="📝 Üýtgeşmeler barada (Release Notes):",
            style="Card.TLabel",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")

        self.notes_text = tk.Text(
            card_frame,
            height=3,
            bg="#181825",
            fg="#cad3f5",
            insertbackground="#ffffff",
            font=("Segoe UI", 9),
            relief="flat",
            padx=8,
            pady=6,
        )
        self.notes_text.pack(fill="x", pady=(5, 5))

        # 3. Action Button (Görnükli Yaşyl Action Button)
        self.btn_run = tk.Button(
            self,
            text="⚡ RELIZI BAŞLAT WE ÝÜKLE",
            bg="#a6e3a1",
            fg="#11111b",
            activebackground="#94e2d5",
            activeforeground="#11111b",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            command=self.start_release_thread,
        )
        self.btn_run.pack(fill="x", padx=20, pady=(15, 5), ipady=6)

        # Progress bar
        self.progress = ttk.Progressbar(self, mode="indeterminate")

        # 4. Log Section
        log_header = tk.Frame(self, bg="#1e1e2e")
        log_header.pack(fill="x", padx=20, pady=(10, 2))

        ttk.Label(
            log_header,
            text="📊 Amallaryň Statusy (Log):",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")

        self.log_text = tk.Text(
            self,
            height=8,
            bg="#181825",
            fg="#a6e3a1",
            insertbackground="#ffffff",
            font=("Consolas", 9),
            state="disabled",
            relief="flat",
            padx=10,
            pady=8,
        )
        self.log_text.pack(fill="both", expand=True, padx=20, pady=(0, 15))

    def log(self, text: str):
        self.log_text.config(state="normal")
        self.log_text.insert(tk.END, text + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state="disabled")

    def get_current_version(self) -> str:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                match = re.search(r'APP_VERSION\s*=\s*["\'](.*?)["\']', f.read())
                if match:
                    return match.group(1)
        return ""

    def run_cmd(self, args: list[str]):
        self.log(f"➔ Ýerine ýetirilýär: {' '.join(args)}")
        result = subprocess.run(args, capture_output=True, text=True)
        if result.returncode != 0:
            raise Exception(
                f"Ýalňyşlyk ({' '.join(args)}):\n{result.stderr.strip()}"
            )

    def start_release_thread(self):
        version = self.version_entry.get().strip().lstrip("v")
        notes = self.notes_text.get("1.0", tk.END).strip()

        if not version:
            messagebox.showerror(
                "Säwlik", "Haýyş, täze wersiýa belgisini giriziň!"
            )
            return

        if not notes:
            notes = f"v{version} täzelenmesi"

        self.btn_run.config(
            state="disabled",
            text="⏳ Reliz prosesi gidip dur...",
            bg="#45475a",
            fg="#a6adc8",
        )
        self.progress.pack(fill="x", padx=20, pady=(5, 0))
        self.progress.start(10)

        threading.Thread(
            target=self.process_release,
            args=(version, notes),
            daemon=True,
        ).start()

    def process_release(self, version: str, notes: str):
        tag_name = f"v{version}"
        try:
            # 1. Config täzelemek
            self.log("⚙️ [1/5] app/config.py täzelenýär...")
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    content = f.read()
                updated = re.sub(
                    r'APP_VERSION\s*=\s*["\'].*?["\']',
                    f'APP_VERSION = "{version}"',
                    content,
                )
                with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                    f.write(updated)
                self.log(f"✅ config.py versiýasy v{version} yapyldy.")
            else:
                raise Exception(f"{CONFIG_FILE} tapylmady!")

            # 2. Git Commit
            self.log("\n📦 [2/5] Git Commit we Push edilýär...")
            self.run_cmd(["git", "add", "-A"])
            self.run_cmd(["git", "commit", "-m", f"{tag_name}: {notes}"])
            self.run_cmd(["git", "push", "origin", "main"])

            # 3. PyInstaller Build
            self.log("\n🔨 [3/5] .exe ýasalýar (PyInstaller)...")
            self.run_cmd(
                [
                    "pyinstaller",
                    "--noconsole",
                    "--onefile",
                    "--name",
                    "YouTubeDownloader",
                    "--icon=downloader.ico",
                    "main.py",
                ]
            )

            if not os.path.exists(DIST_EXE_PATH):
                raise Exception(f"{DIST_EXE_PATH} tapylmady!")

            # 4. Git Tag
            self.log("\n🏷️ [4/5] Git Tag döredilýär...")
            self.run_cmd(["git", "tag", tag_name])
            self.run_cmd(["git", "push", "origin", tag_name])

            # 5. GitHub Release
            self.log("\n🌐 [5/5] GitHub-a Release ýüklenýär...")
            self.run_cmd(
                [
                    "gh",
                    "release",
                    "create",
                    tag_name,
                    DIST_EXE_PATH,
                    "--title",
                    tag_name,
                    "--notes",
                    notes,
                ]
            )

            self.log(f"\n🎉 TABRIKLER! {tag_name} relizi üstünlikli tamamlandy!")
            messagebox.showinfo("Üstünlik", f"{tag_name} Release taýýar boldy!")

        except Exception as e:
            self.log(f"\n❌ SÄWLIK ÇYKDY: {str(e)}")
            messagebox.showerror("Ýalňyşlyk", str(e))

        finally:
            self.progress.stop()
            self.progress.pack_forget()
            self.btn_run.config(
                state="normal",
                text="⚡ RELIZI BAŞLAT WE ÝÜKLE",
                bg="#a6e3a1",
                fg="#11111b",
            )


if __name__ == "__main__":
    app = ReleaseApp()
    app.mainloop()