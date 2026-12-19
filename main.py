# pip install yt-dlp imageio-ffmpeg pyinstaller
# python -m PyInstaller --onefile --noconsole --clean --name YDL --icon icon.ico --add-data "icon.ico;." --hidden-import=yt_dlp --collect-all imageio_ffmpeg main.py

import os
import re
import subprocess
import sys
import threading
import webbrowser
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import yt_dlp
import imageio_ffmpeg as ffmpeg

from i18n import LANGS, Translator, enable_dpi_awareness, ui_scale

AUTHOR = "kzt"
AUTHOR_URL = "https://github.com/kztdayo/Youtube-Downloader"

ERROR_COLOR = "#c00000"

STRINGS = {
    "ja": {
        "window_title": "YouTube ダウンローダー V2.0.1",
        "app_title": "YouTube ダウンローダー",
        "mode_mp3": "MP3（音声）",
        "mode_mp4": "MP4（動画）",
        "quality_mp3": "音質:",
        "quality_mp4": "画質（最大）:",
        "url_label": "YouTube の URL:",
        "paste": "貼り付け",
        "name_label": "ファイル名（空欄なら元動画のタイトル）:",
        "thumb": "サムネイルも保存する（jpg・同じ保存先／ファイル名）",
        "save_to": "保存先:",
        "change": "参照...",
        "open_folder": "フォルダを開く",
        "download": "ダウンロード",
        "downloading_btn": "ダウンロード中…",
        "input_error_title": "入力エラー",
        "input_error_msg": "YouTube の URL を入力してください",
        "preparing": "準備中…",
        "prog_download": "ダウンロード中",
        "prog_video": "映像を取得中",
        "prog_audio": "音声を取得中",
        "converting_mp3": "MP3 に変換中…",
        "merging_mp4": "MP4 にまとめています…",
        "saved": "保存しました",
        "failed_status": "ダウンロードに失敗しました",
        "failed_title": "失敗",
        "failed_msg": "ダウンロードに失敗しました:\n{message}",
        "choose_dir_title": "保存先を選択",
        "format": "形式",
        "menu_lang": "言語",
        "menu_help": "ヘルプ",
        "menu_author": "作者: {name}（GitHub を開く）",
    },
    "en": {
        "window_title": "YouTube Downloader V2.0.1",
        "app_title": "YouTube Downloader",
        "mode_mp3": "MP3 (audio)",
        "mode_mp4": "MP4 (video)",
        "quality_mp3": "Audio quality:",
        "quality_mp4": "Video quality (max):",
        "url_label": "YouTube URL:",
        "paste": "Paste",
        "name_label": "File name (leave blank to use the video title):",
        "thumb": "Also save thumbnail (jpg, same folder / file name)",
        "save_to": "Save to:",
        "change": "Browse...",
        "open_folder": "Open folder",
        "download": "Download",
        "downloading_btn": "Downloading…",
        "input_error_title": "Input error",
        "input_error_msg": "Please enter a YouTube URL.",
        "preparing": "Preparing…",
        "prog_download": "Downloading",
        "prog_video": "Fetching video",
        "prog_audio": "Fetching audio",
        "converting_mp3": "Converting to MP3…",
        "merging_mp4": "Merging into MP4…",
        "saved": "Saved",
        "failed_status": "Download failed",
        "failed_title": "Error",
        "failed_msg": "Download failed:\n{message}",
        "choose_dir_title": "Select save folder",
        "format": "Format",
        "menu_lang": "Language",
        "menu_help": "Help",
        "menu_author": "Author: {name} (open GitHub)",
    },
}

tr = Translator(STRINGS)

MODES = {
    "mp3": dict(
        default="192",
        options=[("128k", "128"), ("192k", "192"), ("256k", "256"), ("320k", "320")],
    ),
    "mp4": dict(
        default="1080",
        options=[("360p", "360"), ("480p", "480"), ("720p", "720"),
                 ("1080p", "1080"), ("1440p", "1440"), ("4K", "2160")],
    ),
}

DEFAULT_FOLDER = "YDL"

def clean_name(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|]', "_", name).strip().rstrip(".")
    return name.replace("%", "%%")


def resource_path(relative: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative)


