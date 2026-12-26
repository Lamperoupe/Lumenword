"""Frameless macOS-style Settings dialog with Popup Detail Level customization,
local dictionary speed settings, live API model discovery, and process blacklist.
"""

from __future__ import annotations

import sys
import threading

from PySide6.QtCore import QSize, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QCompleter,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from lumenword.config import APP_VERSION, AppConfig, LLM_PRESETS, PROMPT_PRESETS
from lumenword.i18n import (
    UI_LANGUAGES,
    get_source_languages,
    get_target_languages,
    tr,
)
from lumenword.styles import get_palette
from lumenword.translator import TranslationService
from lumenword.ui.glass import apply_acrylic_glass, update_rounded_region
from lumenword.ui.icons import draw_icon
from lumenword.updater import check_github_release
from lumenword.win_hooks import list_visible_app_processes

DETAIL_PRESETS: dict[str, dict[str, object]] = {
    "minimal": {
        "phonetics": True,
        "lemma": False,
        "academic": False,
        "examples": False,
        "source": False,
        "max_defs": 2,
    },
    "standard": {
        "phonetics": True,
        "lemma": True,
        "academic": True,
        "examples": False,
        "source": True,
        "max_defs": 4,
    },
    "detailed": {
        "phonetics": True,
        "lemma": True,
        "academic": True,
        "examples": True,
        "source": True,
        "max_defs": 6,
    },
}


