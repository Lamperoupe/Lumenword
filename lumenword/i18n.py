"""Lightweight bilingual (简体中文 / English) internationalization module for LumenWord."""

from __future__ import annotations

UI_LANGUAGES: list[tuple[str, str]] = [
    ("zh", "简体中文"),
    ("en", "English"),
]

_LANG_LABELS_EN: dict[str, str] = {
    "auto": "Auto",
    "en": "English",
    "zh-CN": "Chinese",
    "zh-TW": "Trad. ZH",
    "ja": "Japanese",
    "ko": "Korean",
    "fr": "French",
    "de": "German",
    "es": "Spanish",
    "ru": "Russian",
}

_LANG_LABELS_ZH: dict[str, str] = {
    "auto": "自动识别",
    "en": "英语",
    "zh-CN": "简体中文",
    "zh-TW": "繁體中文",
    "ja": "日语",
    "ko": "韩语",
    "fr": "法语",
    "de": "德语",
    "es": "西班牙语",
    "ru": "俄语",
}

_LANG_SHORT_EN: dict[str, str] = {
    "auto": "Auto",
    "en": "EN",
    "zh-CN": "ZH",
    "zh-TW": "TW",
    "ja": "JA",
    "ko": "KO",
    "fr": "FR",
    "de": "DE",
    "es": "ES",
    "ru": "RU",
}

