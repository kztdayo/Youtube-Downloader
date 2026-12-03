import json
import os

LANGS = {"ja": "日本語", "en": "English"}
CONFIG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "YDL")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")


def _system_lang() -> str:
    try:
        import ctypes
        primary = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
        return "ja" if primary == 0x11 else "en"
    except Exception:
        return "ja"


def load_lang() -> str:
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            lang = json.load(f).get("lang")
        if lang in LANGS:
            return lang
    except (OSError, ValueError, AttributeError):
        pass
    return _system_lang()


def save_lang(lang: str):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump({"lang": lang}, f)
    except OSError:
        pass


class Translator:

    def __init__(self, table: dict):
        self.table = table
        self.lang = load_lang()

    def __call__(self, key: str, **kw) -> str:
        s = self.table.get(self.lang, {}).get(key)
        if s is None:
            s = self.table["ja"].get(key, key)
        return s.format(**kw) if kw else s

    def set(self, lang: str):
        if lang in LANGS:
            self.lang = lang
            save_lang(lang)


def enable_dpi_awareness():
    # Tk を作る前に呼ぶ。呼ばないと高 DPI の画面で標準部品がぼやける。
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (ImportError, AttributeError, OSError):
        pass  # Windows 以外・古い Windows では OS の拡大表示に任せる


def ui_scale(widget) -> float:
    return widget.winfo_fpixels("1i") / 96.0