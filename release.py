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


class ReleaseApp(tk.Tk):

    def __init__(self):
        super().__init__()

        self.title("YouTubeDownloader - Release Manager")
        self.geometry("520x480")
        self.resizable(False, False)

        # UI Dizayn stilizasiýasy
        self.style = ttk.Style(self)
        self.style.theme_use("clam")

        self.create_widgets()

    def create_widgets(self):
        # Başlyk
        title_label = ttk.Label(
            self,
            text="🚀 GitHub Release Awtomatizasiýasy",
            font=("Segoe UI", 14, "bold"),
        )
        title_label.pack(pady=15)

        # Main Form Frame
        form_frame = ttk.Frame(self, padding=15)
        form_frame.pack(fill="x")

        # 1. Wersiýa girizilýän ýer
        ttk.Label(
            form_frame,
            text="Täze Wersiýa (mysal: 1.2.0):",
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w")
        self.version_entry = ttk.Entry(
            form_frame, font=("Segoe UI", 10), width=30
        )
        self.version_entry.pack(fill="x", pady=(5, 15))

        # current version tapmaga synanyşýarys
        curr_ver = self.get_current_version()
        if curr_ver:
            self.version_entry.insert(0, curr_ver)

        # 2. Release Notes girizilýän ýer
        ttk.Label(
            form_frame,
            text="Nämeler täzelendi (Release Notes):",
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w")
        self.notes_text = tk.Text(
            form_frame,
            height=4,
            font=("Segoe UI", 9),
            relief="solid",
            borderwidth=1,
        )
        self.notes_text.pack(fill="x", pady=(5, 15))

        # Button
        self.btn_run = tk.Button(
            self,
            text="🚀 Release Döret we Ýükle",
            bg="#28a745",
            fg="white",
            font=("Segoe UI", 11, "bold"),
            relief="flat",
            activebackground="#218838",
            activeforeground="white",
            command=self.start_release_thread,
        )
        self.btn_run.pack(fill="x", padx=15, ipady=5)

        # Log Çykyş Penjiresi
        ttk.Label(
            self, text="Iş prosesi (Log):", font=("Segoe UI", 9, "bold")
        ).pack(anchor="w", padx=15, pady=(15, 2))
        self.log_text = tk.Text(
            self,
            height=8,
            bg="#1e1e1e",
            fg="#00ff00",
            font=("Consolas", 9),
            state="disabled",
        )
        self.log_text.pack(fill="both", expand=True, padx=15, pady=(0, 15))

    def log(self, text: str):
        """Log penjiresine maglumat ýazýar."""
        self.log_text.config(state="normal")
        self.log_text.insert(tk.END, text + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state="disabled")

    def get_current_version(self) -> str:
        """Config faýlyndan häzirki wersiýany okaýar."""
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                match = re.search(r'APP_VERSION\s*=\s*["\'](.*?)["\']', f.read())
                if match:
                    return match.group(1)
        return ""

    def run_cmd(self, args: list[str]):
        """Komandany sub-process hökmünde işledip loga ýazýar."""
        self.log(f"➔ Ýerine ýetirilýär: {' '.join(args)}")
        result = subprocess.run(args, capture_output=True, text=True)
        if result.returncode != 0:
            raise Exception(
                f"Ýalňyşlyk ({' '.join(args)}):\n{result.stderr.strip()}"
            )

    def start_release_thread(self):
        """UI doňmazlygy üçin prozesi aýratyn thread-de işledýär."""
        version = self.version_entry.get().strip().lstrip("v")
        notes = self.notes_text.get("1.0", tk.END).strip()

        if not version:
            messagebox.showerror(
                "Säwlik", "Haýyş, täze wersiýa belgisini giriziň!"
            )
            return

        if not notes:
            notes = f"v{version} täzelenmesi"

        self.btn_run.config(state="disabled", bg="#6c757d")
        threading.Thread(
            target=self.process_release,
            args=(version, notes),
            daemon=True,
        ).start()

    def process_release(self, version: str, notes: str):
        tag_name = f"v{version}"
        try:
            # 1. config.py täzelemek
            self.log("--- [1/5] app/config.py täzelenýär ---")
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
                self.log(f"✅ config.py v{version} edildi.")
            else:
                raise Exception(f"{CONFIG_FILE} tapylmady!")

            # 2. Git Commit & Push
            self.log("\n--- [2/5] Git Commit we Push ---")
            self.run_cmd(["git", "add", "-A"])
            self.run_cmd(["git", "commit", "-m", f"{tag_name}: {notes}"])
            self.run_cmd(["git", "push", "origin", "main"])

            # 3. PyInstaller Build
            self.log("\n--- [3/5] .exe Ýasalýar (PyInstaller) ---")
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
                raise Exception(f"{DIST_EXE_PATH} döredilmedi!")

            # 4. Git Tag
            self.log("\n--- [4/5] Git Tag ýollanýar ---")
            self.run_cmd(["git", "tag", tag_name])
            self.run_cmd(["git", "push", "origin", tag_name])

            # 5. GitHub Release
            self.log("\n--- [5/5] GitHub Release döredilýär ---")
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

            self.log(f"\n🎉 TABRIKLER! {tag_name} üstünlikli ýüklendi!")
            messagebox.showinfo(
                "Üstünlik", f"{tag_name} Release üstünlikli döredildi!"
            )

        except Exception as e:
            self.log(f"\n❌ SÄWLIK: {str(e)}")
            messagebox.showerror("Ýalňyşlyk", str(e))

        finally:
            self.btn_run.config(state="normal", bg="#28a745")


if __name__ == "__main__":
    app = ReleaseApp()
    app.mainloop()