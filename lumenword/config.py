"""Application configuration management with JSON persistence."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

APP_VERSION = "1.2.0"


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
    # Translation / Language settings
    ui_lang: str = "zh"  # "zh" | "en"
    source_lang: str = "auto"
    target_lang: str = "zh-CN"

    # Trigger settings
    enabled: bool = True
    trigger_mode: str = "icon"  # "icon" | "direct" | "hotkey"
    hover_to_expand: bool = True
    hotkey: str = "<alt>+q"
    ocr_hotkey: str = "<alt>+s"
    ignore_non_english: bool = True
    min_word_length: int = 2
    max_text_length: int = 2000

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
    llm_prompt_preset: str = "general"  # "general" | "biomedical" | "cs_ai" | "humanities" | "custom"
    llm_custom_word_prompt: str = ""
    llm_custom_polish_prompt: str = ""
    github_repo: str = ""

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


SUPPORTED_SOURCE_LANGUAGES: list[tuple[str, str]] = [
    ("auto", "自动识别"),
    ("en", "英语"),
    ("zh-CN", "简体中文"),
    ("zh-TW", "繁體中文"),
    ("ja", "日语"),
    ("ko", "韩语"),
    ("fr", "法语"),
    ("de", "德语"),
    ("es", "西班牙语"),
    ("ru", "俄语"),
]

SUPPORTED_TARGET_LANGUAGES: list[tuple[str, str]] = [
    ("zh-CN", "简体中文"),
    ("en", "英语"),
    ("zh-TW", "繁體中文"),
    ("ja", "日语"),
    ("ko", "韩语"),
    ("fr", "法语"),
    ("de", "德语"),
    ("es", "西班牙语"),
    ("ru", "俄语"),
]

LANG_SHORT_LABELS: dict[str, str] = {
    "auto": "自动",
    "en": "英",
    "zh-CN": "简中",
    "zh-TW": "繁中",
    "ja": "日",
    "ko": "韩",
    "fr": "法",
    "de": "德",
    "es": "西",
    "ru": "俄",
}

LANG_PROMPT_NAMES: dict[str, str] = {
    "en": "英语",
    "zh-CN": "简体中文",
    "zh-TW": "繁体中文",
    "ja": "日语",
    "ko": "韩语",
    "fr": "法语",
    "de": "德语",
    "es": "西班牙语",
    "ru": "俄语",
}


PROMPT_PRESETS: dict[str, dict[str, str]] = {
    "general": {
        "label_zh": "通用学术论文（默认）",
        "label_en": "General Academic (Default)",
        "word_hint": "注重学术论文中的高频精准义项，区分日常口语义与科研书面义。",
        "polish_hint": "保持客观严谨的学术表达，去除冗余修饰，增强逻辑连贯性。",
    },
    "biomedical": {
        "label_zh": "生物医学与生命科学",
        "label_en": "Biomedical & Life Sciences",
        "word_hint": "优先解释分子生物学、基因调控、单细胞测序、临床医学与实验统计语境下的专业含义。",
        "polish_hint": "采用 Nature/Cell/Science 生物医学期刊的精炼写法，精准保留实验条件与因果表述。",
    },
    "cs_ai": {
        "label_zh": "计算机科学与人工智能",
        "label_en": "Computer Science & AI",
        "word_hint": "优先解释机器学习、深度学习、因果推断、算法与系统架构中的术语含义。",
        "polish_hint": "采用 ICML/NeurIPS/ICLR 顶会论文风格，强调方法论清晰度与定量严谨性。",
    },
    "humanities": {
        "label_zh": "人文社科与经管法学",
        "label_en": "Humanities, Social & Legal",
        "word_hint": "注重理论概念、历史/社会语境与细微语义差别，给出恰当的学术译名。",
        "polish_hint": "保持论证流畅、措辞典雅准确，避免过度技术化或生硬直译。",
    },
    "custom": {
        "label_zh": "自定义提示词",
        "label_en": "Custom Prompt",
        "word_hint": "",
        "polish_hint": "",
    },
}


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