_LANG_SHORT_ZH: dict[str, str] = {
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

_SOURCE_ORDER = ["auto", "en", "zh-CN", "zh-TW", "ja", "ko", "fr", "de", "es", "ru"]
_TARGET_ORDER = ["zh-CN", "en", "zh-TW", "ja", "ko", "fr", "de", "es", "ru"]

_STRINGS: dict[str, tuple[str, str]] = {
    # Common
    "cancel": ("取消", "Cancel"),
    "close": ("关闭", "Close"),
    "save": ("保存", "Save"),
    "save_apply": ("保存并应用", "Save & Apply"),
    "apply": ("应用", "Apply"),
    "add": ("添加", "Add"),
    "refresh": ("刷新", "Refresh"),
    "remove": ("移除选中", "Remove"),
    "show": ("显示", "Show"),
    "reset_default": ("恢复默认", "Reset"),
    "minimize": ("最小化", "Minimize"),
    "maximize": ("最大化 / 还原", "Maximize / Restore"),
    "hide_to_tray": ("隐藏到系统托盘（划词继续运行）", "Hide to tray (capture stays active)"),
    # Floating icon
    "float_tooltip": (
        "LumenWord 划词翻译（点击或悬停展开）",
        "LumenWord Translate (click or hover to expand)",
    ),
    # Tray
    "tray_running": ("LumenWord · 划词运行中", "LumenWord · Active"),
    "tray_paused": ("LumenWord · 划词已暂停", "LumenWord · Paused"),
    "tray_open_vocab": ("打开单词本", "Open Vocabulary Book"),
    "tray_pause": ("暂停划词监听", "Pause Capture"),
    "tray_resume": ("恢复划词监听", "Resume Capture"),
    "tray_import": ("导入词库 / 单词本", "Import Dictionary / Vocab"),
    "tray_mode_menu": ("划词触发方式", "Trigger Mode"),
    "tray_mode_icon": ("迷你图标（推荐，防误触）", "Floating Icon (Recommended)"),
    "tray_mode_direct": ("划词后直接弹出卡片", "Direct Popup on Select"),
    "tray_mode_hotkey": ("仅快捷键触发", "Hotkey Only"),
    "tray_settings": ("偏好设置", "Preferences"),
    "tray_quit": ("退出 LumenWord", "Quit LumenWord"),
    "tray_tip_running": (
        "LumenWord — 划词翻译运行中（点击打开单词本）",
        "LumenWord — Active (click to open vocabulary book)",
    ),
    "tray_tip_paused": (
        "LumenWord — 划词已暂停（点击打开单词本）",
        "LumenWord — Paused (click to open vocabulary book)",
    ),
    "tray_notify_title": ("LumenWord 已在后台运行", "LumenWord is running in background"),
    "tray_notify_body": (
        "在任意文献软件中划词即可实时翻译",
        "Select text in any reader or browser to translate instantly",
    ),
    # Popup card (Word Mode)
    "pin_card_tip": ("钉住卡片（点击外部不自动关闭）", "Pin card (stay open on outside click)"),
    "open_vocab_tip": ("打开单词本", "Open Vocabulary Book"),
    "close_esc_tip": ("关闭 (Esc)", "Close (Esc)"),
    "swap_lang_tip": ("互换翻译语种", "Swap languages"),
    "example_hdr": ("例句", "Example"),
    "auto_sent_tag": ("自动抓句", "Auto-captured"),
    "cycle_ex_btn": ("换一句", "Next"),
    "paste_btn": ("粘贴", "Paste"),
    "paste_tip": ("从剪贴板粘贴文献原句并自动翻译", "Paste sentence from clipboard and translate"),
    "ai_sent_btn": ("AI 译句", "AI Explain"),
    "ai_sent_tip": ("翻译原句并生成该词在当前句子中的 AI 语境释义", "Translate sentence and generate AI contextual meaning"),
    "example_ph": (
        "自动识别文献原句，或点击「粘贴」填入原句…",
        "Auto-captured sentence, or click Paste to insert…",
    ),
    "example_trans_ph": (
        "例句翻译（可滚轮滑动查看完整译文）",
        "Sentence translation (scrollable)",
    ),
    "ctx_meaning_hdr": ("句中释义", "Contextual Meaning"),
    "ctx_meaning_ph": (
        "AI 给出该词在当前句中的专属释义（可手动微调）",
        "AI contextual meaning in this sentence (editable)",
    ),
    "paper_lbl": ("文献", "Paper"),
    "paper_ph": ("当前阅读文献名称", "Current paper title"),
    "pin_btn": ("固定", "Pin"),
    "pinned_btn": ("已固定", "Pinned"),
    "pin_paper_tip": ("固定当前文献名称，后续划词自动归属该文献", "Pin paper title for subsequent lookups"),
    "collapse_btn": ("收起", "Collapse"),
    "expand_ex_btn": ("例句与文献", "Examples"),
    "toggle_drawer_tip": ("展开或收起例句、句中释义与文献栏", "Show/hide example, context meaning & paper"),
    "add_vocab_btn": ("加入单词本", "Add to Vocab"),
    "add_example_btn": ("补充例句", "Add Example"),
    "searching": ("查询中…", "Looking up…"),
    "searching_defs": ("正在检索…", "Searching…"),
    "captured_sent": ("已抓取原句", "Sentence captured"),
    "in_vocab_hint": ("已在词本（可补例句）", "In vocab (can add example)"),
    "added_badge": ("已加入单词本", "Added to Vocab"),
    "saved_msg": ("已保存", "Saved"),
    "saved_with_ex": ("已保存（含例句）", "Saved (with example)"),
    "added_new_ex": ("已补充新例句", "Example added"),
    "already_exists": ("已存在，无需重复添加", "Already saved"),
    "lemma_prefix": ("词根 → {lemma}", "Lemma → {lemma}"),
    "academic_prefix": ("学术语境：{note}", "Academic Note: {note}"),
    "encounter_badge": ("已收藏 · 第 {n} 次{extra}", "Saved · Seen {n}×{extra}"),
    "extra_papers": (" · {n} 篇", " · {n} papers"),
    "badge_local": ("本地", "Local"),
    "badge_vocab": ("词本", "Vocab"),
    "badge_cache": ("缓存", "Cache"),
    "us_prefix": ("美", "US"),
    "uk_prefix": ("英", "UK"),
    "audio_lbl": ("发音", "Audio"),
    "clip_empty": ("剪贴板为空", "Clipboard is empty"),
    "enter_sent_first": ("请先填入原句", "Enter a sentence first"),
    "ai_analyzing_sent": ("AI 解析例句中…", "AI analyzing sentence…"),
    "sent_both_done": ("已生成译文与句中义", "Translation & context ready"),
    "sent_trans_done": ("例句已翻译", "Sentence translated"),
    "trans_failed": ("翻译失败", "Translation failed"),
    "enter_paper_first": ("请先输入文献名称", "Enter paper title first"),
    "paper_pinned_msg": ("已固定当前文献", "Paper pinned"),
    "paper_unpinned_msg": ("已取消固定", "Paper unpinned"),
    # Popup card (Paragraph / Academic Polish Mode)
    "para_title": ("段落翻译", "Paragraph Translation"),
    "para_src_hdr": ("原文", "Source"),
    "para_trans_hdr": ("译文", "Translation"),
    "para_translating": ("正在翻译段落…", "Translating paragraph…"),
    "para_grammar_btn": ("长难句拆解", "Grammar"),
    "para_grammar_hdr": ("AI 长难句拆解", "AI Grammar Breakdown"),
    "para_grammar_tip": ("调用 AI 拆解主干、从句结构与学术表达", "Analyze main clause, structure & key academic expressions"),
    "para_polish_btn": ("学术润色", "Polish"),
    "para_polish_hdr": ("AI 学术润色", "AI Academic Polish"),
    "para_polish_tip": ("调用 AI 改写为地道简洁的期刊学术表达", "Rewrite into concise publication-ready academic style"),
    "para_copy_btn": ("复制译文", "Copy"),
    "para_copied": ("已复制译文", "Translation copied"),
    "para_ai_running": ("AI 处理中…", "AI working…"),
    "para_ai_done": ("AI 分析完成", "AI ready"),
    "para_need_ai": (
        "请先在「偏好设置 → AI 模型与接口」配置 API Key 以启用长难句拆解与学术润色。",
        "Configure an API key in Preferences → AI Models to enable Grammar Breakdown & Academic Polish.",
    ),
    # Vocab Window
    "search_ph": ("搜索单词本，或输入生词按回车查词…", "Search vocab, or type a word & press Enter…"),
    "seg_all": ("全部", "All"),
    "seg_unmastered": ("学习中", "Learning"),
    "seg_frequent": ("高频", "Frequent"),
    "seg_mastered": ("已掌握", "Mastered"),
    "filter_all_papers": ("全部文献", "All Papers"),
    "filter_tags": ("标签", "Tags"),
    "sort_last_seen": ("最近", "Date"),
    "sort_encounters": ("频次", "Freq"),
    "sort_created": ("新增", "Newest"),
    "sort_alpha": ("A-Z", "A-Z"),
    "pin_paper_default": ("固定当前文献", "Pin Current Paper"),
    "pin_paper_active": ("当前文献: {name}", "Paper: {name}"),
    "listening_on": ("划词中", "Active"),
    "listening_off": ("已暂停", "Paused"),
    "self_test_btn": ("自测", "Mask"),
    "self_test_tip": ("遮挡释义自测模式", "Mask meanings for self-testing"),
    "flashcards_btn": ("抽卡", "Cards"),
    "flashcards_tip": ("抽卡复习模式", "Flashcard review"),
    "library_btn": ("词库", "Library"),
    "library_tip": ("导入本地极速词库或导出单词本", "Import dictionaries or export vocabulary"),
    "menu_import": ("导入词库 / 单词本（TXT / JSON / CSV）", "Import Dictionary / Vocab (TXT / JSON / CSV)"),
    "menu_export_csv": ("导出为 CSV（Excel 表格）", "Export CSV (Excel)"),
    "menu_export_anki": ("导出为 Anki 牌组（.tsv）", "Export Anki Deck (.tsv)"),
    "menu_export_md": ("导出为 Markdown（Obsidian / Notion）", "Export Markdown (Obsidian / Notion)"),
    "settings_tip": ("偏好设置", "Preferences"),
    "lang_pill_tip": ("点击切换划词与例句翻译语种", "Switch translation languages"),
    "empty_detail": (
        "选择左侧词条查看详情\n或在 Zotero、Edge、Acrobat 等任意软件中划词收藏生词",
        "Select a word on the left to view details,\nor highlight text in any PDF reader or browser to look up.",
    ),
    "masked_preview": ("释义已遮挡", "Meaning hidden"),
    "no_meaning": ("暂无释义", "No definition"),
    "mastered_tag": ("已掌握", "Mastered"),
    "mark_mastered": ("标为掌握", "Mark Mastered"),
    "reveal_btn": ("遮挡自测中 — 点击揭晓释义与例句译文", "Self-Test Mode — Click to reveal meaning & translation"),
    "examples_section": ("例句与句中释义", "Examples & Context"),
    "add_example_chip": ("添加例句", "Add Example"),
    "sources_section": ("出现过的文献", "Appeared in Papers"),
    "add_source_chip": ("添加文献", "Add Paper"),
    "tags_section": ("标签", "Tags"),
    "edit_tags_chip": ("编辑标签", "Edit Tags"),
    "stats_fmt": ("{words} 词 · 词库 {dicts}", "{words} words · {dicts} dict"),
    "stats_words_only": ("{words} 词", "{words} words"),
    # Popovers
    "pop_pin_title": ("固定当前阅读文献", "Pin Current Reading Paper"),
    "pop_pin_hint": (
        "固定后，所有划词将自动归属该文献名，避免识别为阅读器软件名。",
        "All lookups will automatically link to this paper title instead of the reader window title.",
    ),
    "pop_pin_ph": ("输入论文标题或从历史文献选择…", "Enter paper title or pick from history…"),
    "pop_pin_clear": ("取消固定", "Unpin"),
    "pop_pin_save": ("设为当前文献", "Set Active Paper"),
    "pop_lang_title": ("翻译语种设置", "Translation Languages"),
    "pop_lang_hint": (
        "支持多语种互译；选择「自动识别」时若划选中文将自动翻为英文。",
        "Supports multilingual translation. With Auto, selecting Chinese flips to English automatically.",
    ),
    "pop_lang_apply": ("应用语种", "Apply"),
    # Flashcards
    "fc_title": ("抽卡复习", "Flashcard Review"),
    "fc_audio": ("朗读发音", "Pronounce"),
    "fc_show_ans": ("显示释义", "Show Answer"),
    "fc_prev": ("上一个", "Prev"),
    "fc_next": ("下一个", "Next"),
    "fc_known": ("已掌握", "Mastered"),
    "fc_unknown": ("还需复习", "Keep Learning"),
    # Settings Dialog
    "set_title": ("偏好设置", "Preferences"),
    "set_tab_general": ("常规与外观", "General & Appearance"),
    "set_tab_popup": ("划词卡片与词库", "Popup & Dictionary"),
    "set_tab_llm": ("AI 模型与接口", "AI Models"),
    "set_tab_blacklist": ("防误触黑名单", "App Blacklist"),
    "set_ui_lang": ("界面语言", "Interface Language"),
    "set_enabled_row": ("监听状态", "Capture"),
    "set_enabled_chk": ("开启全局划词翻译监听", "Enable global text-selection capture"),
    "set_trigger_row": ("触发方式", "Trigger Mode"),
    "set_hover_row": ("悬停展开", "Hover Expand"),
    "set_hover_chk": ("鼠标悬停在迷你图标上自动展开卡片", "Expand card automatically on hover"),
    "set_hotkey_row": ("全局快捷键", "Global Hotkey"),
    "set_theme_row": ("配色主题", "Theme"),
    "set_theme_light": ("静谧瓷白（浅色毛玻璃）", "Light (Frosted Ceramic)"),
    "set_theme_dark": ("深空石墨（暗色毛玻璃）", "Dark (Frosted Graphite)"),
    "set_glass_row": ("毛玻璃效果", "Frosted Glass"),
    "set_glass_chk": ("开启左侧边栏与悬浮卡片毛玻璃质感", "Enable translucent frosted glass effect"),
    "set_trans_lang_row": ("翻译语种", "Translation Pair"),
    "set_filter_row": ("智能过滤", "Smart Filter"),
    "set_filter_chk": (
        "仅英文模式时忽略非英文内容（多语种模式自动放行，快捷键不受限）",
        "Ignore non-English text only when Source is English (all scripts allowed otherwise)",
    ),
    "set_source_row": ("文献来源", "Paper Source"),
    "set_source_chk": (
        "未固定文献时，自动记录当前阅读软件的窗口标题",
        "Auto-record active window title when no paper is pinned",
    ),
    "set_detail_row": ("显示详细度", "Detail Level"),
    "set_detail_minimal": ("极简模式 — 仅显示单词、音标与核心释义（不遮挡文献）", "Minimal — Word, phonetics & core definitions"),
    "set_detail_standard": ("标准模式 — 释义与遇词提示，例句折叠一键展开（推荐）", "Standard — Definitions & encounters, collapsible examples"),
    "set_detail_detailed": ("完整学术 — 默认展开自动抓句、AI 句中释义与文献栏", "Detailed — Auto-expanded examples, AI context & paper"),
    "set_detail_custom": ("自定义 — 按下方勾选项自由组合", "Custom — Pick modules below"),
    "set_font_row": ("卡片字号", "Card Font Size"),
    "set_font_compact": ("紧凑（适合小屏/密集阅读）", "Compact"),
    "set_font_normal": ("标准（默认）", "Normal (Default)"),
    "set_font_comfortable": ("舒适（大字号更护眼）", "Comfortable (Larger)"),
    "set_max_defs_row": ("最多释义条数", "Max Definitions"),
    "set_modules_row": ("自定义模块", "Modules"),
    "set_mod_phonetics": ("显示美/英音标与点击发音按钮", "Show phonetics & audio buttons"),
    "set_mod_lemma": ("显示词形还原徽章（如 inhibited → inhibit）", "Show lemma badge (e.g. inhibited → inhibit)"),
    "set_mod_academic": ("显示专业/学术语境释义条", "Show academic context note"),
    "set_mod_examples": (
        "默认展开例句、译文与 AI 句中释义编辑区（关闭时卡片更精简，可随时点开）",
        "Expand example & AI context panel by default",
    ),
    "set_mod_source": ("展开例句区时显示来源文献与固定按钮", "Show paper source row inside example panel"),
    "set_local_row": ("查词加速", "Local Speedup"),
    "set_local_chk": (
        "优先查询本地单词本与已导入词库（< 2ms 零网络延迟秒出）",
        "Prefer local vocabulary & imported dictionaries (< 1ms instant)",
    ),
    "set_manage_dict": ("管理 / 导入词库", "Manage / Import"),
    "set_llm_hint": (
        "填入 Base URL 与 API Key 后，点击「连接并获取模型」即可自动拉取该账号下全部可用模型并自由选择。",
        "Enter Base URL & API Key, then click Fetch Models to discover and choose any available model.",
    ),
    "set_llm_switch": ("功能开关", "Enable AI"),
    "set_llm_chk": (
        "启用 AI 学术增强（用于句中释义、长难句拆解与学术润色）",
        "Enable AI features (context meaning, grammar breakdown & academic polish)",
    ),
    "set_llm_auto_row": ("自动增强", "Auto Enrich"),
    "set_llm_auto_chk": ("每次划词后台自动补充 AI 学术语境解析", "Auto-enrich lookups with AI academic notes in background"),
    "set_llm_preset": ("服务预设", "Provider"),
    "set_llm_fetch": ("连接并获取模型", "Fetch Models"),
    "set_llm_fetching": ("正在连接…", "Fetching…"),
    "set_llm_model": ("选择模型", "Model"),
    "set_llm_domain": ("学科偏好", "Research Domain"),
    "set_llm_test": ("测试所选模型对话", "Test Selected Model"),
    "set_bl_tip": (
        "在以下程序窗口内鼠标划词时将自动静默，避免写代码或聊天时误触（快捷键仍可手动查词）：",
        "Mouse selection is ignored in these apps to avoid accidental popups (global hotkey still works):",
    ),
    "set_bl_add_running": ("添加选中程序", "Add Selected"),
    "set_bl_manual_ph": ("手动输入进程名，如 wechat.exe", "Process name, e.g. wechat.exe"),
    # Import Dialog
    "imp_title": ("导入单词本与本地极速词库", "Import Vocabulary & Local Dictionaries"),
    "imp_desc": (
        "支持导入 .txt / .json / .csv / .tsv 格式的词表或词典。"
        "导入「本地极速词库」后，划词优先在本地内存索引检索（零网络延迟秒出释义）。",
        "Supports .txt / .json / .csv / .tsv files. Importing into Local Dictionary enables instant sub-millisecond offline lookup.",
    ),
    "imp_path_ph": ("选择本地 .txt / .json / .csv / .tsv 文件…", "Choose a .txt / .json / .csv / .tsv file…"),
    "imp_choose": ("选择文件", "Browse"),
    "imp_radio_local": (
        "导入到「本地极速词库」（推荐大词典/考纲词表，毫秒级加速查词，不塞乱生词本）",
        "Import into Local Fast Dictionary (recommended for large wordlists, keeps vocab clean)",
    ),
    "imp_radio_vocab": (
        "导入到「我的生词本」（直接加入个人生词本，自动词形去重）",
        "Import into Personal Vocabulary Book (auto-deduplicated)",
    ),
    "imp_name_lbl": ("词库 / 来源名称", "Dictionary / Source Name"),
    "imp_name_ph": ("默认使用文件名，例如：GRE学术高频词", "Defaults to file name, e.g. GRE-Academic"),
    "imp_preview_empty": ("解析预览（尚未选择文件）", "Preview (no file selected)"),
    "imp_dicts_hdr": ("已导入的本地极速词库", "Installed Local Dictionaries"),
    "imp_del_dict": ("移除选中词库", "Remove Selected"),
    "imp_start": ("开始导入", "Import Now"),
    # OCR Screenshot Lookup
    "ocr_btn": ("OCR", "OCR"),
    "ocr_tip": ("截图 OCR 查词（识别扫描版 PDF / 图表文字）", "Screenshot OCR Lookup (scanned PDFs & figures)"),
    "ocr_tray": ("截图 OCR 查词", "Screenshot OCR Lookup"),
    "ocr_overlay_hint": (
        "拖拽框选屏幕区域进行 OCR 查词 · Esc 或右键取消",
        "Drag to select a region for OCR lookup · Esc or Right-click to cancel",
    ),
    "ocr_working": ("正在 OCR 识别文字…", "Recognizing text via OCR…"),
    "ocr_empty": ("未识别到有效文字，请框选清晰文字区域重试", "No readable text detected in selection"),
    "ocr_hotkey_row": ("OCR 快捷键", "OCR Hotkey"),
    # SM-2 Spaced Repetition
    "fc_again": ("忘记", "Again"),
    "fc_hard": ("模糊", "Hard"),
    "fc_good": ("掌握", "Good"),
    "fc_due_badge": ("待复习 · 第 {reps} 轮", "Due · Rep {reps}"),
    "fc_new_badge": ("新词待学", "New"),
    "fc_done_title": ("本轮复习已完成！", "Review Session Complete!"),
    "fc_done_sub": (
        "已根据 SM-2 记忆曲线安排下次复习时间，保持每日复习效果更佳。",
        "Next review dates have been scheduled with SM-2 spaced repetition.",
    ),
    "cards_due_fmt": ("抽卡 ({n})", "Cards ({n})"),
    "interval_min": ("{n}分钟", "{n}m"),
    "interval_day": ("{n}天", "{n}d"),
    # Custom AI Prompts & GitHub Updater
    "set_prompt_preset": ("提示词模板", "Prompt Preset"),
    "set_prompt_word": ("查词补充指令", "Word Prompt"),
    "set_prompt_polish": ("润色/拆解指令", "Polish Prompt"),
    "set_prompt_reset": ("恢复默认", "Reset"),
    "set_update_row": ("版本与更新", "Updates"),
    "set_repo_ph": ("GitHub 仓库，如 yourname/LumenWord", "GitHub repo, e.g. yourname/LumenWord"),
    "set_check_update": ("检查更新", "Check Updates"),
    "set_checking": ("检查中…", "Checking…"),
    "set_open_release": ("前往下载", "Download"),
}


def tr(key: str, lang: str = "zh", **kwargs: object) -> str:
    """Translate a UI string key into 'zh' or 'en' with optional format parameters."""
    pair = _STRINGS.get(key)
    if pair is None:
        return key
    text = pair[1] if lang == "en" else pair[0]
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text


def get_source_languages(ui_lang: str = "zh") -> list[tuple[str, str]]:
    table = _LANG_LABELS_EN if ui_lang == "en" else _LANG_LABELS_ZH
    return [(code, table.get(code, code)) for code in _SOURCE_ORDER]


def get_target_languages(ui_lang: str = "zh") -> list[tuple[str, str]]:
    table = _LANG_LABELS_EN if ui_lang == "en" else _LANG_LABELS_ZH
    return [(code, table.get(code, code)) for code in _TARGET_ORDER]


def get_lang_short_label(code: str, ui_lang: str = "zh") -> str:
    table = _LANG_SHORT_EN if ui_lang == "en" else _LANG_SHORT_ZH
    return table.get(code, code)


def get_lang_display_name(code: str, ui_lang: str = "zh") -> str:
    table = _LANG_LABELS_EN if ui_lang == "en" else _LANG_LABELS_ZH
    return table.get(code, code)
