"""Application configuration management with JSON persistence."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


def get_data_dir() -> Path:
    """Return persistent data directory for database and settings (Windows & macOS)."""
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "LumenWord"
    elif os.environ.get("LOCALAPPDATA"):
        base = Path(os.environ["LOCALAPPDATA"]) / "LumenWord"
    else:
        base = Path.home() / ".lumenword"
    base.mkdir(parents=True, exist_ok=True)
    return base


DEFAULT_BLACKLIST = (
    [
        "visual studio code",
        "pycharm",
        "terminal",
        "iterm2",
        "finder",
        "xcode",
    ]
    if sys.platform == "darwin"
    else [
        "code.exe",
        "pycharm64.exe",
        "idea64.exe",
        "devenv.exe",
        "windowsterminal.exe",
        "powershell.exe",
        "cmd.exe",
        "explorer.exe",
    ]
)


@dataclass
class AppConfig:
    # Trigger settings
    enabled: bool = True
    trigger_mode: str = "icon"  # "icon" | "direct" | "hotkey"
    hover_to_expand: bool = True
    hotkey: str = "<alt>+q"
    ignore_non_english: bool = True
    min_word_length: int = 2
    max_text_length: int = 180

    # UI & Theme
    theme: str = "light"  # "light" | "dark"
    enable_glass: bool = True
    auto_record_source: bool = True
    pinned_paper: str = ""  # Fixed current paper name; overrides auto window title when set
    default_accent: str = "us"  # "us" | "uk"
    popup_opacity: float = 0.99

    # Popup card detail customization
    popup_detail_level: str = "standard"  # "minimal" | "standard" | "detailed" | "custom"
    popup_show_phonetics: bool = True
    popup_show_lemma: bool = True
    popup_show_academic: bool = True
    popup_show_examples: bool = False  # False = compact collapsed drawer (1-click expand); True = always open
    popup_show_source: bool = True
    popup_max_definitions: int = 4
    popup_font_scale: str = "normal"  # "compact" | "normal" | "comfortable"

    # Local dictionary & cache acceleration
    prefer_local_dict: bool = True

    # Blacklist (lowercase executable names)
    blacklist: list[str] = field(default_factory=lambda: list(DEFAULT_BLACKLIST))

    # Translation / LLM settings
    use_llm: bool = False
    llm_auto_enrich: bool = False  # If True, automatically call LLM alongside free dict
    llm_provider: str = "deepseek"  # "deepseek" | "openai" | "gemini" | "custom"
    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_api_key: str = ""
    llm_model: str = "deepseek-chat"
    llm_cached_models: list[str] = field(default_factory=list)
    llm_domain_hint: str = "科研文献 / 学术论文"

    # Vocabulary book preferences
    vocab_mask_meanings: bool = False
    vocab_sort_by: str = "last_seen"  # "last_seen" | "encounters" | "created" | "alpha"

    @classmethod
    def config_path(cls) -> Path:
        return get_data_dir() / "settings.json"

    @classmethod
    def load(cls) -> "AppConfig":
        path = cls.config_path()
        if not path.exists():
            cfg = cls()
            cfg.save()
            return cfg
        try:
            raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
            valid_fields = {f.name for f in cls.__dataclass_fields__.values()}
            filtered = {k: v for k, v in raw.items() if k in valid_fields}
            return cls(**filtered)
        except Exception:
            return cls()

    def save(self) -> None:
        path = self.config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


LLM_PRESETS: dict[str, dict[str, str]] = {
    "deepseek": {
        "label": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
    },
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
    "gemini": {
        "label": "Google Gemini (OpenAI 兼容)",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-2.5-flash",
    },
    "siliconflow": {
        "label": "硅基流动 SiliconFlow",
        "base_url": "https://api.siliconflow.cn/v1",
        "model": "deepseek-ai/DeepSeek-V3",
    },
    "custom": {
        "label": "自定义 OpenAI 兼容接口",
        "base_url": "",
        "model": "",
    },
}
