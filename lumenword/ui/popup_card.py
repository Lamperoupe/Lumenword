"""Instant, scroll-friendly Apple-style floating translation card with streamlined controls."""

from __future__ import annotations

import threading
import time

from PySide6.QtCore import QPoint, QPropertyAnimation, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from lumenword.audio import AudioPlayer
from lumenword.config import AppConfig
from lumenword.storage import VocabStorage, WordEntry
from lumenword.styles import get_palette
from lumenword.translator import LookupResult, TranslationService
from lumenword.ui.glass import apply_acrylic_glass, update_rounded_region
from lumenword.ui.icons import draw_icon
from lumenword.ui.motion import ease_out_curve
from lumenword.win_hooks import get_clipboard_text_safe


class TranslationPopup(QWidget):
    """Frameless, always-on-top frosted translation card with instant local lookup and smooth scrolling."""

    vocab_changed = Signal()
    open_vocab_requested = Signal()
    pinned_paper_changed = Signal(str)

    _lookup_finished = Signal(int, object, object)
    _llm_enriched = Signal(int, object)
    _sentence_analyzed = Signal(int, str, str, str)

    def __init__(
        self,
        config: AppConfig,
        storage: VocabStorage,
        translator: TranslationService,
        audio: AudioPlayer,
    ) -> None:
        super().__init__(None)
        self.config = config
        self.storage = storage
        self.translator = translator
        self.audio = audio

        self._pinned = False
        self._drag_offset: QPoint | None = None
        self._req_id = 0
        self._sent_req_id = 0
        self._current_query: str = ""
        self._current_result: LookupResult | None = None
        self._current_existing: WordEntry | None = None
        self._current_source: str = ""
        self._has_auto_sentence: bool = False
        self._drawer_expanded: bool = bool(config.popup_show_examples)
        self._example_index: int = 0
        self._recent_encounters: dict[int, float] = {}

        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedWidth(444)

        self._opacity_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._opacity_anim.setDuration(145)
        self._opacity_anim.setEasingCurve(ease_out_curve())

        self._pos_anim = QPropertyAnimation(self, b"pos", self)
        self._pos_anim.setDuration(145)
        self._pos_anim.setEasingCurve(ease_out_curve())

        self._build_ui()
        self._lookup_finished.connect(self._on_lookup_finished)
        self._llm_enriched.connect(self._on_llm_enriched)
        self._sentence_analyzed.connect(self._on_sentence_analyzed)

        QShortcut(QKeySequence("Escape"), self, activated=self.hide_popup)
        self.apply_theme(self.config.theme, self.config.enable_glass)

    def _build_ui(self) -> None:
        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(0, 0, 0, 0)

        self.surface = QWidget(self)
        self.surface.setObjectName("PopupSurface")
        self._outer.addWidget(self.surface)

        root = QVBoxLayout(self.surface)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # --- Clean Header: Word + inline quiet badge + ONLY 3 clear icons ---
        header = QHBoxLayout()
        header.setSpacing(6)

        self.word_label = QLabel("")
        self.word_label.setObjectName("PopupWordTitle")
        self.word_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.word_label.setWordWrap(True)
        header.addWidget(self.word_label)

        self.speed_badge = QLabel("")
        self.speed_badge.setObjectName("SpeedBadge")
        self.speed_badge.hide()
        header.addWidget(self.speed_badge, 0, Qt.AlignmentFlag.AlignVCenter)

        header.addStretch(1)

        self.pin_btn = QPushButton("")
        self.pin_btn.setObjectName("IconButton")
        self.pin_btn.setIconSize(QSize(15, 15))
        self.pin_btn.setFixedSize(28, 28)
        self.pin_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.pin_btn.setToolTip("钉住卡片（点击外部不自动关闭）")
        self.pin_btn.clicked.connect(self._toggle_pin)
        header.addWidget(self.pin_btn)

        self.vocab_btn = QPushButton("")
        self.vocab_btn.setObjectName("IconButton")
        self.vocab_btn.setIconSize(QSize(15, 15))
        self.vocab_btn.setFixedSize(28, 28)
        self.vocab_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.vocab_btn.setToolTip("打开单词本")
        self.vocab_btn.clicked.connect(self.open_vocab_requested.emit)
        header.addWidget(self.vocab_btn)

        self.close_btn = QPushButton("")
        self.close_btn.setObjectName("IconButton")
        self.close_btn.setIconSize(QSize(14, 14))
        self.close_btn.setFixedSize(28, 28)
        self.close_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.close_btn.setToolTip("关闭 (Esc)")
        self.close_btn.clicked.connect(self.hide_popup)
        header.addWidget(self.close_btn)
        root.addLayout(header)

        # --- Secondary Badges (only shown when lemma differs or word already saved) ---
        self.badges_widget = QWidget()
        badges_row = QHBoxLayout(self.badges_widget)
        badges_row.setContentsMargins(0, 0, 0, 0)
        badges_row.setSpacing(6)

        self.lemma_pill = QLabel("")
        self.lemma_pill.setObjectName("LemmaPill")
        self.lemma_pill.hide()
        badges_row.addWidget(self.lemma_pill)

        self.status_badge = QLabel("")
        self.status_badge.setObjectName("EncounterBadge")
        self.status_badge.hide()
        badges_row.addWidget(self.status_badge)

        badges_row.addStretch(1)
        self.badges_widget.hide()
        root.addWidget(self.badges_widget)

        # --- Phonetics & Audio pills ---
        self.phonetic_widget = QWidget()
        phonetic_row = QHBoxLayout(self.phonetic_widget)
        phonetic_row.setContentsMargins(0, 0, 0, 0)
        phonetic_row.setSpacing(7)

        self.us_btn = QPushButton("")
        self.us_btn.setObjectName("PhoneticPill")
        self.us_btn.setIconSize(QSize(13, 13))
        self.us_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.us_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.us_btn.clicked.connect(lambda: self._play_audio("us"))
        self.us_btn.hide()
        phonetic_row.addWidget(self.us_btn)

        self.uk_btn = QPushButton("")
        self.uk_btn.setObjectName("PhoneticPill")
        self.uk_btn.setIconSize(QSize(13, 13))
        self.uk_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.uk_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.uk_btn.clicked.connect(lambda: self._play_audio("uk"))
        self.uk_btn.hide()
        phonetic_row.addWidget(self.uk_btn)

        phonetic_row.addStretch(1)
        self.phonetic_widget.hide()
        root.addWidget(self.phonetic_widget)

        # --- Definitions container (smooth wheel scroll, never clips) ---
        self.defs_scroll = QScrollArea()
        self.defs_scroll.setWidgetResizable(True)
        self.defs_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.defs_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.defs_scroll.setFocusPolicy(Qt.FocusPolicy.WheelFocus)
        self.defs_scroll.setMaximumHeight(130)
        self.defs_container = QWidget()
        self.defs_layout = QVBoxLayout(self.defs_container)
        self.defs_layout.setContentsMargins(0, 0, 8, 0)
        self.defs_layout.setSpacing(5)
        self.defs_scroll.setWidget(self.defs_container)
        root.addWidget(self.defs_scroll)

        self.academic_label = QLabel("")
        self.academic_label.setObjectName("AcademicBox")
        self.academic_label.setWordWrap(True)
        self.academic_label.hide()
        root.addWidget(self.academic_label)

        # --- Example, Translation, AI Context Meaning & Source Panel ---
        self.ex_panel = QWidget()
        self.ex_panel.setObjectName("SubtleBox")
        ep = QVBoxLayout(self.ex_panel)
        ep.setContentsMargins(12, 10, 12, 10)
        ep.setSpacing(8)

        # Streamlined 2-button header — ZERO text truncation!
        ex_header = QHBoxLayout()
        ex_header.setSpacing(6)
        self.ex_title_lbl = QLabel("例句")
        self.ex_title_lbl.setObjectName("SectionLabel")
        ex_header.addWidget(self.ex_title_lbl)

        self.auto_sent_badge = QLabel("自动抓句")
        self.auto_sent_badge.setObjectName("SavedBadge")
        self.auto_sent_badge.hide()
        ex_header.addWidget(self.auto_sent_badge)

        ex_header.addStretch(1)

        self.cycle_ex_btn = QPushButton("换一句")
        self.cycle_ex_btn.setObjectName("SmallChip")
        self.cycle_ex_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cycle_ex_btn.clicked.connect(self._cycle_example)
        self.cycle_ex_btn.hide()
        ex_header.addWidget(self.cycle_ex_btn)

        self.paste_ex_btn = QPushButton("粘贴")
        self.paste_ex_btn.setObjectName("SmallChip")
        self.paste_ex_btn.setIconSize(QSize(12, 12))
        self.paste_ex_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.paste_ex_btn.setToolTip("从剪贴板粘贴文献原句并自动翻译")
        self.paste_ex_btn.clicked.connect(self._paste_clipboard_sentence)
        ex_header.addWidget(self.paste_ex_btn)

        self.analyze_ex_btn = QPushButton("AI 译句")
        self.analyze_ex_btn.setObjectName("SmallChip")
        self.analyze_ex_btn.setIconSize(QSize(12, 12))
        self.analyze_ex_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.analyze_ex_btn.setToolTip("翻译原句并生成该词在当前句子中的 AI 语境释义")
        self.analyze_ex_btn.clicked.connect(self._analyze_example_input)
        ex_header.addWidget(self.analyze_ex_btn)
        ep.addLayout(ex_header)

        # Spacious, smooth-scrolling multi-line text boxes (zero clipped descenders or scrollbar overlap!)
        self.example_edit = self._make_scroll_editor(
            "自动识别文献原句，或点击「粘贴」填入原句…", height=72
        )
        ep.addWidget(self.example_edit)

        self.example_trans_edit = self._make_scroll_editor(
            "例句中文翻译（可滚轮滑动查看完整译文）", height=64
        )
        ep.addWidget(self.example_trans_edit)

        ctx_hdr = QLabel("句中释义")
        ctx_hdr.setObjectName("SectionLabel")
        ep.addWidget(ctx_hdr)

        self.context_meaning_edit = self._make_scroll_editor(
            "AI 给出该词在当前句中的专属释义（可手动微调）", height=52
        )
        ep.addWidget(self.context_meaning_edit)

        self.src_row_widget = QWidget()
        src_row = QHBoxLayout(self.src_row_widget)
        src_row.setContentsMargins(0, 2, 0, 0)
        src_row.setSpacing(6)
        src_lbl = QLabel("文献")
        src_lbl.setObjectName("SectionLabel")
        src_row.addWidget(src_lbl)

        self.source_edit = QLineEdit()
        self.source_edit.setPlaceholderText("当前阅读文献名称")
        self.source_edit.setFixedHeight(28)
        src_row.addWidget(self.source_edit, 1)

        self.pin_source_btn = QPushButton("固定")
        self.pin_source_btn.setObjectName("SmallChip")
        self.pin_source_btn.setIconSize(QSize(12, 12))
        self.pin_source_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.pin_source_btn.setCheckable(True)
        self.pin_source_btn.setToolTip("固定当前文献名称，后续划词自动归属该文献")
        self.pin_source_btn.clicked.connect(self._toggle_pin_source)
        src_row.addWidget(self.pin_source_btn)
        ep.addWidget(self.src_row_widget)

        root.addWidget(self.ex_panel)

        # --- Clean Footer (concise status + zero dotted focus ring!) ---
        footer = QHBoxLayout()
        footer.setSpacing(8)

        self.toggle_drawer_btn = QPushButton("例句")
        self.toggle_drawer_btn.setObjectName("SmallChip")
        self.toggle_drawer_btn.setIconSize(QSize(12, 12))
        self.toggle_drawer_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.toggle_drawer_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_drawer_btn.setToolTip("展开或收起例句、句中释义与文献栏")
        self.toggle_drawer_btn.clicked.connect(self._toggle_drawer)
        footer.addWidget(self.toggle_drawer_btn)

        self.feedback_label = QLabel("")
        self.feedback_label.setObjectName("MutedLabel")
        self.feedback_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        footer.addWidget(self.feedback_label, 1)

        self.save_btn = QPushButton("加入单词本")
        self.save_btn.setObjectName("PrimaryButton")
        self.save_btn.setIconSize(QSize(14, 14))
        self.save_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.clicked.connect(self._on_save_clicked)
        footer.addWidget(self.save_btn)
        root.addLayout(footer)

    @staticmethod
    def _make_scroll_editor(placeholder: str, height: int) -> QPlainTextEdit:
        ed = QPlainTextEdit()
        ed.setPlaceholderText(placeholder)
        ed.setFixedHeight(height)
        ed.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        ed.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        ed.setFocusPolicy(Qt.FocusPolicy.WheelFocus)
        ed.document().setDocumentMargin(3)
        return ed

    def _set_feedback(self, text: str) -> None:
        fm = self.feedback_label.fontMetrics()
        avail = max(120, self.width() - 230)
        self.feedback_label.setText(fm.elidedText(text, Qt.TextElideMode.ElideRight, avail))
        self.feedback_label.setToolTip(text)

    def _refresh_icons(self, theme: str) -> None:
        p = get_palette(theme)
        ic = p["icon"]
        ac = p["accent"]
        cta_fg = p["cta_fg"]

        self.vocab_btn.setIcon(draw_icon("book", ic, 15))
        self.pin_btn.setIcon(draw_icon("pin", ac if self._pinned else ic, 15))
        self.close_btn.setIcon(draw_icon("close", ic, 14))
        self.us_btn.setIcon(draw_icon("volume", ic, 13))
        self.uk_btn.setIcon(draw_icon("volume", ic, 13))
        self.paste_ex_btn.setIcon(draw_icon("clipboard", ic, 12))
        self.analyze_ex_btn.setIcon(draw_icon("sparkles", ac, 12))
        self.pin_source_btn.setIcon(
            draw_icon("pin", ac if self.pin_source_btn.isChecked() else ic, 12)
        )
        self.toggle_drawer_btn.setIcon(
            draw_icon("chevron_up" if self._drawer_expanded else "chevron_down", ic, 12)
        )
        if self.save_btn.objectName() == "SuccessButton":
            self.save_btn.setIcon(draw_icon("plus", p["green_text"], 14))
        else:
            self.save_btn.setIcon(draw_icon("plus", cta_fg, 14))

    def _toggle_drawer(self) -> None:
        self._drawer_expanded = not self._drawer_expanded
        self._sync_drawer_visibility()
        self.adjustSize()
        self._clamp_to_screen()
        if self.config.enable_glass and self.isVisible():
            update_rounded_region(self, corner_radius=14)

    def _sync_drawer_visibility(self) -> None:
        self.ex_panel.setVisible(self._drawer_expanded)
        self.src_row_widget.setVisible(self.config.popup_show_source)
        self.toggle_drawer_btn.setText("收起" if self._drawer_expanded else "例句与文献")
        self._refresh_icons(self.config.theme)

    def _font_sizes(self) -> tuple[int, int]:
        scale = self.config.popup_font_scale
        if scale == "compact":
            return 18, 12
        if scale == "comfortable":
            return 22, 14
        return 20, 13

    def apply_theme(self, theme: str, enable_glass: bool | None = None) -> None:
        glass = self.config.enable_glass if enable_glass is None else enable_glass
        self._refresh_icons(theme)
        if glass:
            self._outer.setContentsMargins(0, 0, 0, 0)
            self.surface.setGraphicsEffect(None)
        else:
            self._outer.setContentsMargins(10, 10, 10, 12)
            shadow = QGraphicsDropShadowEffect(self.surface)
            shadow.setBlurRadius(24)
            shadow.setOffset(0, 8)
            shadow.setColor(QColor(0, 0, 0, 95) if theme == "dark" else QColor(9, 9, 11, 26))
            self.surface.setGraphicsEffect(shadow)

        if self.isVisible():
            apply_acrylic_glass(
                self,
                theme=theme,
                enabled=glass,
                frameless=True,
                corner_radius=14,
            )

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        apply_acrylic_glass(
            self,
            theme=self.config.theme,
            enabled=self.config.enable_glass,
            frameless=True,
            corner_radius=14,
        )

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        if self.config.enable_glass and self.isVisible():
            update_rounded_region(self, corner_radius=14)

    def is_pinned(self) -> bool:
        return self._pinned

    def contains_global_point(self, x: int, y: int) -> bool:
        return self.isVisible() and self.frameGeometry().contains(x, y)

    def hide_popup(self) -> None:
        self._opacity_anim.stop()
        self._pos_anim.stop()
        self._pinned = False
        self._update_pin_style()
        self.hide()

    def sync_pinned_paper_ui(self) -> None:
        pinned = (self.config.pinned_paper or "").strip()
        is_pinned = bool(pinned)
        self.pin_source_btn.blockSignals(True)
        self.pin_source_btn.setChecked(is_pinned)
        self.pin_source_btn.setText("已固定" if is_pinned else "固定")
        self.pin_source_btn.blockSignals(False)
        self._refresh_icons(self.config.theme)

    def _toggle_pin_source(self) -> None:
        if self.pin_source_btn.isChecked():
            paper = self.source_edit.text().strip()
            if not paper:
                self.pin_source_btn.setChecked(False)
                self._set_feedback("请先输入文献名称")
                return
            self.config.pinned_paper = paper
            self.config.save()
            self.sync_pinned_paper_ui()
            self.pinned_paper_changed.emit(paper)
            self._set_feedback("已固定当前文献")
        else:
            self.config.pinned_paper = ""
            self.config.save()
            self.sync_pinned_paper_ui()
            self.pinned_paper_changed.emit("")
            self._set_feedback("已取消固定")

    def attach_context_sentence(self, word: str, sentence: str) -> None:
        """Called asynchronously after UIA finishes extracting the surrounding sentence."""
        if not self.isVisible():
            return
        if word.strip().lower() != self._current_query.strip().lower():
            return
        sent = sentence.strip()
        if not sent:
            return
        # Don't overwrite if user already typed/pasted something manually
        if self._has_auto_sentence:
            return
        self._has_auto_sentence = True
        self.example_edit.setPlainText(sent)
        self.example_trans_edit.clear()
        self.context_meaning_edit.clear()
        self.auto_sent_badge.show()
        self._start_sentence_analysis(
            self._current_result.headword if self._current_result else word,
            sent,
        )

    def lookup_and_show(
        self,
        text: str,
        x: int,
        y: int,
        source: str = "",
        context_sentence: str = "",
        animate: bool = True,
    ) -> None:
        self._req_id += 1
        req_id = self._req_id
        self._current_query = text
        self._current_result = None
        self._current_existing = None

        pinned = (self.config.pinned_paper or "").strip()
        effective_source = pinned or source
        self._current_source = effective_source
        self._has_auto_sentence = bool(context_sentence.strip())
        self._example_index = 0

        self.word_label.setText(text)
        title_px, _ = self._font_sizes()
        self.word_label.setStyleSheet(
            f"font-size: {title_px}px; font-weight: 700; letter-spacing: -0.45px;"
        )
        self.lemma_pill.hide()
        self.status_badge.hide()
        self.badges_widget.hide()
        self.speed_badge.hide()
        self.us_btn.hide()
        self.uk_btn.hide()
        self.phonetic_widget.hide()
        self.academic_label.hide()
        self.cycle_ex_btn.hide()
        self.context_meaning_edit.clear()
        self.source_edit.setText(effective_source)
        self.sync_pinned_paper_ui()

        self._drawer_expanded = bool(self.config.popup_show_examples)
        self._sync_drawer_visibility()

        if self._has_auto_sentence:
            self.example_edit.setPlainText(context_sentence.strip())
            self.example_trans_edit.clear()
            self.auto_sent_badge.show()
            self._set_feedback("已抓取原句")
        else:
            self.example_edit.clear()
            self.example_trans_edit.clear()
            self.auto_sent_badge.hide()
            self._set_feedback("查询中…")

        self.save_btn.setEnabled(False)
        self.save_btn.setText("加入单词本")
        self.save_btn.setObjectName("PrimaryButton")
        self._repolish(self.save_btn)
        self._refresh_icons(self.config.theme)

        self._clear_defs()

        # --- STAGE 1: Instant Word Lookup (< 0.05ms RAM hit -> ZERO loading flash, NEVER waits on AI!) ---
        instant_local_hit: LookupResult | None = None
        if self.config.prefer_local_dict:
            local_raw = self.storage.lookup_local_fast(text)
            if local_raw is not None:
                instant_local_hit = self.translator.build_result_from_local(text, local_raw)

        if instant_local_hit is not None and instant_local_hit.has_content():
            # Pure-RAM reject if word is not in personal vocab book (0ms disk I/O!)
            existing = self.storage.find_existing(instant_local_hit.headword or text, instant_local_hit.lemma)
            self._on_lookup_finished(req_id, instant_local_hit, existing, defer_side_effects=True)
            target_pos, opened_below = self._compute_position_near(x, y)
            self._present_popup(target_pos, opened_below, animate=animate)

            # Defer encounter DB write & vocab window refresh so card appears with ZERO I/O latency
            if existing is not None:
                self._defer_record_encounter(req_id, existing.id, effective_source)

            # Stage 3a (async): Only enrich with LLM in background AFTER card is visible, and only if needed
            self._maybe_schedule_llm_enrichment(req_id, text, instant_local_hit)
        else:
            loading_lbl = QLabel("正在检索…")
            loading_lbl.setObjectName("MutedLabel")
            self.defs_layout.addWidget(loading_lbl)
            target_pos, opened_below = self._compute_position_near(x, y)
            self._present_popup(target_pos, opened_below, animate=animate)
            # Always run fast dictionary lookup FIRST (never block Stage 1 on slow LLM calls!)
            threading.Thread(
                target=self._lookup_worker,
                args=(req_id, text, effective_source, False),
                daemon=True,
            ).start()

        # --- STAGE 3b: Async Sentence Translation & AI Contextual Meaning (after card paints!) ---
        if self._has_auto_sentence:
            sent_copy = context_sentence.strip()
            QTimer.singleShot(
                80,
                lambda rid=req_id, w=text, s=sent_copy: (
                    self._start_sentence_analysis(
                        self._current_result.headword if self._current_result else w,
                        s,
                    )
                    if rid == self._req_id and self.isVisible()
                    else None
                ),
            )

    def _defer_record_encounter(self, req_id: int, word_id: int, source: str) -> None:
        now = time.monotonic()
        last_hit = self._recent_encounters.get(word_id, 0.0)
        if now - last_hit <= 15.0:
            return
        self._recent_encounters[word_id] = now

        def _do_write() -> None:
            updated = self.storage.record_encounter(word_id, source=source)
            if updated is not None and req_id == self._req_id:
                self._current_existing = updated
                src_cnt = len(updated.sources)
                extra_src = f" · {src_cnt} 篇" if src_cnt > 1 else ""
                self.status_badge.setText(f"已收藏 · 第 {updated.encounter_count} 次{extra_src}")
                self.vocab_changed.emit()

        QTimer.singleShot(50, _do_write)

    def _maybe_schedule_llm_enrichment(self, req_id: int, text: str, base_result: LookupResult) -> None:
        """Run optional LLM academic enrichment strictly in background AFTER Stage 1 is shown."""
        if not (self.config.use_llm and self.config.llm_auto_enrich and self.config.llm_api_key.strip()):
            return
        # Skip unnecessary LLM word call when user hides academic notes and local/free dict already gave defs
        needs_enrich = (not base_result.has_content()) or (
            self.config.popup_show_academic and not base_result.academic_note
        )
        if not needs_enrich:
            return

        def _enrich_worker() -> None:
            llm_res = self.translator.lookup_with_llm(text)
            if not llm_res.error:
                merged = self.translator._merge_llm(base_result, llm_res)
                self._llm_enriched.emit(req_id, merged)

        threading.Thread(target=_enrich_worker, daemon=True).start()

    def _on_llm_enriched(self, req_id: int, result: LookupResult) -> None:
        if req_id != self._req_id or not self.isVisible():
            return
        self._current_result = result
        if self.config.popup_show_academic and result.academic_note:
            self.academic_label.setText(f"学术语境：{result.academic_note}")
            self.academic_label.show()
            self.adjustSize()
            self._clamp_to_screen()
            if self.config.enable_glass:
                update_rounded_region(self, corner_radius=14)
        if not self._has_auto_sentence and not self.example_edit.toPlainText().strip() and result.example_sentence:
            self.example_edit.setPlainText(result.example_sentence)
            self.example_trans_edit.setPlainText(result.example_translation)
            self.cycle_ex_btn.setVisible(len(result.extra_examples) > 1)

    def _present_popup(self, target_pos: QPoint, opened_below: bool, animate: bool) -> None:
        self._opacity_anim.stop()
        self._pos_anim.stop()
        if animate:
            start_y = target_pos.y() - 6 if opened_below else target_pos.y() + 6
            self.move(target_pos.x(), start_y)
            self.setWindowOpacity(0.0)
            self.show()
            self.raise_()
            self._opacity_anim.setStartValue(0.0)
            self._opacity_anim.setEndValue(self.config.popup_opacity)
            self._pos_anim.setStartValue(QPoint(target_pos.x(), start_y))
            self._pos_anim.setEndValue(target_pos)
            self._opacity_anim.start()
            self._pos_anim.start()
        else:
            self.move(target_pos)
            self.setWindowOpacity(self.config.popup_opacity)
            self.show()
            self.raise_()

    def _lookup_worker(
        self,
        req_id: int,
        text: str,
        source: str,
        use_llm_override: bool | None,
    ) -> None:
        result = self.translator.lookup(text, use_llm_override=use_llm_override, storage=self.storage)
        existing = self.storage.find_existing(result.headword or text, result.lemma)
        if existing is not None:
            now = time.monotonic()
            last_hit = self._recent_encounters.get(existing.id, 0.0)
            if now - last_hit > 15.0:
                updated = self.storage.record_encounter(existing.id, source=source)
                if updated is not None:
                    existing = updated
                self._recent_encounters[existing.id] = now
        self._lookup_finished.emit(req_id, result, existing)

    def _on_lookup_finished(
        self,
        req_id: int,
        result: LookupResult,
        existing: WordEntry | None,
        defer_side_effects: bool = False,
    ) -> None:
        if req_id != self._req_id:
            return

        self._current_result = result
        self._current_existing = existing

        if existing is not None and not defer_side_effects:
            self.vocab_changed.emit()

        # After async free-dict Stage 1 finishes, schedule optional background LLM enrichment if needed
        if not defer_side_effects:
            self._maybe_schedule_llm_enrichment(req_id, result.query or self._current_query, result)

        self.word_label.setText(result.headword or result.query)

        show_lemma = bool(
            self.config.popup_show_lemma
            and result.lemma
            and result.lemma.lower() != (result.headword or result.query).lower()
        )
        if show_lemma:
            self.lemma_pill.setText(f"词根 → {result.lemma}")
            self.lemma_pill.show()
        else:
            self.lemma_pill.hide()

        if existing is not None:
            self.status_badge.setObjectName("EncounterBadge")
            src_cnt = len(existing.sources)
            extra_src = f" · {src_cnt} 篇" if src_cnt > 1 else ""
            self.status_badge.setText(f"已收藏 · 第 {existing.encounter_count} 次{extra_src}")
            self._repolish(self.status_badge)
            self.status_badge.show()
        else:
            self.status_badge.hide()

        self.badges_widget.setVisible(show_lemma or existing is not None)

        if result.engine.startswith("local_"):
            lbl = "本地" if "dict" in result.engine else ("词本" if "vocab" in result.engine else "缓存")
            self.speed_badge.setText(lbl)
            self.speed_badge.show()
        else:
            self.speed_badge.hide()

        show_us = self.config.popup_show_phonetics and bool(result.phonetic_us or result.audio_us_url)
        show_uk = self.config.popup_show_phonetics and bool(result.phonetic_uk)
        if show_us:
            p_us = f"/{result.phonetic_us}/" if result.phonetic_us else "发音"
            self.us_btn.setText(f"美 {p_us}")
            self.us_btn.show()
        else:
            self.us_btn.hide()

        if show_uk:
            self.uk_btn.setText(f"英 /{result.phonetic_uk}/")
            self.uk_btn.show()
        else:
            self.uk_btn.hide()
        self.phonetic_widget.setVisible(show_us or show_uk)

        self._clear_defs()
        p = get_palette(self.config.theme)
        _, body_px = self._font_sizes()
        max_defs = max(1, min(8, int(self.config.popup_max_definitions)))
        if result.definitions:
            for d in result.definitions[:max_defs]:
                row_w = QWidget()
                rl = QHBoxLayout(row_w)
                rl.setContentsMargins(0, 1, 0, 1)
                rl.setSpacing(7)
                pos = d.get("pos", "").strip()
                if pos:
                    pos_lbl = QLabel(pos)
                    pos_lbl.setStyleSheet(
                        f"background: {p['subtle']}; color: {p['text_secondary']}; "
                        f"border: 1px solid {p['border']}; border-radius: 5px; "
                        "padding: 1px 6px; font-size: 11px; font-weight: 600;"
                    )
                    pos_lbl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
                    rl.addWidget(pos_lbl, 0, Qt.AlignmentFlag.AlignTop)
                meaning_lbl = QLabel(d.get("meaning", ""))
                meaning_lbl.setWordWrap(True)
                meaning_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                meaning_lbl.setStyleSheet(f"font-size: {body_px}px; color: {p['text']}; line-height: 1.55;")
                rl.addWidget(meaning_lbl, 1)
                self.defs_layout.addWidget(row_w)
        elif result.error:
            err_lbl = QLabel(result.error)
            err_lbl.setWordWrap(True)
            err_lbl.setStyleSheet(f"color: {p['danger']}; font-size: 12.5px;")
            self.defs_layout.addWidget(err_lbl)
        self.defs_layout.addStretch(1)
        self.defs_container.adjustSize()
        natural_h = self.defs_container.sizeHint().height() + 4
        self.defs_scroll.setFixedHeight(max(28, min(132, natural_h)))

        if self.config.popup_show_academic and result.academic_note:
            self.academic_label.setText(f"学术语境：{result.academic_note}")
            self.academic_label.show()
        else:
            self.academic_label.hide()

        if not self._has_auto_sentence and not self.example_edit.toPlainText().strip():
            if result.example_sentence:
                self.example_edit.setPlainText(result.example_sentence)
                self.example_trans_edit.setPlainText(result.example_translation)
            elif existing and existing.examples:
                self.example_edit.setPlainText(existing.examples[0].sentence)
                self.example_trans_edit.setPlainText(existing.examples[0].translation)
                if existing.examples[0].context_meaning:
                    self.context_meaning_edit.setPlainText(existing.examples[0].context_meaning)

        self.cycle_ex_btn.setVisible(len(result.extra_examples) > 1 and not self._has_auto_sentence)

        self.save_btn.setEnabled(result.has_content())
        if existing is not None:
            self.save_btn.setText("补充例句")
            self.save_btn.setObjectName("SuccessButton")
            if not self._has_auto_sentence:
                self._set_feedback("已在词本（可补例句）")
        else:
            self.save_btn.setText("加入单词本")
            self.save_btn.setObjectName("PrimaryButton")
            if not self._has_auto_sentence:
                self._set_feedback("")
        self._repolish(self.save_btn)
        self._refresh_icons(self.config.theme)

        self.adjustSize()
        self._clamp_to_screen()
        if self.config.enable_glass:
            update_rounded_region(self, corner_radius=14)

    def _on_save_clicked(self) -> None:
        if not self._current_result:
            return
        res = self._current_result
        ex_sent = self.example_edit.toPlainText().strip()
        ex_tran = self.example_trans_edit.toPlainText().strip()
        ex_ctx = self.context_meaning_edit.toPlainText().strip()
        source = self.source_edit.text().strip()

        entry, is_new, added_example = self.storage.add_or_update_word(
            word=res.headword or res.query,
            lemma=res.lemma,
            phonetic_us=res.phonetic_us,
            phonetic_uk=res.phonetic_uk,
            definitions=res.definitions,
            summary=res.summary,
            academic_note=res.academic_note,
            example_sentence=ex_sent,
            example_translation=ex_tran,
            example_context_meaning=ex_ctx,
            source=source,
        )
        self._current_existing = entry
        self.vocab_changed.emit()

        self.status_badge.setObjectName("SavedBadge")
        if is_new:
            self.status_badge.setText("已加入单词本")
            self._set_feedback("已保存" + ("（含例句）" if added_example else ""))
        elif added_example:
            self.status_badge.setText(f"已收藏 · 第 {entry.encounter_count} 次")
            self._set_feedback("已补充新例句")
        else:
            self.status_badge.setText(f"已收藏 · 第 {entry.encounter_count} 次")
            self._set_feedback("已存在，无需重复添加")
        self._repolish(self.status_badge)
        self.status_badge.show()
        self.badges_widget.show()

        self.save_btn.setText("补充例句")
        self.save_btn.setObjectName("SuccessButton")
        self._repolish(self.save_btn)
        self._refresh_icons(self.config.theme)

    def _cycle_example(self) -> None:
        if not self._current_result or not self._current_result.extra_examples:
            return
        self._has_auto_sentence = False
        self.auto_sent_badge.hide()
        self._example_index = (self._example_index + 1) % len(self._current_result.extra_examples)
        sent, tran = self._current_result.extra_examples[self._example_index]
        self.example_edit.setPlainText(sent)
        self.example_trans_edit.setPlainText(tran)
        self.context_meaning_edit.clear()

    def _paste_clipboard_sentence(self) -> None:
        clip = get_clipboard_text_safe().strip()
        if not clip:
            self._set_feedback("剪贴板为空")
            return
        self.example_edit.setPlainText(clip)
        self.example_trans_edit.clear()
        self.context_meaning_edit.clear()
        self.auto_sent_badge.hide()
        self._analyze_example_input()

    def _analyze_example_input(self) -> None:
        sent = self.example_edit.toPlainText().strip()
        if not sent:
            self._set_feedback("请先填入英文原句")
            return
        word = (
            self._current_result.headword
            if self._current_result and self._current_result.headword
            else self.word_label.text().strip()
        )
        self._start_sentence_analysis(word, sent)

    def _start_sentence_analysis(self, word: str, sentence: str) -> None:
        self._sent_req_id += 1
        req_id = self._sent_req_id
        self.analyze_ex_btn.setEnabled(False)
        self._set_feedback("AI 解析例句中…")

        def _worker() -> None:
            tr, cm, notice = self.translator.analyze_word_in_sentence(word, sentence)
            self._sentence_analyzed.emit(req_id, tr, cm, notice)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_sentence_analyzed(self, req_id: int, translated: str, ctx_meaning: str, notice: str) -> None:
        self.analyze_ex_btn.setEnabled(True)
        if req_id != self._sent_req_id:
            return
        if translated:
            self.example_trans_edit.setPlainText(translated)
            self.example_trans_edit.verticalScrollBar().setValue(0)
        if ctx_meaning:
            self.context_meaning_edit.setPlainText(ctx_meaning)
            self.context_meaning_edit.verticalScrollBar().setValue(0)
        if ctx_meaning and translated:
            self._set_feedback("已生成译文与句中义")
        elif translated:
            self._set_feedback("例句已翻译")
        else:
            self._set_feedback(notice or "翻译失败")

    def _play_audio(self, accent: str) -> None:
        if not self._current_result:
            return
        url = self._current_result.audio_us_url if accent == "us" else self._current_result.audio_uk_url
        self.audio.play(self._current_result.headword or self._current_result.query, accent=accent, url=url)

    def _toggle_pin(self) -> None:
        self._pinned = not self._pinned
        self._update_pin_style()

    def _update_pin_style(self) -> None:
        self.pin_btn.setProperty("active", "true" if self._pinned else "false")
        self._repolish(self.pin_btn)
        self._refresh_icons(self.config.theme)

    def _clear_defs(self) -> None:
        while self.defs_layout.count():
            item = self.defs_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _compute_position_near(self, x: int, y: int) -> tuple[QPoint, bool]:
        self.adjustSize()
        screen = QApplication.screenAt(QPoint(x, y)) or QApplication.primaryScreen()
        geo = screen.availableGeometry()
        w = self.width()
        h = max(self.sizeHint().height(), 190)

        px = x + 14
        py = y + 18
        opened_below = True
        if px + w > geo.right() - 8:
            px = x - w - 14
        if py + h > geo.bottom() - 8:
            py = y - h - 14
            opened_below = False

        px = max(geo.left() + 8, min(px, geo.right() - w - 8))
        py = max(geo.top() + 8, min(py, geo.bottom() - h - 8))
        return QPoint(px, py), opened_below

    def _clamp_to_screen(self) -> None:
        pos = self.pos()
        screen = QApplication.screenAt(pos) or QApplication.primaryScreen()
        geo = screen.availableGeometry()
        px = max(geo.left() + 8, min(pos.x(), geo.right() - self.width() - 8))
        py = max(geo.top() + 8, min(pos.y(), geo.bottom() - self.height() - 8))
        self.move(px, py)

    @staticmethod
    def _repolish(widget: QWidget) -> None:
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        self._drag_offset = None
        super().mouseReleaseEvent(event)