def build_options(mode, quality, outtmpl, on_progress, on_post, thumbnail=False):
    opts = {
        "ffmpeg_location": ffmpeg.get_ffmpeg_exe(),
        "outtmpl": outtmpl,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "js_runtimes": {"deno": {}, "node": {}, "bun": {}, "quickjs": {}},
        "progress_hooks": [on_progress],
        "postprocessor_hooks": [on_post],
    }
    if mode == "mp3":
        opts.update({
            "format": "bestaudio/best",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": quality,
            }],
        })

    else:
        opts.update({

            "format": (
                f"bestvideo[height<={quality}]+bestaudio/"
                f"best[height<={quality}]"
            ),

            "merge_output_format": "mp4",

            "postprocessors": [{
                "key": "FFmpegVideoRemuxer",
                "preferedformat": "mp4",
            }],
        })

    if thumbnail:
        opts["writethumbnail"] = True
        opts["postprocessors"].append({
            "key": "FFmpegThumbnailsConvertor",
            "format": "jpg",
            "when": "before_dl",
        })
    return opts

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(tr("window_title"))
        try:
            self.iconbitmap(resource_path("icon.ico"))
        except tk.TclError:
            pass
        self.resizable(False, False)
        self.scale = ui_scale(self)

        self.mode = "mp3"
        self.quality = {k: m["default"] for k, m in MODES.items()}
        self.custom_dir = None
        self.last_dir = None
        self.busy = False
        self.var_thumb = tk.BooleanVar(value=False)
        self.var_mode = tk.StringVar(value=self.mode)
        self.var_lang = tk.StringVar(value=tr.lang)
        self.var_path = tk.StringVar()

        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")

        self.bind("<Return>", lambda e: self.start())
        self._build()
        self.set_mode("mp3")

    def px(self, value):
        return round(value * self.scale)

    def _build_menu(self):
        menu = tk.Menu(self)
        lang = tk.Menu(menu, tearoff=False)
        for code, name in LANGS.items():
            lang.add_radiobutton(label=name, value=code, variable=self.var_lang,
                                 command=lambda c=code: self.change_lang(c))
        menu.add_cascade(label=tr("menu_lang"), menu=lang)
        helpm = tk.Menu(menu, tearoff=False)
        helpm.add_command(label=tr("menu_author", name=AUTHOR),
                          command=lambda: webbrowser.open(AUTHOR_URL))
        menu.add_cascade(label=tr("menu_help"), menu=helpm)
        self.config(menu=menu)

    def _build(self):
        px = self.px
        self._build_menu()

        root = ttk.Frame(self, padding=px(12))
        root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=1, minsize=px(420))

        ttk.Label(root, text=tr("url_label")).grid(row=0, column=0, sticky="w")
        row = ttk.Frame(root)
        row.grid(row=1, column=0, sticky="ew", pady=(px(3), 0))
        self.url_entry = ttk.Entry(row)
        self.url_entry.pack(side="left", fill="x", expand=True)
        ttk.Button(row, text=tr("paste"), command=self.paste_url).pack(side="left", padx=(px(6), 0))

        box = ttk.LabelFrame(root, text=tr("format"), padding=(px(10), px(6), px(10), px(10)))
        box.grid(row=2, column=0, sticky="ew", pady=(px(10), 0))
        radios = ttk.Frame(box)
        radios.pack(fill="x")
        self.mode_btns = {}
        for key in MODES:
            b = ttk.Radiobutton(radios, text=tr("mode_" + key), value=key,
                                variable=self.var_mode,
                                command=lambda: self.set_mode(self.var_mode.get()))
            b.pack(side="left", padx=(0, px(18)))
            self.mode_btns[key] = b
        row = ttk.Frame(box)
        row.pack(fill="x", pady=(px(8), 0))
        self.quality_title = ttk.Label(row)
        self.quality_title.pack(side="left")
        self.quality_box = ttk.Combobox(row, state="readonly", width=10)
        self.quality_box.pack(side="left", padx=(px(8), 0))
        self.quality_box.bind("<<ComboboxSelected>>", self.pick_quality)

        ttk.Label(root, text=tr("name_label")).grid(row=3, column=0, sticky="w", pady=(px(10), 0))
        self.name_entry = ttk.Entry(root)
        self.name_entry.grid(row=4, column=0, sticky="ew", pady=(px(3), 0))

        self.chk_thumb = ttk.Checkbutton(root, text=tr("thumb"), variable=self.var_thumb)
        self.chk_thumb.grid(row=5, column=0, sticky="w", pady=(px(8), 0))

        ttk.Label(root, text=tr("save_to")).grid(row=6, column=0, sticky="w", pady=(px(10), 0))
        row = ttk.Frame(root)
        row.grid(row=7, column=0, sticky="ew", pady=(px(3), 0))
        ttk.Entry(row, textvariable=self.var_path, state="readonly").pack(
            side="left", fill="x", expand=True)
        ttk.Button(row, text=tr("change"), command=self.choose_dir).pack(side="left", padx=(px(6), 0))

        ttk.Separator(root).grid(row=8, column=0, sticky="ew", pady=(px(14), px(10)))

        self.bar = ttk.Progressbar(root, maximum=100, mode="determinate")
        self.bar.grid(row=9, column=0, sticky="ew")
        self.status = ttk.Label(root, text="", justify="left", wraplength=px(420))
        self.status.grid(row=10, column=0, sticky="w", pady=(px(4), 0))

        row = ttk.Frame(root)
        row.grid(row=11, column=0, sticky="ew", pady=(px(8), 0))
        self.go_btn = ttk.Button(row, default="active", command=self.start)
        self.go_btn.pack(side="right", ipadx=px(12))
        self.open_btn = ttk.Button(row, text=tr("open_folder"), command=self.open_folder)

    def change_lang(self, code):
        if self.busy or code == tr.lang:
            self.var_lang.set(tr.lang)
            return
        tr.set(code)
        url = self.url_entry.get()
        name = self.name_entry.get()

        for w in self.winfo_children():
            w.destroy()
        self.title(tr("window_title"))
        self._build()
        self.url_entry.insert(0, url)
        self.name_entry.insert(0, name)
        self.set_mode(self.mode)

    def set_mode(self, mode):
        if self.busy:
            return
        self.mode = mode
        self.var_mode.set(mode)

        self.quality_title.config(text=tr("quality_" + mode))
        self.render_quality()
        self.update_path_label()
        self.refresh_button()
        self.set_status("")
        self.open_btn.pack_forget()
        self.bar["value"] = 0

    def render_quality(self):
        options = MODES[self.mode]["options"]
        values = [value for _, value in options]
        self.quality_box.config(values=[text for text, _ in options])
        self.quality_box.current(values.index(self.quality[self.mode]))

    def pick_quality(self, event=None):
        if self.busy:
            return
        self.quality[self.mode] = MODES[self.mode]["options"][self.quality_box.current()][1]
        self.quality_box.selection_clear()

    def refresh_button(self):
        state = "disabled" if self.busy else "normal"
        for b in self.mode_btns.values():
            b.config(state=state)
        self.quality_box.config(state="disabled" if self.busy else "readonly")
        self.go_btn.config(text=tr("downloading_btn" if self.busy else "download"), state=state)

    def set_status(self, text, color=""):
        self.status.config(text=text, foreground=color)

    def save_dir(self):
        if self.custom_dir:
            return self.custom_dir
        return os.path.join(os.path.expanduser("~"), "Desktop", DEFAULT_FOLDER)

    def update_path_label(self):
        self.var_path.set(self.save_dir())

    def paste_url(self):
        try:
            text = self.clipboard_get().strip()
        except tk.TclError:
            return
        self.url_entry.delete(0, tk.END)
        self.url_entry.insert(0, text)

    def choose_dir(self):
        path = filedialog.askdirectory(title=tr("choose_dir_title"), initialdir=self.save_dir()
                                       if os.path.isdir(self.save_dir()) else os.path.expanduser("~"))
        if path:
            self.custom_dir = os.path.normpath(path)
            self.update_path_label()

    def open_folder(self):
        if not self.last_dir:
            return
        try:
            if sys.platform.startswith("win"):
                os.startfile(self.last_dir)
            elif sys.platform == "darwin":
                subprocess.run(["open", self.last_dir])
            else:
                subprocess.run(["xdg-open", self.last_dir])
        except OSError:
            pass

    def start(self):
        if self.busy:
            return
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showerror(tr("input_error_title"), tr("input_error_msg"))
            return

        mode = self.mode
        quality = self.quality[mode]
        name = clean_name(self.name_entry.get())
        save_dir = self.save_dir()
        thumbnail = self.var_thumb.get()

        self.busy = True
        self.refresh_button()
        self.bar["value"] = 0
        self.open_btn.pack_forget()
        self.chk_thumb.config(state="disabled")
        self.set_status(tr("preparing"))

        threading.Thread(target=self.worker,
                         args=(url, mode, quality, name, save_dir, thumbnail),
                         daemon=True).start()

    def worker(self, url, mode, quality, name, save_dir, thumbnail):
        def on_progress(d):
            if d["status"] != "downloading":
                return
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            if not total:
                return
            pct = d["downloaded_bytes"] / total * 100
            kind = tr("prog_download")
            if mode == "mp4":
                is_video = (d.get("info_dict") or {}).get("vcodec", "none") != "none"
                kind = tr("prog_video") if is_video else tr("prog_audio")
            self.after(0, self.show_progress, pct, f"{kind}  {pct:.0f}%")

        def on_post(d):
            if d["status"] == "started":
                label = tr("converting_mp3") if mode == "mp3" else tr("merging_mp4")
                self.after(0, self.show_progress, 100, label)

        try:
            os.makedirs(save_dir, exist_ok=True)
            base = name if name else "%(title)s"
            outtmpl = os.path.join(save_dir, f"{base}.%(ext)s")
            opts = build_options(mode, quality, outtmpl, on_progress, on_post, thumbnail)
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)
            self.after(0, self.on_done, save_dir, (info or {}).get("title", ""))
        except Exception as e:
            self.after(0, self.on_failed, str(e))

    def show_progress(self, pct, text):
        self.bar["value"] = pct
        self.set_status(text)

    def on_done(self, save_dir, title):
        self.busy = False
        self.last_dir = save_dir
        self.bar["value"] = 100
        self.set_status(f"{tr('saved')}\n{title}" if title else tr("saved"))
        self.open_btn.pack(side="left")
        self.url_entry.delete(0, tk.END)
        self.name_entry.delete(0, tk.END)
        self.chk_thumb.config(state="normal")
        self.refresh_button()
        self.open_folder()

    def on_failed(self, message):
        self.busy = False
        self.bar["value"] = 0
        self.set_status(tr("failed_status"), ERROR_COLOR)
        self.chk_thumb.config(state="normal")
        self.refresh_button()
        messagebox.showerror(tr("failed_title"), tr("failed_msg", message=message))

if __name__ == "__main__":
    enable_dpi_awareness()
    App().mainloop()