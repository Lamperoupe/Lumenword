"""Frameless macOS-style Settings dialog with Popup Detail Level customization,
local dictionary speed settings, live API model discovery, and process blacklist.
"""

from __future__ import annotations

import sys
import threading

from PySide6.QtCore import QSize, Qt, Signal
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
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from lumenword.config import AppConfig, LLM_PRESETS
from lumenword.styles import get_palette
from lumenword.translator import TranslationService
from lumenword.ui.glass import apply_acrylic_glass, update_rounded_region
from lumenword.ui.icons import draw_icon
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

        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.resize(630, 560)

        self._build_ui()
        self._load_values()
        self._models_fetched.connect(self._on_models_fetched)
        self._test_result.connect(self._on_test_result)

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

        # Frameless header
        hdr = QHBoxLayout()
        title = QLabel("偏好设置")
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
        tabs.addTab(self._build_general_tab(), "常规与外观")
        tabs.addTab(self._build_popup_detail_tab(), "划词卡片与词库")
        tabs.addTab(self._build_llm_tab(), "AI 模型与接口")
        tabs.addTab(self._build_blacklist_tab(), "防误触黑名单")
        root.addWidget(tabs, 1)

        footer = QHBoxLayout()
        footer.addStretch(1)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        footer.addWidget(cancel_btn)

        save_btn = QPushButton("保存并应用")
        save_btn.setObjectName("PrimaryButton")
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self._save_and_close)
        footer.addWidget(save_btn)
        root.addLayout(footer)

    def _build_general_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(13)
        form.setContentsMargins(8, 10, 8, 8)

        self.enabled_chk = QCheckBox("开启全局划词翻译监听")
        form.addRow("监听状态", self.enabled_chk)

        self.trigger_combo = QComboBox()
        self.trigger_combo.addItem("划词后浮现迷你图标（推荐，防误触）", "icon")
        self.trigger_combo.addItem("划词后直接弹出翻译卡片", "direct")
        self.trigger_combo.addItem("仅通过快捷键触发（零打扰）", "hotkey")
        form.addRow("触发方式", self.trigger_combo)

        self.hover_chk = QCheckBox("鼠标悬停在迷你图标上自动展开卡片")
        form.addRow("悬停展开", self.hover_chk)

        self.hotkey_edit = QLineEdit()
        self.hotkey_edit.setPlaceholderText("例如 <alt>+q 或 <ctrl>+<alt>+d")
        form.addRow("全局快捷键", self.hotkey_edit)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("静谧瓷白（浅色毛玻璃）", "light")
        self.theme_combo.addItem("深空石墨（暗色毛玻璃）", "dark")
        form.addRow("配色主题", self.theme_combo)

        self.glass_chk = QCheckBox("开启左侧边栏与悬浮卡片毛玻璃质感")
        form.addRow("毛玻璃效果", self.glass_chk)

        self.ignore_non_en_chk = QCheckBox("划词时自动忽略纯中文或纯数字内容（快捷键不受限制）")
        form.addRow("智能过滤", self.ignore_non_en_chk)

        self.auto_source_chk = QCheckBox("未固定文献时，自动记录当前阅读软件的窗口标题")
        form.addRow("文献来源", self.auto_source_chk)

        return w

    def _build_popup_detail_tab(self) -> QWidget:
        p = get_palette(self.config.theme)
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(11)

        self.detail_preset_combo = QComboBox()
        self.detail_preset_combo.addItem("极简模式 — 仅显示单词、音标与核心释义（不遮挡文献）", "minimal")
        self.detail_preset_combo.addItem("标准模式 — 释义与遇词提示，例句折叠一键展开（推荐）", "standard")
        self.detail_preset_combo.addItem("完整学术 — 默认展开自动抓句、AI 句中释义与文献栏", "detailed")
        self.detail_preset_combo.addItem("自定义 — 按下方勾选项自由组合", "custom")
        self.detail_preset_combo.currentIndexChanged.connect(self._on_detail_preset_changed)
        form.addRow("显示详细度", self.detail_preset_combo)

        self.font_scale_combo = QComboBox()
        self.font_scale_combo.addItem("紧凑（适合小屏/密集阅读）", "compact")
        self.font_scale_combo.addItem("标准（默认）", "normal")
        self.font_scale_combo.addItem("舒适（大字号更护眼）", "comfortable")
        form.addRow("卡片字号", self.font_scale_combo)

        self.max_defs_spin = QSpinBox()
        self.max_defs_spin.setRange(1, 8)
        self.max_defs_spin.valueChanged.connect(self._mark_detail_custom)
        form.addRow("最多释义条数", self.max_defs_spin)

        toggles_box = QWidget()
        toggles_box.setObjectName("SubtleBox")
        tl = QVBoxLayout(toggles_box)
        tl.setContentsMargins(12, 10, 12, 10)
        tl.setSpacing(7)

        self.chk_show_phonetics = QCheckBox("显示美/英音标与点击发音按钮")
        self.chk_show_lemma = QCheckBox("显示词形还原徽章（如 inhibited → inhibit）")
        self.chk_show_academic = QCheckBox("显示专业/学术语境释义条")
        self.chk_show_examples = QCheckBox("默认展开例句、译文与 AI 句中释义编辑区（关闭时卡片更精简，可随时点开）")
        self.chk_show_source = QCheckBox("展开例句区时显示来源文献与固定按钮")

        for chk in (
            self.chk_show_phonetics,
            self.chk_show_lemma,
            self.chk_show_academic,
            self.chk_show_examples,
            self.chk_show_source,
        ):
            chk.clicked.connect(self._mark_detail_custom)
            tl.addWidget(chk)

        form.addRow("自定义模块", toggles_box)

        # Local dictionary speed boost section
        local_row = QHBoxLayout()
        self.chk_prefer_local = QCheckBox("优先查询本地单词本与已导入词库（< 2ms 零网络延迟秒出）")
        local_row.addWidget(self.chk_prefer_local, 1)

        import_btn = QPushButton("管理 / 导入词库")
        import_btn.setObjectName("SmallChip")
        import_btn.setIcon(draw_icon("upload", p["icon"], 12))
        import_btn.setIconSize(QSize(12, 12))
        import_btn.clicked.connect(self._open_import)
        local_row.addWidget(import_btn)
        form.addRow("查词加速", local_row)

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
        p = get_palette(self.config.theme)
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(11)

        hint = QLabel(
            "填入 Base URL 与 API Key 后，点击「连接并获取模型」即可自动拉取该账号下全部可用模型并自由选择。"
        )
        hint.setWordWrap(True)
        hint.setObjectName("MutedLabel")
        layout.addWidget(hint)

        form = QFormLayout()
        form.setSpacing(10)

        self.use_llm_chk = QCheckBox("启用 AI 学术增强（在悬浮卡片显示 AI 按钮并用于句中释义）")
        form.addRow("功能开关", self.use_llm_chk)

        self.auto_enrich_chk = QCheckBox("每次划词自动并发请求 AI 学术语境解析")
        form.addRow("自动增强", self.auto_enrich_chk)

        self.provider_combo = QComboBox()
        for key, meta in LLM_PRESETS.items():
            self.provider_combo.addItem(meta["label"], key)
        self.provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        form.addRow("服务预设", self.provider_combo)

        self.base_url_edit = QLineEdit()
        self.base_url_edit.setPlaceholderText("https://api.deepseek.com/v1")
        form.addRow("Base URL", self.base_url_edit)

        key_row = QHBoxLayout()
        key_row.setSpacing(6)
        self.api_key_edit = QLineEdit()
        self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_edit.setPlaceholderText("输入 sk-... API Key")
        key_row.addWidget(self.api_key_edit, 1)

        self.show_key_btn = QPushButton("显示")
        self.show_key_btn.setCheckable(True)
        self.show_key_btn.setFixedWidth(54)
        self.show_key_btn.toggled.connect(
            lambda checked: self.api_key_edit.setEchoMode(
                QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
            )
        )
        key_row.addWidget(self.show_key_btn)

        self.fetch_models_btn = QPushButton("连接并获取模型")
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
        self.model_combo.lineEdit().setPlaceholderText("连接后从列表选择，或输入关键词过滤…")
        self.model_combo.setMaxVisibleItems(14)
        model_row.addWidget(self.model_combo, 1)

        self.model_count_badge = QLabel("待拉取")
        self.model_count_badge.setObjectName("ModelBadge")
        model_row.addWidget(self.model_count_badge)
        form.addRow("选择模型", model_row)

        self.domain_edit = QLineEdit()
        self.domain_edit.setPlaceholderText("例如：生物医学与单细胞测序 / 人工智能论文")
        form.addRow("学科偏好", self.domain_edit)

        layout.addLayout(form)

        status_card = QWidget()
        status_card.setObjectName("SubtleBox")
        sc = QHBoxLayout(status_card)
        sc.setContentsMargins(11, 8, 11, 8)
        sc.setSpacing(10)

        self.test_btn = QPushButton("测试所选模型对话")
        self.test_btn.setIcon(draw_icon("play", p["icon"], 12))
        self.test_btn.setIconSize(QSize(12, 12))
        self.test_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.test_btn.clicked.connect(self._test_llm)
        sc.addWidget(self.test_btn)

        self.test_status_lbl = QLabel("输入 API Key 后点击「连接并获取模型」即可浏览可用模型")
        self.test_status_lbl.setObjectName("MutedLabel")
        self.test_status_lbl.setWordWrap(True)
        sc.addWidget(self.test_status_lbl, 1)
        layout.addWidget(status_card)

        layout.addStretch(1)
        return w

    def _build_blacklist_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)

        tip = QLabel("在以下程序窗口内鼠标划词时将自动静默，避免写代码或聊天时误触（快捷键仍可手动查词）：")
        tip.setWordWrap(True)
        tip.setObjectName("MutedLabel")
        layout.addWidget(tip)

        self.bl_list = QListWidget()
        layout.addWidget(self.bl_list, 1)

        pick_row = QHBoxLayout()
        self.running_combo = QComboBox()
        self._refresh_running_apps()
        pick_row.addWidget(self.running_combo, 1)

        add_running_btn = QPushButton("添加选中程序")
        add_running_btn.clicked.connect(self._add_running_to_blacklist)
        pick_row.addWidget(add_running_btn)

        refresh_btn = QPushButton("刷新")
        refresh_btn.clicked.connect(self._refresh_running_apps)
        pick_row.addWidget(refresh_btn)
        layout.addLayout(pick_row)

        manual_row = QHBoxLayout()
        self.bl_input = QLineEdit()
        self.bl_input.setPlaceholderText("手动输入进程名，如 wechat.exe")
        manual_row.addWidget(self.bl_input, 1)

        add_manual_btn = QPushButton("添加")
        add_manual_btn.clicked.connect(self._add_manual_blacklist)
        manual_row.addWidget(add_manual_btn)

        remove_btn = QPushButton("移除选中")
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
        self.enabled_chk.setChecked(self.config.enabled)
        t_idx = self.trigger_combo.findData(self.config.trigger_mode)
        if t_idx >= 0:
            self.trigger_combo.setCurrentIndex(t_idx)
        self.hover_chk.setChecked(self.config.hover_to_expand)
        self.hotkey_edit.setText(self.config.hotkey)
        th_idx = self.theme_combo.findData(self.config.theme)
        if th_idx >= 0:
            self.theme_combo.setCurrentIndex(th_idx)
        self.glass_chk.setChecked(self.config.enable_glass)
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
        self.config.enabled = self.enabled_chk.isChecked()
        self.config.trigger_mode = self.trigger_combo.currentData() or "icon"
        self.config.hover_to_expand = self.hover_chk.isChecked()
        self.config.hotkey = self.hotkey_edit.text().strip() or "<alt>+q"
        self.config.theme = self.theme_combo.currentData() or "light"
        self.config.enable_glass = self.glass_chk.isChecked()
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

        self.config.blacklist = [
            self.bl_list.item(i).text().strip().lower()
            for i in range(self.bl_list.count())
            if self.bl_list.item(i).text().strip()
        ]
        self.config.save()
        self.settings_saved.emit()
        self.accept()