class SettingsDialog(QDialog):
    """Frameless macOS-grade Preferences dialog."""

    settings_saved = Signal()
    open_import_requested = Signal()
    _models_fetched = Signal(bool, list, str)
    _test_result = Signal(bool, str)
    _update_checked = Signal(str, str, str, str)

    def __init__(
        self,
        config: AppConfig,
        translator: TranslationService,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config = config
        self.translator = translator
        self._fetched_models: list[str] = list(config.llm_cached_models or [])
        self._release_url: str = ""

        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.resize(650, 620)

        self._build_ui()
        self._load_values()
        self._models_fetched.connect(self._on_models_fetched)
        self._test_result.connect(self._on_test_result)
        self._update_checked.connect(self._on_update_checked)

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        apply_acrylic_glass(self, theme=self.config.theme, enabled=self.config.enable_glass, frameless=True, corner_radius=14)

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        if self.config.enable_glass and self.isVisible():
            update_rounded_region(self, corner_radius=14)

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() <= 46:
            wh = self.windowHandle()
            if wh:
                wh.startSystemMove()
                return
        super().mousePressEvent(event)

    def _build_ui(self) -> None:
        p = get_palette(self.config.theme)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        surface = QWidget()
        surface.setObjectName("DialogSurface")
        outer.addWidget(surface)

        root = QVBoxLayout(surface)
        root.setContentsMargins(20, 15, 20, 18)
        root.setSpacing(12)

        ul = self.config.ui_lang
        # Frameless header
        hdr = QHBoxLayout()
        title = QLabel(tr("set_title", ul))
        title.setStyleSheet("font-size: 15.5px; font-weight: 700; letter-spacing: -0.3px;")
        hdr.addWidget(title)
        hdr.addStretch(1)

        close_btn = QPushButton("")
        close_btn.setObjectName("WinCloseBtn")
        close_btn.setIcon(draw_icon("close", p["icon_muted"], 14))
        close_btn.setFixedSize(28, 28)
        close_btn.clicked.connect(self.reject)
        hdr.addWidget(close_btn)
        root.addLayout(hdr)

        tabs = QTabWidget()
        tabs.addTab(self._build_general_tab(), tr("set_tab_general", ul))
        tabs.addTab(self._build_popup_detail_tab(), tr("set_tab_popup", ul))
        tabs.addTab(self._build_llm_tab(), tr("set_tab_llm", ul))
        tabs.addTab(self._build_blacklist_tab(), tr("set_tab_blacklist", ul))
        root.addWidget(tabs, 1)

        footer = QHBoxLayout()
        footer.addStretch(1)
        cancel_btn = QPushButton(tr("cancel", ul))
        cancel_btn.clicked.connect(self.reject)
        footer.addWidget(cancel_btn)

        save_btn = QPushButton(tr("save_apply", ul))
        save_btn.setObjectName("PrimaryButton")
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self._save_and_close)
        footer.addWidget(save_btn)
        root.addLayout(footer)

    def _build_general_tab(self) -> QWidget:
        ul = self.config.ui_lang
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(12)
        form.setContentsMargins(8, 10, 8, 8)

        self.ui_lang_combo = QComboBox()
        for code, label in UI_LANGUAGES:
            self.ui_lang_combo.addItem(label, code)
        form.addRow(tr("set_ui_lang", ul), self.ui_lang_combo)

        self.enabled_chk = QCheckBox(tr("set_enabled_chk", ul))
        form.addRow(tr("set_enabled_row", ul), self.enabled_chk)

        self.trigger_combo = QComboBox()
        self.trigger_combo.addItem(tr("tray_mode_icon", ul), "icon")
        self.trigger_combo.addItem(tr("tray_mode_direct", ul), "direct")
        self.trigger_combo.addItem(tr("tray_mode_hotkey", ul), "hotkey")
        form.addRow(tr("set_trigger_row", ul), self.trigger_combo)

        self.hover_chk = QCheckBox(tr("set_hover_chk", ul))
        form.addRow(tr("set_hover_row", ul), self.hover_chk)

        hk_row = QHBoxLayout()
        hk_row.setSpacing(8)
        self.hotkey_edit = QLineEdit()
        self.hotkey_edit.setPlaceholderText("<alt>+q")
        hk_row.addWidget(self.hotkey_edit, 1)

        ocr_lbl = QLabel(tr("ocr_hotkey_row", ul))
        ocr_lbl.setObjectName("MutedLabel")
        hk_row.addWidget(ocr_lbl)

        self.ocr_hotkey_edit = QLineEdit()
        self.ocr_hotkey_edit.setPlaceholderText("<alt>+s")
        hk_row.addWidget(self.ocr_hotkey_edit, 1)
        form.addRow(tr("set_hotkey_row", ul), hk_row)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem(tr("set_theme_light", ul), "light")
        self.theme_combo.addItem(tr("set_theme_dark", ul), "dark")
        form.addRow(tr("set_theme_row", ul), self.theme_combo)

        self.glass_chk = QCheckBox(tr("set_glass_chk", ul))
        form.addRow(tr("set_glass_row", ul), self.glass_chk)

        lang_row = QHBoxLayout()
        lang_row.setSpacing(8)
        self.source_lang_combo = QComboBox()
        for code, label in get_source_languages(ul):
            self.source_lang_combo.addItem(label, code)
        lang_row.addWidget(self.source_lang_combo, 1)

        arrow_lbl = QLabel("→")
        arrow_lbl.setObjectName("MutedLabel")
        lang_row.addWidget(arrow_lbl)

        self.target_lang_combo = QComboBox()
        for code, label in get_target_languages(ul):
            self.target_lang_combo.addItem(label, code)
        lang_row.addWidget(self.target_lang_combo, 1)
        form.addRow(tr("set_trans_lang_row", ul), lang_row)

        self.ignore_non_en_chk = QCheckBox(tr("set_filter_chk", ul))
        form.addRow(tr("set_filter_row", ul), self.ignore_non_en_chk)

        self.auto_source_chk = QCheckBox(tr("set_source_chk", ul))
        form.addRow(tr("set_source_row", ul), self.auto_source_chk)

        # GitHub Release Version & Update Checker
        upd_box = QVBoxLayout()
        upd_box.setSpacing(5)
        upd_row = QHBoxLayout()
        upd_row.setSpacing(6)

        ver_badge = QLabel(f"v{APP_VERSION}")
        ver_badge.setObjectName("ModelBadge")
        upd_row.addWidget(ver_badge)

        self.github_repo_edit = QLineEdit()
        self.github_repo_edit.setPlaceholderText(tr("set_repo_ph", ul))
        upd_row.addWidget(self.github_repo_edit, 1)

        self.check_upd_btn = QPushButton(tr("set_check_update", ul))
        self.check_upd_btn.setObjectName("SmallChip")
        self.check_upd_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.check_upd_btn.clicked.connect(self._check_updates)
        upd_row.addWidget(self.check_upd_btn)

        self.open_rel_btn = QPushButton(tr("set_open_release", ul))
        self.open_rel_btn.setObjectName("PrimaryButton")
        self.open_rel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_rel_btn.clicked.connect(self._open_release_url)
        self.open_rel_btn.hide()
        upd_row.addWidget(self.open_rel_btn)

        upd_box.addLayout(upd_row)
        self.update_status_lbl = QLabel("")
        self.update_status_lbl.setObjectName("MutedLabel")
        self.update_status_lbl.hide()
        upd_box.addWidget(self.update_status_lbl)
        form.addRow(tr("set_update_row", ul), upd_box)

        return w

    def _build_popup_detail_tab(self) -> QWidget:
        ul = self.config.ui_lang
        p = get_palette(self.config.theme)
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(11)

        self.detail_preset_combo = QComboBox()
        self.detail_preset_combo.addItem(tr("set_detail_minimal", ul), "minimal")
        self.detail_preset_combo.addItem(tr("set_detail_standard", ul), "standard")
        self.detail_preset_combo.addItem(tr("set_detail_detailed", ul), "detailed")
        self.detail_preset_combo.addItem(tr("set_detail_custom", ul), "custom")
        self.detail_preset_combo.currentIndexChanged.connect(self._on_detail_preset_changed)
        form.addRow(tr("set_detail_row", ul), self.detail_preset_combo)

        self.font_scale_combo = QComboBox()
        self.font_scale_combo.addItem(tr("set_font_compact", ul), "compact")
        self.font_scale_combo.addItem(tr("set_font_normal", ul), "normal")
        self.font_scale_combo.addItem(tr("set_font_comfortable", ul), "comfortable")
        form.addRow(tr("set_font_row", ul), self.font_scale_combo)

        self.max_defs_spin = QSpinBox()
        self.max_defs_spin.setRange(1, 8)
        self.max_defs_spin.valueChanged.connect(self._mark_detail_custom)
        form.addRow(tr("set_max_defs_row", ul), self.max_defs_spin)

        toggles_box = QWidget()
        toggles_box.setObjectName("SubtleBox")
        tl = QVBoxLayout(toggles_box)
        tl.setContentsMargins(12, 10, 12, 10)
        tl.setSpacing(7)

        self.chk_show_phonetics = QCheckBox(tr("set_mod_phonetics", ul))
        self.chk_show_lemma = QCheckBox(tr("set_mod_lemma", ul))
        self.chk_show_academic = QCheckBox(tr("set_mod_academic", ul))
        self.chk_show_examples = QCheckBox(tr("set_mod_examples", ul))
        self.chk_show_source = QCheckBox(tr("set_mod_source", ul))

        for chk in (
            self.chk_show_phonetics,
            self.chk_show_lemma,
            self.chk_show_academic,
            self.chk_show_examples,
            self.chk_show_source,
        ):
            chk.clicked.connect(self._mark_detail_custom)
            tl.addWidget(chk)

        form.addRow(tr("set_modules_row", ul), toggles_box)

        # Local dictionary speed boost section
        local_row = QHBoxLayout()
        self.chk_prefer_local = QCheckBox(tr("set_local_chk", ul))
        local_row.addWidget(self.chk_prefer_local, 1)

        import_btn = QPushButton(tr("set_manage_dict", ul))
        import_btn.setObjectName("SmallChip")
        import_btn.setIcon(draw_icon("upload", p["icon"], 12))
        import_btn.setIconSize(QSize(12, 12))
        import_btn.clicked.connect(self._open_import)
        local_row.addWidget(import_btn)
        form.addRow(tr("set_local_row", ul), local_row)

        layout.addLayout(form)
        layout.addStretch(1)
        return w

    def _on_detail_preset_changed(self) -> None:
        key = self.detail_preset_combo.currentData()
        preset = DETAIL_PRESETS.get(key)
        if not preset:
            return
        self.chk_show_phonetics.setChecked(bool(preset["phonetics"]))
        self.chk_show_lemma.setChecked(bool(preset["lemma"]))
        self.chk_show_academic.setChecked(bool(preset["academic"]))
        self.chk_show_examples.setChecked(bool(preset["examples"]))
        self.chk_show_source.setChecked(bool(preset["source"]))
        self.max_defs_spin.blockSignals(True)
        self.max_defs_spin.setValue(int(preset["max_defs"]))
        self.max_defs_spin.blockSignals(False)

    def _mark_detail_custom(self) -> None:
        idx = self.detail_preset_combo.findData("custom")
        if idx >= 0 and self.detail_preset_combo.currentData() != "custom":
            self.detail_preset_combo.blockSignals(True)
            self.detail_preset_combo.setCurrentIndex(idx)
            self.detail_preset_combo.blockSignals(False)

    def _open_import(self) -> None:
        self.open_import_requested.emit()

    def _build_llm_tab(self) -> QWidget:
        ul = self.config.ui_lang
        p = get_palette(self.config.theme)
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(11)

        hint = QLabel(tr("set_llm_hint", ul))
        hint.setWordWrap(True)
        hint.setObjectName("MutedLabel")
        layout.addWidget(hint)

        form = QFormLayout()
        form.setSpacing(10)

        self.use_llm_chk = QCheckBox(tr("set_llm_chk", ul))
        form.addRow(tr("set_llm_switch", ul), self.use_llm_chk)

        self.auto_enrich_chk = QCheckBox(tr("set_llm_auto_chk", ul))
        form.addRow(tr("set_llm_auto_row", ul), self.auto_enrich_chk)

        self.provider_combo = QComboBox()
        for key, meta in LLM_PRESETS.items():
            self.provider_combo.addItem(meta["label"], key)
        self.provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        form.addRow(tr("set_llm_preset", ul), self.provider_combo)

        self.base_url_edit = QLineEdit()
        self.base_url_edit.setPlaceholderText("https://api.deepseek.com/v1")
        form.addRow("Base URL", self.base_url_edit)

        key_row = QHBoxLayout()
        key_row.setSpacing(6)
        self.api_key_edit = QLineEdit()
        self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_edit.setPlaceholderText("sk-...")
        key_row.addWidget(self.api_key_edit, 1)

        self.show_key_btn = QPushButton(tr("show", ul))
        self.show_key_btn.setCheckable(True)
        self.show_key_btn.setFixedWidth(54)
        self.show_key_btn.toggled.connect(
            lambda checked: self.api_key_edit.setEchoMode(
                QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
            )
        )
        key_row.addWidget(self.show_key_btn)

        self.fetch_models_btn = QPushButton(tr("set_llm_fetch", ul))
        self.fetch_models_btn.setObjectName("PrimaryButton")
        self.fetch_models_btn.setIcon(draw_icon("link", p["cta_fg"], 13))
        self.fetch_models_btn.setIconSize(QSize(13, 13))
        self.fetch_models_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.fetch_models_btn.clicked.connect(self._fetch_models)
        key_row.addWidget(self.fetch_models_btn)
        form.addRow("API Key", key_row)

        model_row = QHBoxLayout()
        model_row.setSpacing(7)
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.model_combo.lineEdit().setPlaceholderText("Model ID…")
        self.model_combo.setMaxVisibleItems(14)
        model_row.addWidget(self.model_combo, 1)

        self.model_count_badge = QLabel("—")
        self.model_count_badge.setObjectName("ModelBadge")
        model_row.addWidget(self.model_count_badge)
        form.addRow(tr("set_llm_model", ul), model_row)

        self.domain_edit = QLineEdit()
        self.domain_edit.setPlaceholderText("e.g. Biomedical / Machine Learning")
        form.addRow(tr("set_llm_domain", ul), self.domain_edit)

        # Custom AI Prompt Preset & Instructions
        preset_row = QHBoxLayout()
        preset_row.setSpacing(6)
        self.prompt_preset_combo = QComboBox()
        for pkey, pmeta in PROMPT_PRESETS.items():
            plbl = pmeta["label_en"] if ul == "en" else pmeta["label_zh"]
            self.prompt_preset_combo.addItem(plbl, pkey)
        self.prompt_preset_combo.currentIndexChanged.connect(self._on_prompt_preset_changed)
        preset_row.addWidget(self.prompt_preset_combo, 1)

        reset_prompt_btn = QPushButton(tr("set_prompt_reset", ul))
        reset_prompt_btn.setObjectName("SmallChip")
        reset_prompt_btn.clicked.connect(self._reset_custom_prompts)
        preset_row.addWidget(reset_prompt_btn)
        form.addRow(tr("set_prompt_preset", ul), preset_row)

        self.word_prompt_edit = QPlainTextEdit()
        self.word_prompt_edit.setFixedHeight(44)
        self.word_prompt_edit.setPlaceholderText(
            "Optional extra guidance for word lookup & context meaning…"
            if ul == "en"
            else "可选：自定义查词与句中释义补充要求（留空则使用上方模板）"
        )
        form.addRow(tr("set_prompt_word", ul), self.word_prompt_edit)

        self.polish_prompt_edit = QPlainTextEdit()
        self.polish_prompt_edit.setFixedHeight(44)
        self.polish_prompt_edit.setPlaceholderText(
            "Optional style guidance for Grammar Breakdown & Academic Polish…"
            if ul == "en"
            else "可选：自定义长难句拆解与学术润色风格要求"
        )
        form.addRow(tr("set_prompt_polish", ul), self.polish_prompt_edit)

        layout.addLayout(form)

        status_card = QWidget()
        status_card.setObjectName("SubtleBox")
        sc = QHBoxLayout(status_card)
        sc.setContentsMargins(11, 8, 11, 8)
        sc.setSpacing(10)

        self.test_btn = QPushButton(tr("set_llm_test", ul))
        self.test_btn.setIcon(draw_icon("play", p["icon"], 12))
        self.test_btn.setIconSize(QSize(12, 12))
        self.test_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.test_btn.clicked.connect(self._test_llm)
        sc.addWidget(self.test_btn)

        self.test_status_lbl = QLabel(tr("set_llm_hint", ul))
        self.test_status_lbl.setObjectName("MutedLabel")
        self.test_status_lbl.setWordWrap(True)
        sc.addWidget(self.test_status_lbl, 1)
        layout.addWidget(status_card)

        layout.addStretch(1)
        return w

    def _build_blacklist_tab(self) -> QWidget:
        ul = self.config.ui_lang
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        tip = QLabel(tr("set_bl_tip", ul))
        tip.setWordWrap(True)
        tip.setObjectName("MutedLabel")
        layout.addWidget(tip)

        self.bl_list = QListWidget()
        layout.addWidget(self.bl_list, 1)

        pick_row = QHBoxLayout()
        self.running_combo = QComboBox()
        self._refresh_running_apps()
        pick_row.addWidget(self.running_combo, 1)

        add_running_btn = QPushButton(tr("set_bl_add_running", ul))
        add_running_btn.clicked.connect(self._add_running_to_blacklist)
        pick_row.addWidget(add_running_btn)

        refresh_btn = QPushButton(tr("refresh", ul))
        refresh_btn.clicked.connect(self._refresh_running_apps)
        pick_row.addWidget(refresh_btn)
        layout.addLayout(pick_row)

        manual_row = QHBoxLayout()
        self.bl_input = QLineEdit()
        self.bl_input.setPlaceholderText(tr("set_bl_manual_ph", ul))
        manual_row.addWidget(self.bl_input, 1)

        add_manual_btn = QPushButton(tr("add", ul))
        add_manual_btn.clicked.connect(self._add_manual_blacklist)
        manual_row.addWidget(add_manual_btn)

        remove_btn = QPushButton(tr("remove", ul))
        remove_btn.setObjectName("DangerButton")
        remove_btn.clicked.connect(self._remove_blacklist_item)
        manual_row.addWidget(remove_btn)
        layout.addLayout(manual_row)

        return w

    def _populate_model_combo(self, models: list[str], preferred: str = "") -> None:
        current = preferred or self.model_combo.currentText().strip() or self.config.llm_model
        items = list(dict.fromkeys([m for m in models if m.strip()]))
        if current and current not in items:
            items.insert(0, current)

        self.model_combo.blockSignals(True)
        self.model_combo.clear()
        self.model_combo.addItems(items)
        if current:
            self.model_combo.setCurrentText(current)
        self.model_combo.blockSignals(False)

        completer = QCompleter(items, self.model_combo)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.model_combo.setCompleter(completer)

        if self._fetched_models:
            self.model_count_badge.setText(f"共 {len(self._fetched_models)} 个模型")
        else:
            self.model_count_badge.setText("预设/手动")

    def _load_values(self) -> None:
        ul_idx = self.ui_lang_combo.findData(self.config.ui_lang)
        self.ui_lang_combo.setCurrentIndex(ul_idx if ul_idx >= 0 else 0)
        self.enabled_chk.setChecked(self.config.enabled)
        t_idx = self.trigger_combo.findData(self.config.trigger_mode)
        if t_idx >= 0:
            self.trigger_combo.setCurrentIndex(t_idx)
        self.hover_chk.setChecked(self.config.hover_to_expand)
        self.hotkey_edit.setText(self.config.hotkey)
        self.ocr_hotkey_edit.setText(self.config.ocr_hotkey)
        self.github_repo_edit.setText(self.config.github_repo)
        th_idx = self.theme_combo.findData(self.config.theme)
        if th_idx >= 0:
            self.theme_combo.setCurrentIndex(th_idx)
        self.glass_chk.setChecked(self.config.enable_glass)
        sl_idx = self.source_lang_combo.findData(self.config.source_lang)
        self.source_lang_combo.setCurrentIndex(sl_idx if sl_idx >= 0 else 0)
        tl_idx = self.target_lang_combo.findData(self.config.target_lang)
        self.target_lang_combo.setCurrentIndex(tl_idx if tl_idx >= 0 else 0)
        self.ignore_non_en_chk.setChecked(self.config.ignore_non_english)
        self.auto_source_chk.setChecked(self.config.auto_record_source)

        # Popup detail customization
        self.detail_preset_combo.blockSignals(True)
        d_idx = self.detail_preset_combo.findData(self.config.popup_detail_level)
        if d_idx >= 0:
            self.detail_preset_combo.setCurrentIndex(d_idx)
        self.detail_preset_combo.blockSignals(False)

        f_idx = self.font_scale_combo.findData(self.config.popup_font_scale)
        if f_idx >= 0:
            self.font_scale_combo.setCurrentIndex(f_idx)
        self.max_defs_spin.blockSignals(True)
        self.max_defs_spin.setValue(max(1, min(8, int(self.config.popup_max_definitions))))
        self.max_defs_spin.blockSignals(False)

        self.chk_show_phonetics.setChecked(self.config.popup_show_phonetics)
        self.chk_show_lemma.setChecked(self.config.popup_show_lemma)
        self.chk_show_academic.setChecked(self.config.popup_show_academic)
        self.chk_show_examples.setChecked(self.config.popup_show_examples)
        self.chk_show_source.setChecked(self.config.popup_show_source)
        self.chk_prefer_local.setChecked(self.config.prefer_local_dict)

        # LLM
        self.use_llm_chk.setChecked(self.config.use_llm)
        self.auto_enrich_chk.setChecked(self.config.llm_auto_enrich)
        self.provider_combo.blockSignals(True)
        p_idx = self.provider_combo.findData(self.config.llm_provider)
        if p_idx >= 0:
            self.provider_combo.setCurrentIndex(p_idx)
        self.provider_combo.blockSignals(False)
        self.base_url_edit.setText(self.config.llm_base_url)
        self.api_key_edit.setText(self.config.llm_api_key)
        self.domain_edit.setText(self.config.llm_domain_hint)

        self.prompt_preset_combo.blockSignals(True)
        pr_idx = self.prompt_preset_combo.findData(self.config.llm_prompt_preset)
        self.prompt_preset_combo.setCurrentIndex(pr_idx if pr_idx >= 0 else 0)
        self.prompt_preset_combo.blockSignals(False)
        self.word_prompt_edit.setPlainText(self.config.llm_custom_word_prompt)
        self.polish_prompt_edit.setPlainText(self.config.llm_custom_polish_prompt)

        initial_models = list(self._fetched_models)
        preset = LLM_PRESETS.get(self.config.llm_provider)
        if not initial_models and preset and preset.get("model"):
            initial_models = [preset["model"]]
        self._populate_model_combo(initial_models, preferred=self.config.llm_model)

        self.bl_list.clear()
        for proc in sorted(set(p.lower() for p in self.config.blacklist if p.strip())):
            self.bl_list.addItem(proc)

    def _on_provider_changed(self) -> None:
        key = self.provider_combo.currentData()
        preset = LLM_PRESETS.get(key)
        if preset and key != "custom":
            self.base_url_edit.setText(preset["base_url"])
            self._fetched_models = []
            self._populate_model_combo([preset["model"]], preferred=preset["model"])
            self.test_status_lbl.setText(f"已切换至 {preset['label']}，填写 API Key 后点击「连接并获取模型」")

    def _fetch_models(self) -> None:
        base_url = self.base_url_edit.text().strip()
        api_key = self.api_key_edit.text().strip()
        if not base_url or not api_key:
            self.test_status_lbl.setText("请先填写 Base URL 和 API Key")
            return

        self.fetch_models_btn.setEnabled(False)
        self.fetch_models_btn.setText("正在连接…")
        self.test_status_lbl.setText("正在连接接口并拉取可用模型列表…")

        temp_cfg = AppConfig(llm_base_url=base_url, llm_api_key=api_key)
        svc = TranslationService(temp_cfg)

        def _worker() -> None:
            ok, models, msg = svc.fetch_available_models()
            self._models_fetched.emit(ok, models, msg)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_models_fetched(self, ok: bool, models: list[str], msg: str) -> None:
        self.fetch_models_btn.setEnabled(True)
        self.fetch_models_btn.setText("连接并获取模型")
        self.test_status_lbl.setText(("✓ " if ok else "✕ ") + msg)

        if ok and models:
            self._fetched_models = list(models)
            cur = self.model_combo.currentText().strip()
            preferred = cur if cur in models else models[0]
            self._populate_model_combo(models, preferred=preferred)
            self.use_llm_chk.setChecked(True)
            self.model_combo.showPopup()

    def _test_llm(self) -> None:
        self.test_btn.setEnabled(False)
        self.test_status_lbl.setText("正在发送测试请求…")

        temp_cfg = AppConfig(
            llm_base_url=self.base_url_edit.text().strip(),
            llm_api_key=self.api_key_edit.text().strip(),
            llm_model=self.model_combo.currentText().strip(),
        )
        svc = TranslationService(temp_cfg)

        def _worker() -> None:
            ok, msg = svc.test_llm_connection()
            self._test_result.emit(ok, msg)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_test_result(self, ok: bool, msg: str) -> None:
        self.test_btn.setEnabled(True)
        self.test_status_lbl.setText(("✓ " if ok else "✕ ") + msg)

    def _on_prompt_preset_changed(self) -> None:
        key = self.prompt_preset_combo.currentData() or "general"
        meta = PROMPT_PRESETS.get(key)
        if meta and key != "custom":
            if not self.word_prompt_edit.toPlainText().strip():
                self.word_prompt_edit.setPlaceholderText(meta.get("word_hint") or "")
            if not self.polish_prompt_edit.toPlainText().strip():
                self.polish_prompt_edit.setPlaceholderText(meta.get("polish_hint") or "")

    def _reset_custom_prompts(self) -> None:
        idx = self.prompt_preset_combo.findData("general")
        if idx >= 0:
            self.prompt_preset_combo.setCurrentIndex(idx)
        self.word_prompt_edit.clear()
        self.polish_prompt_edit.clear()

    def _check_updates(self) -> None:
        repo = self.github_repo_edit.text().strip()
        ul = self.config.ui_lang
        self.check_upd_btn.setEnabled(False)
        self.check_upd_btn.setText(tr("set_checking", ul))
        self.open_rel_btn.hide()
        self.update_status_lbl.setText(tr("set_checking", ul))
        self.update_status_lbl.show()

        def _worker() -> None:
            status, tag, url, msg = check_github_release(repo, APP_VERSION, ui_lang=ul)
            self._update_checked.emit(status, tag, url, msg)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_update_checked(self, status: str, _tag: str, url: str, msg: str) -> None:
        ul = self.config.ui_lang
        self.check_upd_btn.setEnabled(True)
        self.check_upd_btn.setText(tr("set_check_update", ul))
        self.update_status_lbl.setText(msg)
        self.update_status_lbl.show()
        self._release_url = url
        self.open_rel_btn.setVisible(status == "update_available" and bool(url))

    def _open_release_url(self) -> None:
        if self._release_url:
            QDesktopServices.openUrl(QUrl(self._release_url))

    def _refresh_running_apps(self) -> None:
        self.running_combo.clear()
        procs = list_visible_app_processes()
        if not procs:
            self.running_combo.addItem("（未检测到其他可见窗口）", "")
        else:
            for p in procs:
                self.running_combo.addItem(p, p)

    def _add_running_to_blacklist(self) -> None:
        proc = (self.running_combo.currentData() or "").strip().lower()
        if proc:
            self._add_bl_unique(proc)

    def _add_manual_blacklist(self) -> None:
        proc = self.bl_input.text().strip().lower()
        if proc:
            if sys.platform == "win32" and not proc.endswith(".exe"):
                proc += ".exe"
            self._add_bl_unique(proc)
            self.bl_input.clear()

    def _add_bl_unique(self, proc: str) -> None:
        existing = {self.bl_list.item(i).text().lower() for i in range(self.bl_list.count())}
        if proc not in existing:
            self.bl_list.addItem(proc)

    def _remove_blacklist_item(self) -> None:
        row = self.bl_list.currentRow()
        if row >= 0:
            self.bl_list.takeItem(row)

    def _save_and_close(self) -> None:
        self.config.ui_lang = self.ui_lang_combo.currentData() or "zh"
        self.config.enabled = self.enabled_chk.isChecked()
        self.config.trigger_mode = self.trigger_combo.currentData() or "icon"
        self.config.hover_to_expand = self.hover_chk.isChecked()
        self.config.hotkey = self.hotkey_edit.text().strip() or "<alt>+q"
        self.config.ocr_hotkey = self.ocr_hotkey_edit.text().strip() or "<alt>+s"
        self.config.github_repo = self.github_repo_edit.text().strip()
        self.config.theme = self.theme_combo.currentData() or "light"
        self.config.enable_glass = self.glass_chk.isChecked()
        self.config.source_lang = self.source_lang_combo.currentData() or "auto"
        self.config.target_lang = self.target_lang_combo.currentData() or "zh-CN"
        self.config.ignore_non_english = self.ignore_non_en_chk.isChecked()
        self.config.auto_record_source = self.auto_source_chk.isChecked()

        self.config.popup_detail_level = self.detail_preset_combo.currentData() or "standard"
        self.config.popup_font_scale = self.font_scale_combo.currentData() or "normal"
        self.config.popup_max_definitions = int(self.max_defs_spin.value())
        self.config.popup_show_phonetics = self.chk_show_phonetics.isChecked()
        self.config.popup_show_lemma = self.chk_show_lemma.isChecked()
        self.config.popup_show_academic = self.chk_show_academic.isChecked()
        self.config.popup_show_examples = self.chk_show_examples.isChecked()
        self.config.popup_show_source = self.chk_show_source.isChecked()
        self.config.prefer_local_dict = self.chk_prefer_local.isChecked()

        self.config.use_llm = self.use_llm_chk.isChecked()
        self.config.llm_auto_enrich = self.auto_enrich_chk.isChecked()
        self.config.llm_provider = self.provider_combo.currentData() or "deepseek"
        self.config.llm_base_url = self.base_url_edit.text().strip()
        self.config.llm_api_key = self.api_key_edit.text().strip()
        self.config.llm_model = self.model_combo.currentText().strip()
        self.config.llm_cached_models = list(self._fetched_models)
        self.config.llm_domain_hint = self.domain_edit.text().strip()
        self.config.llm_prompt_preset = self.prompt_preset_combo.currentData() or "general"
        self.config.llm_custom_word_prompt = self.word_prompt_edit.toPlainText().strip()
        self.config.llm_custom_polish_prompt = self.polish_prompt_edit.toPlainText().strip()

        self.config.blacklist = [
            self.bl_list.item(i).text().strip().lower()
            for i in range(self.bl_list.count())
            if self.bl_list.item(i).text().strip()
        ]
        self.config.save()
        self.settings_saved.emit()
        self.accept()
