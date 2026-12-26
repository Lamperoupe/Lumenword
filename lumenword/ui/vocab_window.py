"""Apple macOS-inspired frameless two-zone Vocabulary Book:
- Left: translucent frosted sidebar with unified search (filter + Enter to lookup) & sliding segmented control
- Right: serene centered 680px editorial reading pane with progressive-disclosure editors (zero form clutter)
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import sys
import threading
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from lumenword.audio import AudioPlayer
from lumenword.config import AppConfig
from lumenword.i18n import (
    get_lang_short_label,
    get_source_languages,
    get_target_languages,
    tr,
)
from lumenword.storage import VocabStorage, WordEntry, preview_sm2_intervals
from lumenword.styles import get_palette
from lumenword.translator import TranslationService
from lumenword.ui.glass import apply_acrylic_glass, update_rounded_region
from lumenword.ui.icons import draw_icon
from lumenword.ui.import_dialog import ImportWordbookDialog
from lumenword.ui.motion import SlidingSegmentedControl, SonnerToast, format_smart_time
from lumenword.ui.tray import create_app_icon

_RESIZE_MARGIN = 6


class PinPaperPopover(QDialog):
    """Lightweight Apple-style popover for pinning or switching the active reading paper."""

    paper_updated = Signal(str)

    def __init__(
        self,
        current_paper: str,
        recent_papers: list[str],
        config: AppConfig,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config = config
        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedWidth(360)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        surface = QWidget()
        surface.setObjectName("DialogSurface")
        outer.addWidget(surface)

        vl = QVBoxLayout(surface)
        vl.setContentsMargins(14, 12, 14, 12)
        vl.setSpacing(9)

        ul = config.ui_lang
        t = QLabel(tr("pop_pin_title", ul))
        t.setStyleSheet("font-size: 13.5px; font-weight: 700;")
        vl.addWidget(t)

        hint = QLabel(tr("pop_pin_hint", ul))
        hint.setWordWrap(True)
        hint.setObjectName("MutedLabel")
        vl.addWidget(hint)

        self.combo = QComboBox()
        self.combo.setEditable(True)
        self.combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.combo.lineEdit().setPlaceholderText(tr("pop_pin_ph", ul))
        items = list(dict.fromkeys(([current_paper] if current_paper else []) + recent_papers))
        self.combo.addItems(items)
        self.combo.setCurrentText(current_paper)
        vl.addWidget(self.combo)

        row = QHBoxLayout()
        row.setSpacing(6)
        clear_btn = QPushButton(tr("pop_pin_clear", ul))
        clear_btn.setObjectName("GhostButton")
        clear_btn.clicked.connect(self._clear)
        row.addWidget(clear_btn)
        row.addStretch(1)

        save_btn = QPushButton(tr("pop_pin_save", ul))
        save_btn.setObjectName("PrimaryButton")
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self._save)
        row.addWidget(save_btn)
        vl.addLayout(row)

    def _save(self) -> None:
        self.paper_updated.emit(self.combo.currentText().strip())
        self.accept()

    def _clear(self) -> None:
        self.paper_updated.emit("")
        self.accept()


class LanguagePopover(QDialog):
    """Lightweight Apple-style popover for switching source & target translation languages."""

    language_updated = Signal(str, str)

    def __init__(
        self,
        source_lang: str,
        target_lang: str,
        config: AppConfig,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config = config
        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedWidth(340)

        p = get_palette(config.theme)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        surface = QWidget()
        surface.setObjectName("DialogSurface")
        outer.addWidget(surface)

        vl = QVBoxLayout(surface)
        vl.setContentsMargins(14, 12, 14, 12)
        vl.setSpacing(10)

        ul = config.ui_lang
        t = QLabel(tr("pop_lang_title", ul))
        t.setStyleSheet("font-size: 13.5px; font-weight: 700;")
        vl.addWidget(t)

        hint = QLabel(tr("pop_lang_hint", ul))
        hint.setWordWrap(True)
        hint.setObjectName("MutedLabel")
        vl.addWidget(hint)

        pick = QHBoxLayout()
        pick.setSpacing(6)

        self.src_combo = QComboBox()
        for code, label in get_source_languages(ul):
            self.src_combo.addItem(label, code)
        si = self.src_combo.findData(source_lang)
        self.src_combo.setCurrentIndex(si if si >= 0 else 0)
        pick.addWidget(self.src_combo, 1)

        swap_btn = QPushButton("")
        swap_btn.setObjectName("IconButton")
        swap_btn.setIcon(draw_icon("swap", p["icon"], 14))
        swap_btn.setIconSize(QSize(14, 14))
        swap_btn.setFixedSize(28, 28)
        swap_btn.setToolTip(tr("swap_lang_tip", ul))
        swap_btn.clicked.connect(self._swap)
        pick.addWidget(swap_btn)

        self.tgt_combo = QComboBox()
        for code, label in get_target_languages(ul):
            self.tgt_combo.addItem(label, code)
        ti = self.tgt_combo.findData(target_lang)
        self.tgt_combo.setCurrentIndex(ti if ti >= 0 else 0)
        pick.addWidget(self.tgt_combo, 1)
        vl.addLayout(pick)

        row = QHBoxLayout()
        row.setSpacing(6)
        reset_btn = QPushButton(tr("reset_default", ul))
        reset_btn.setObjectName("GhostButton")
        reset_btn.clicked.connect(self._reset)
        row.addWidget(reset_btn)
        row.addStretch(1)

        apply_btn = QPushButton(tr("pop_lang_apply", ul))
        apply_btn.setObjectName("PrimaryButton")
        apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_btn.clicked.connect(self._apply)
        row.addWidget(apply_btn)
        vl.addLayout(row)

    def _swap(self) -> None:
        s = self.src_combo.currentData() or "auto"
        t = self.tgt_combo.currentData() or "zh-CN"
        if s == "auto":
            new_src = t
            new_tgt = "en" if t != "en" else "zh-CN"
        else:
            new_src, new_tgt = t, s
        si = self.src_combo.findData(new_src)
        ti = self.tgt_combo.findData(new_tgt)
        if si >= 0:
            self.src_combo.setCurrentIndex(si)
        if ti >= 0:
            self.tgt_combo.setCurrentIndex(ti)

    def _reset(self) -> None:
        self.language_updated.emit("auto", "zh-CN")
        self.accept()

    def _apply(self) -> None:
        self.language_updated.emit(
            self.src_combo.currentData() or "auto",
            self.tgt_combo.currentData() or "zh-CN",
        )
        self.accept()


class FlashcardReviewDialog(QDialog):
    """Frameless, scroll-safe macOS-style SM-2 spaced repetition flashcard review dialog."""

    vocab_changed = Signal()

    def __init__(
        self,
        words: list[WordEntry],
        config: AppConfig,
        storage: VocabStorage,
        audio: AudioPlayer,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.resize(650, 555)
        self.setMinimumSize(520, 440)
        self.config = config
        self.storage = storage
        self.audio = audio

        now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        due = [
            w for w in words
            if not w.mastered and (not w.next_review_at or w.next_review_at <= now_iso)
        ]
        unmastered = [w for w in words if not w.mastered]
        pool = due or unmastered or words
        self._deck = sorted(
            pool,
            key=lambda w: (w.next_review_at or "", -w.encounter_count, w.last_seen_at),
        )
        self._idx = 0
        self._revealed = False
        self._completed = False

        p = get_palette(self.config.theme)
        ic = p["icon"]
        ul = self.config.ui_lang

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        surface = QWidget()
        surface.setObjectName("DialogSurface")
        outer.addWidget(surface)

        layout = QVBoxLayout(surface)
        layout.setContentsMargins(22, 16, 22, 20)
        layout.setSpacing(12)

        top = QHBoxLayout()
        title_l = QLabel(tr("fc_title", ul))
        title_l.setStyleSheet("font-size: 15px; font-weight: 700; letter-spacing: -0.3px;")
        top.addWidget(title_l)

        self.progress_lbl = QLabel("")
        self.progress_lbl.setObjectName("MutedLabel")
        top.addWidget(self.progress_lbl)
        top.addStretch(1)

        self.sr_badge = QLabel("")
        self.sr_badge.setObjectName("SpeedBadge")
        top.addWidget(self.sr_badge)

        self.encounter_lbl = QLabel("")
        self.encounter_lbl.setObjectName("EncounterBadge")
        top.addWidget(self.encounter_lbl)

        close_btn = QPushButton("")
        close_btn.setObjectName("WinCloseBtn")
        close_btn.setIcon(draw_icon("close", p["icon_muted"], 14))
        close_btn.setFixedSize(28, 28)
        close_btn.clicked.connect(self.accept)
        top.addWidget(close_btn)
        layout.addLayout(top)

        card = QWidget()
        card.setObjectName("SubtleBox")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(24, 20, 24, 18)
        cl.setSpacing(10)

        self.word_lbl = QLabel("")
        self.word_lbl.setWordWrap(True)
        self.word_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.word_lbl.setMinimumHeight(44)
        self.word_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.word_lbl.setStyleSheet(
            "font-size: 28px; font-weight: 700; letter-spacing: -0.7px; padding: 4px;"
        )
        cl.addWidget(self.word_lbl)

        phon_row = QHBoxLayout()
        phon_row.addStretch(1)
        self.audio_btn = QPushButton(tr("fc_audio", ul))
        self.audio_btn.setObjectName("PhoneticPill")
        self.audio_btn.setIcon(draw_icon("volume", ic, 13))
        self.audio_btn.setIconSize(QSize(13, 13))
        self.audio_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.audio_btn.clicked.connect(self._play_current)
        phon_row.addWidget(self.audio_btn)
        phon_row.addStretch(1)
        cl.addLayout(phon_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(4, 10, 6, 8)
        bl.setSpacing(11)

        self.answer_lbl = QLabel("")
        self.answer_lbl.setWordWrap(True)
        self.answer_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.answer_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.answer_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.answer_lbl.setStyleSheet("font-size: 14px; line-height: 1.65; padding: 4px;")
        bl.addWidget(self.answer_lbl)

        self.example_box = QWidget()
        self.example_box.setObjectName("ExampleCard")
        ebl = QVBoxLayout(self.example_box)
        ebl.setContentsMargins(14, 11, 14, 11)
        ebl.setSpacing(6)

        self.example_lbl = QLabel("")
        self.example_lbl.setWordWrap(True)
        self.example_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.example_lbl.setStyleSheet("font-size: 13.5px; font-weight: 500; line-height: 1.55;")
        ebl.addWidget(self.example_lbl)

        self.example_tran_lbl = QLabel("")
        self.example_tran_lbl.setWordWrap(True)
        self.example_tran_lbl.setObjectName("SecondaryLabel")
        ebl.addWidget(self.example_tran_lbl)

        self.example_ctx_lbl = QLabel("")
        self.example_ctx_lbl.setWordWrap(True)
        self.example_ctx_lbl.setObjectName("AcademicBox")
        ebl.addWidget(self.example_ctx_lbl)

        bl.addWidget(self.example_box)

        self.sources_lbl = QLabel("")
        self.sources_lbl.setWordWrap(True)
        self.sources_lbl.setObjectName("MutedLabel")
        bl.addWidget(self.sources_lbl)

        bl.addStretch(1)
        scroll.setWidget(body)
        cl.addWidget(scroll, 1)

        layout.addWidget(card, 1)

        # Pre-reveal action bar
        self.pre_reveal_bar = QWidget()
        pre_l = QHBoxLayout(self.pre_reveal_bar)
        pre_l.setContentsMargins(0, 0, 0, 0)
        pre_l.setSpacing(8)

        self.prev_btn = QPushButton(tr("fc_prev", ul))
        self.prev_btn.setIcon(draw_icon("arrow_left", ic, 13))
        self.prev_btn.setIconSize(QSize(13, 13))
        self.prev_btn.clicked.connect(self._prev)
        pre_l.addWidget(self.prev_btn)

        self.reveal_btn = QPushButton(tr("fc_show_ans", ul))
        self.reveal_btn.setObjectName("PrimaryButton")
        self.reveal_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reveal_btn.clicked.connect(self._toggle_reveal)
        pre_l.addWidget(self.reveal_btn, 1)

        self.next_btn = QPushButton(tr("fc_next", ul))
        self.next_btn.setIcon(draw_icon("arrow_right", ic, 13))
        self.next_btn.setIconSize(QSize(13, 13))
        self.next_btn.clicked.connect(self._next)
        pre_l.addWidget(self.next_btn)
        layout.addWidget(self.pre_reveal_bar)

        # Post-reveal SM-2 3-tier Rating Bar (Again / Hard / Good with live interval previews)
        self.rating_bar = QWidget()
        rt_l = QHBoxLayout(self.rating_bar)
        rt_l.setContentsMargins(0, 0, 0, 0)
        rt_l.setSpacing(8)

        self.again_btn = QPushButton("")
        self.again_btn.setObjectName("DangerButton")
        self.again_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.again_btn.clicked.connect(lambda: self._rate_current("again"))
        rt_l.addWidget(self.again_btn, 1)

        self.hard_btn = QPushButton("")
        self.hard_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hard_btn.setStyleSheet(
            f"background: {p['amber_bg']}; color: {p['amber_text']}; "
            f"border: 1px solid {p['amber_border']}; border-radius: 8px; padding: 6px 12px; font-weight: 600;"
        )
        self.hard_btn.clicked.connect(lambda: self._rate_current("hard"))
        rt_l.addWidget(self.hard_btn, 1)

        self.good_btn = QPushButton("")
        self.good_btn.setObjectName("SuccessButton")
        self.good_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.good_btn.clicked.connect(lambda: self._rate_current("good"))
        rt_l.addWidget(self.good_btn, 1)

        self.rating_bar.hide()
        layout.addWidget(self.rating_bar)

        self._render()

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        if self._completed:
            super().keyPressEvent(event)
            return
        k = event.key()
        if k == Qt.Key.Key_Space:
            if not self._revealed:
                self._toggle_reveal()
                event.accept()
                return
        elif self._revealed:
            if k == Qt.Key.Key_1:
                self._rate_current("again")
                event.accept()
                return
            if k == Qt.Key.Key_2:
                self._rate_current("hard")
                event.accept()
                return
            if k == Qt.Key.Key_3:
                self._rate_current("good")
                event.accept()
                return
        super().keyPressEvent(event)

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

    def _current(self) -> WordEntry | None:
        return self._deck[self._idx] if (self._deck and 0 <= self._idx < len(self._deck)) else None

    def _render(self) -> None:
        ul = self.config.ui_lang
        if self._completed or not self._deck:
            self.word_lbl.setText(tr("fc_done_title", ul))
            self.audio_btn.hide()
            self.sr_badge.hide()
            self.encounter_lbl.hide()
            self.answer_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.answer_lbl.setText(tr("fc_done_sub", ul))
            self.example_box.hide()
            self.sources_lbl.hide()
            self.pre_reveal_bar.hide()
            self.rating_bar.hide()
            return

        w = self._current()
        if w is None:
            return

        p = get_palette(self.config.theme)
        self.progress_lbl.setText(f"{self._idx + 1} / {len(self._deck)}")
        self.encounter_lbl.setText(f"×{w.encounter_count}")
        self.encounter_lbl.show()
        self.sr_badge.setText(
            tr("fc_due_badge", ul, reps=w.sr_reps) if w.sr_reps > 0 else tr("fc_new_badge", ul)
        )
        self.sr_badge.show()
        self.word_lbl.setText(w.word)
        phon = f"/{w.phonetic_us}/" if w.phonetic_us else (f"/{w.phonetic_uk}/" if w.phonetic_uk else tr("fc_audio", ul))
        self.audio_btn.setText(phon)
        self.audio_btn.show()

        if self._revealed:
            if w.definitions:
                lines = [
                    f"<span style='color:{p['text_muted']}; font-weight:600;'>{d.get('pos', '')}</span>  {d.get('meaning', '')}".strip()
                    for d in w.definitions
                ]
                html = "<br>".join(lines)
            else:
                html = w.summary or tr("no_meaning", ul)
            if w.academic_note:
                html += f"<br><br><span style='color:{p['accent_text']};'>{tr('academic_prefix', ul, note=w.academic_note)}</span>"
            self.answer_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            self.answer_lbl.setText(html)

            if w.examples:
                ex = w.examples[0]
                self.example_lbl.setText(f"“{ex.sentence}”")
                self.example_tran_lbl.setText(ex.translation)
                self.example_tran_lbl.setVisible(bool(ex.translation))
                ctx_prefix = "Context: " if ul == "en" else "句中释义："
                self.example_ctx_lbl.setText(f"{ctx_prefix}{ex.context_meaning}")
                self.example_ctx_lbl.setVisible(bool(ex.context_meaning))
                self.example_box.show()
            else:
                self.example_box.hide()

            if w.sources:
                src_prefix = "Papers: " if ul == "en" else "出现文献："
                self.sources_lbl.setText(src_prefix + "  ·  ".join(w.sources))
                self.sources_lbl.show()
            else:
                self.sources_lbl.hide()

            # Update SM-2 interval previews on rating buttons
            ivs = preview_sm2_intervals(w, ui_lang=ul)
            self.again_btn.setText(f"{tr('fc_again', ul)} · {ivs['again']}  (1)")
            self.hard_btn.setText(f"{tr('fc_hard', ul)} · {ivs['hard']}  (2)")
            self.good_btn.setText(f"{tr('fc_good', ul)} · {ivs['good']}  (3)")
            self.pre_reveal_bar.hide()
            self.rating_bar.show()
        else:
            self.answer_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.answer_lbl.setText(
                "Recall the meaning in context, then press Space or click Show Answer."
                if ul == "en"
                else "回忆这个词在文献中的含义，按空格或点击「显示释义」核对"
            )
            if w.examples:
                self.example_lbl.setText(w.examples[0].sentence)
                self.example_tran_lbl.hide()
                self.example_ctx_lbl.hide()
                self.example_box.show()
            else:
                self.example_box.hide()
            self.sources_lbl.hide()
            self.rating_bar.hide()
            self.pre_reveal_bar.show()

    def _toggle_reveal(self) -> None:
        self._revealed = not self._revealed
        self._render()

    def _next(self) -> None:
        if not self._deck:
            return
        self._idx = (self._idx + 1) % len(self._deck)
        self._revealed = False
        self._render()

    def _prev(self) -> None:
        if not self._deck:
            return
        self._idx = (self._idx - 1) % len(self._deck)
        self._revealed = False
        self._render()

    def _rate_current(self, rating: str) -> None:
        w = self._current()
        if w is None:
            return
        updated = self.storage.review_word(w.id, rating)
        self.vocab_changed.emit()

        # Requeue forgotten cards near the end of this session so user actively re-tests them!
        if rating == "again" and updated is not None:
            self._deck[self._idx] = updated
            if len(self._deck) > 1:
                card = self._deck.pop(self._idx)
                insert_pos = min(len(self._deck), self._idx + 3)
                self._deck.insert(insert_pos, card)
                if self._idx >= len(self._deck):
                    self._idx = 0
        else:
            self._deck.pop(self._idx)
            if not self._deck:
                self._completed = True
            elif self._idx >= len(self._deck):
                self._idx = 0

        self._revealed = False
        self._render()

    def _play_current(self) -> None:
        w = self._current()
        if w:
            self.audio.play(w.word, accent="us")


class VocabWindow(QMainWindow):
    """True macOS two-zone frameless vocabulary book with serene editorial reading pane."""

    open_settings_requested = Signal()
    toggle_enabled_requested = Signal()
    quick_lookup_requested = Signal(str)
    pinned_paper_changed = Signal(str)
    language_changed = Signal(str, str)
    ocr_requested = Signal()

    _ex_analyzed = Signal(str, str, str)
    _existing_ex_analyzed = Signal(int, str, str)

    def __init__(
        self,
        config: AppConfig,
        storage: VocabStorage,
        translator: TranslationService,
        audio: AudioPlayer,
    ) -> None:
        super().__init__()
        self.config = config
        self.storage = storage
        self.translator = translator
        self.audio = audio

        self._words: list[WordEntry] = []
        self._selected_word_id: int | None = None
        self._detail_revealed: bool = False
        self._mask_mode: bool = bool(config.vocab_mask_meanings)
        self._filter_mode: str = "all"
        self._really_quit: bool = False

        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle("LumenWord")
        self.resize(1100, 720)
        self.setMinimumSize(880, 560)

        self._build_ui()
        self.toast = SonnerToast(self)
        self._ex_analyzed.connect(self._on_new_example_analyzed)
        self._existing_ex_analyzed.connect(self._on_existing_example_analyzed)
        self.apply_ui_language()
        self.refresh_theme_icons()
        self.refresh_all()

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self.apply_glass_effect()

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        if self.isVisible():
            if self.isMaximized():
                update_rounded_region(self, corner_radius=0)
            elif self.config.enable_glass:
                update_rounded_region(self, corner_radius=12)

    def apply_glass_effect(self) -> None:
        radius = 0 if self.isMaximized() else 12
        apply_acrylic_glass(
            self,
            theme=self.config.theme,
            enabled=self.config.enable_glass,
            frameless=True,
            corner_radius=radius,
        )
        self.segmented.set_theme(self.config.theme)
        self.refresh_theme_icons()
        self.update()

    # --- Native OS 8-way resize via WM_NCHITTEST (zero stuck cursors!) ---
    def nativeEvent(self, eventType, message):  # type: ignore[override]
        if sys.platform == "win32" and not self.isMaximized():
            if eventType in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                try:
                    msg = wt.MSG.from_address(int(message))
                    if msg.message == 0x0084:  # WM_NCHITTEST
                        x = ctypes.c_short(msg.lParam & 0xFFFF).value
                        y = ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value
                        rect = wt.RECT()
                        ctypes.windll.user32.GetWindowRect(int(self.winId()), ctypes.byref(rect))
                        m = max(6, int(round(_RESIZE_MARGIN * (self.devicePixelRatioF() or 1.0))))
                        left = (x - rect.left) < m
                        right = (rect.right - x) < m
                        top = (y - rect.top) < m
                        bottom = (rect.bottom - y) < m
                        if top and left:
                            return True, 13
                        if top and right:
                            return True, 14
                        if bottom and left:
                            return True, 16
                        if bottom and right:
                            return True, 17
                        if left:
                            return True, 10
                        if right:
                            return True, 11
                        if top:
                            return True, 12
                        if bottom:
                            return True, 15
                except Exception:
                    pass
        return super().nativeEvent(eventType, message)

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() <= 48:
            wh = self.windowHandle()
            if wh:
                wh.startSystemMove()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() <= 48:
            self._toggle_maximize()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def _toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def _build_ui(self) -> None:
        frame = QWidget()
        frame.setObjectName("AppFrame")
        self.setCentralWidget(frame)

        outer = QHBoxLayout(frame)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(1)
        splitter.setChildrenCollapsible(False)
        outer.addWidget(splitter)

        # ====================================================================
        # LEFT ZONE: Full-Height Translucent Frosted Sidebar
        # ====================================================================
        sidebar = QWidget()
        sidebar.setObjectName("MacSidebar")
        sidebar.setMinimumWidth(275)
        sidebar.setMaximumWidth(400)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(14, 12, 14, 12)
        sb.setSpacing(10)

        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(2, 2, 2, 2)
        brand_row.setSpacing(8)

        self.logo_lbl = QLabel()
        self.logo_lbl.setPixmap(create_app_icon(True).pixmap(24, 24))
        brand_row.addWidget(self.logo_lbl)

        title_lbl = QLabel("LumenWord")
        title_lbl.setObjectName("BrandTitle")
        brand_row.addWidget(title_lbl)

        brand_row.addStretch(1)

        self.stats_lbl = QLabel("")
        self.stats_lbl.setObjectName("MutedLabel")
        brand_row.addWidget(self.stats_lbl)
        sb.addLayout(brand_row)

        # Single unified search bar: live filter + press Enter to look up new word!
        self.search_input = QLineEdit()
        self.search_input.setObjectName("MacSearch")
        self.search_input.setPlaceholderText("搜索单词本，或输入生词按回车查词…")
        self.search_input.textChanged.connect(self.refresh_list)
        self.search_input.returnPressed.connect(self._on_search_enter)
        sb.addWidget(self.search_input)

        self.segmented = SlidingSegmentedControl(
            [
                ("all", "全部"),
                ("unmastered", "学习中"),
                ("frequent", "高频"),
                ("mastered", "已掌握"),
            ],
            theme=self.config.theme,
        )
        self.segmented.changed.connect(self._set_filter_mode)
        sb.addWidget(self.segmented)

        sub_filter = QHBoxLayout()
        sub_filter.setSpacing(6)

        self.source_combo = QComboBox()
        self.source_combo.addItem("全部文献", "")
        self.source_combo.currentIndexChanged.connect(self.refresh_list)
        sub_filter.addWidget(self.source_combo, 2)

        self.tag_combo = QComboBox()
        self.tag_combo.addItem("标签", "")
        self.tag_combo.currentIndexChanged.connect(self.refresh_list)
        sub_filter.addWidget(self.tag_combo, 1)

        self.sort_combo = QComboBox()
        self.sort_combo.addItem("最近", "last_seen")
        self.sort_combo.addItem("频次", "encounters")
        self.sort_combo.addItem("新增", "created")
        self.sort_combo.addItem("A-Z", "alpha")
        idx = self.sort_combo.findData(self.config.vocab_sort_by)
        if idx >= 0:
            self.sort_combo.setCurrentIndex(idx)
        self.sort_combo.currentIndexChanged.connect(self._on_sort_changed)
        sub_filter.addWidget(self.sort_combo, 1)
        sb.addLayout(sub_filter)

        self.word_list = QListWidget()
        self.word_list.setObjectName("SidebarList")
        self.word_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.word_list.setSpacing(2)
        self.word_list.setUniformItemSizes(False)
        self.word_list.currentItemChanged.connect(self._on_selection_changed)
        sb.addWidget(self.word_list, 1)

        # Quiet Bottom Utility Dock (global capture, language, OCR, library & settings)
        sb.addWidget(self._make_hairline())
        sidebar_footer = QWidget()
        sf = QVBoxLayout(sidebar_footer)
        sf.setContentsMargins(0, 6, 0, 0)
        sf.setSpacing(6)

        sf_row1 = QHBoxLayout()
        sf_row1.setContentsMargins(0, 0, 0, 0)
        sf_row1.setSpacing(6)

        self.pause_btn = QPushButton("划词中")
        self.pause_btn.setIconSize(QSize(11, 11))
        self.pause_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pause_btn.clicked.connect(self.toggle_enabled_requested.emit)
        sf_row1.addWidget(self.pause_btn)

        self.lang_pill_btn = QPushButton("自动 → 简中")
        self.lang_pill_btn.setObjectName("PaperPillBtn")
        self.lang_pill_btn.setIconSize(QSize(12, 12))
        self.lang_pill_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lang_pill_btn.setToolTip("点击切换划词与例句翻译语种")
        self.lang_pill_btn.clicked.connect(self._open_language_popover)
        sf_row1.addWidget(self.lang_pill_btn)
        self.sync_language_pill()

        sf_row1.addStretch(1)

        self.settings_btn = QPushButton("")
        self.settings_btn.setObjectName("IconButton")
        self.settings_btn.setIconSize(QSize(15, 15))
        self.settings_btn.setFixedSize(28, 28)
        self.settings_btn.setToolTip("偏好设置")
        self.settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.settings_btn.clicked.connect(self.open_settings_requested.emit)
        sf_row1.addWidget(self.settings_btn)
        sf.addLayout(sf_row1)

        sf_row2 = QHBoxLayout()
        sf_row2.setContentsMargins(0, 0, 0, 0)
        sf_row2.setSpacing(6)

        self.ocr_btn = QPushButton("OCR")
        self.ocr_btn.setObjectName("GhostButton")
        self.ocr_btn.setIconSize(QSize(13, 13))
        self.ocr_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ocr_btn.setToolTip(tr("ocr_tip", self.config.ui_lang))
        self.ocr_btn.clicked.connect(self.ocr_requested.emit)
        sf_row2.addWidget(self.ocr_btn)

        self.data_btn = QPushButton("词库")
        self.data_btn.setObjectName("GhostButton")
        self.data_btn.setIconSize(QSize(13, 13))
        self.data_btn.setToolTip("导入本地极速词库或导出单词本")
        self.data_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.data_menu = QMenu(self)
        self.act_import_data = self.data_menu.addAction(
            tr("menu_import", self.config.ui_lang), self.open_import_dialog
        )
        self.data_menu.addSeparator()
        self.act_exp_csv = self.data_menu.addAction(
            tr("menu_export_csv", self.config.ui_lang), lambda: self._export("csv")
        )
        self.act_exp_anki = self.data_menu.addAction(
            tr("menu_export_anki", self.config.ui_lang), lambda: self._export("anki")
        )
        self.act_exp_md = self.data_menu.addAction(
            tr("menu_export_md", self.config.ui_lang), lambda: self._export("md")
        )
        self.data_btn.setMenu(self.data_menu)
        sf_row2.addWidget(self.data_btn)

        sf_row2.addStretch(1)
        sf.addLayout(sf_row2)
        sb.addWidget(sidebar_footer)

        splitter.addWidget(sidebar)

        # ====================================================================
        # RIGHT ZONE: Pure Crisp Editorial Canvas (Minimalist, Uncluttered Header!)
        # ====================================================================
        editorial = QWidget()
        editorial.setObjectName("EditorialPane")
        editorial.setMinimumWidth(560)
        ed = QVBoxLayout(editorial)
        ed.setContentsMargins(0, 0, 0, 0)
        ed.setSpacing(0)

        header_bar = QWidget()
        header_bar.setObjectName("UnifiedHeader")
        header_bar.setFixedHeight(48)
        hb = QHBoxLayout(header_bar)
        hb.setContentsMargins(18, 0, 10, 0)
        hb.setSpacing(6)

        # Left: Single serene clickable Paper Pill with ample breathing room
        self.paper_pill_btn = QPushButton("固定当前文献")
        self.paper_pill_btn.setObjectName("PaperPillBtn")
        self.paper_pill_btn.setIconSize(QSize(12, 12))
        self.paper_pill_btn.setMaximumWidth(280)
        self.paper_pill_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.paper_pill_btn.setToolTip("点击设置或切换当前固定阅读的文献名称")
        self.paper_pill_btn.clicked.connect(self._open_paper_popover)
        hb.addWidget(self.paper_pill_btn)

        hb.addStretch(1)

        # Right: ONLY the 2 study-mode controls + native-style window controls
        self.mask_btn = QPushButton("自测")
        self.mask_btn.setObjectName("GhostButton")
        self.mask_btn.setIconSize(QSize(13, 13))
        self.mask_btn.setCheckable(True)
        self.mask_btn.setChecked(self._mask_mode)
        self.mask_btn.setToolTip("遮挡释义自测模式")
        self.mask_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mask_btn.clicked.connect(self._toggle_mask_mode)
        hb.addWidget(self.mask_btn)

        self.quiz_btn = QPushButton("抽卡")
        self.quiz_btn.setObjectName("GhostButton")
        self.quiz_btn.setIconSize(QSize(13, 13))
        self.quiz_btn.setToolTip("抽卡复习模式")
        self.quiz_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.quiz_btn.clicked.connect(self._open_flashcards)
        hb.addWidget(self.quiz_btn)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setFixedSize(1, 16)
        sep.setStyleSheet("background: rgba(128, 128, 128, 0.24); border: none;")
        hb.addWidget(sep)

        self.min_btn = QPushButton("")
        self.min_btn.setObjectName("WinCtrlBtn")
        self.min_btn.setFixedSize(28, 28)
        self.min_btn.setToolTip("最小化")
        self.min_btn.clicked.connect(self.showMinimized)
        hb.addWidget(self.min_btn)

        self.max_btn = QPushButton("")
        self.max_btn.setObjectName("WinCtrlBtn")
        self.max_btn.setFixedSize(28, 28)
        self.max_btn.setToolTip("最大化 / 还原")
        self.max_btn.clicked.connect(self._toggle_maximize)
        hb.addWidget(self.max_btn)

        self.win_close_btn = QPushButton("")
        self.win_close_btn.setObjectName("WinCloseBtn")
        self.win_close_btn.setFixedSize(28, 28)
        self.win_close_btn.setToolTip("隐藏到系统托盘（划词继续运行）")
        self.win_close_btn.clicked.connect(self.hide)
        hb.addWidget(self.win_close_btn)

        ed.addWidget(header_bar)

        # Centered Editorial Reading ScrollArea (max-width 680px — Apple Dictionary / Craft measure!)
        self.detail_scroll = QScrollArea()
        self.detail_scroll.setWidgetResizable(True)
        self.detail_scroll.setFrameShape(QFrame.Shape.NoFrame)

        scroll_host = QWidget()
        host_layout = QHBoxLayout(scroll_host)
        host_layout.setContentsMargins(36, 26, 36, 36)
        host_layout.setSpacing(0)

        host_layout.addStretch(1)
        self.detail_column = QWidget()
        self.detail_column.setMaximumWidth(680)
        self.detail_column.setMinimumWidth(460)
        self.detail_column.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.detail_layout = QVBoxLayout(self.detail_column)
        self.detail_layout.setContentsMargins(0, 0, 0, 0)
        self.detail_layout.setSpacing(18)

        self._build_detail_panel()
        host_layout.addWidget(self.detail_column, 10)
        host_layout.addStretch(1)

        self.detail_scroll.setWidget(scroll_host)
        ed.addWidget(self.detail_scroll, 1)

        splitter.addWidget(editorial)
        splitter.setSizes([310, 790])

        self.update_enabled_indicator()
        self.sync_pinned_paper_bar()

    def _build_detail_panel(self) -> None:
        dl = self.detail_layout

        self.empty_detail_lbl = QLabel(
            "选择左侧词条查看详情\n或在 Zotero、Edge、Acrobat 等任意软件中划词收藏生词"
        )
        self.empty_detail_lbl.setObjectName("MutedLabel")
        self.empty_detail_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_detail_lbl.setWordWrap(True)
        self.empty_detail_lbl.setStyleSheet("padding: 120px 24px; font-size: 13.5px; line-height: 1.8;")
        dl.addWidget(self.empty_detail_lbl)

        self.detail_content = QWidget()
        cl = QVBoxLayout(self.detail_content)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(18)

        # --- 1. Hero Word Block ---
        hero_box = QVBoxLayout()
        hero_box.setSpacing(8)

        h = QHBoxLayout()
        h.setSpacing(10)
        self.d_word_lbl = QLabel("")
        self.d_word_lbl.setObjectName("WordTitle")
        self.d_word_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        h.addWidget(self.d_word_lbl)

        self.d_encounter_badge = QLabel("")
        self.d_encounter_badge.setObjectName("EncounterBadge")
        h.addWidget(self.d_encounter_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        h.addStretch(1)

        self.d_master_btn = QPushButton("标为已掌握")
        self.d_master_btn.setIconSize(QSize(13, 13))
        self.d_master_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.d_master_btn.clicked.connect(self._toggle_mastered)
        h.addWidget(self.d_master_btn)

        self.d_del_btn = QPushButton("")
        self.d_del_btn.setObjectName("DangerButton")
        self.d_del_btn.setIconSize(QSize(14, 14))
        self.d_del_btn.setFixedSize(30, 30)
        self.d_del_btn.setToolTip("删除此单词")
        self.d_del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.d_del_btn.clicked.connect(self._delete_current_word)
        h.addWidget(self.d_del_btn)
        hero_box.addLayout(h)

        ph = QHBoxLayout()
        ph.setSpacing(8)
        self.d_us_btn = QPushButton("")
        self.d_us_btn.setObjectName("PhoneticPill")
        self.d_us_btn.setIconSize(QSize(13, 13))
        self.d_us_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.d_us_btn.clicked.connect(lambda: self._play_selected("us"))
        ph.addWidget(self.d_us_btn)

        self.d_uk_btn = QPushButton("")
        self.d_uk_btn.setObjectName("PhoneticPill")
        self.d_uk_btn.setIconSize(QSize(13, 13))
        self.d_uk_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.d_uk_btn.clicked.connect(lambda: self._play_selected("uk"))
        ph.addWidget(self.d_uk_btn)

        ph.addStretch(1)
        self.d_time_lbl = QLabel("")
        self.d_time_lbl.setObjectName("MutedLabel")
        ph.addWidget(self.d_time_lbl)
        hero_box.addLayout(ph)
        cl.addLayout(hero_box)

        # --- 2. Definitions / Calm Frosted Self-Test Reveal Card ---
        self.reveal_detail_btn = QPushButton("释义已遮挡 · 点击揭晓释义与例句译文")
        self.reveal_detail_btn.setObjectName("RevealCardBtn")
        self.reveal_detail_btn.setIconSize(QSize(15, 15))
        self.reveal_detail_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reveal_detail_btn.clicked.connect(self._reveal_detail)
        self.reveal_detail_btn.hide()
        cl.addWidget(self.reveal_detail_btn)

        self.d_defs_box = QWidget()
        dbl = QVBoxLayout(self.d_defs_box)
        dbl.setContentsMargins(0, 2, 0, 2)
        dbl.setSpacing(10)

        self.d_defs_lbl = QLabel("")
        self.d_defs_lbl.setWordWrap(True)
        self.d_defs_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.d_defs_lbl.setStyleSheet("font-size: 14.8px; line-height: 1.75;")
        dbl.addWidget(self.d_defs_lbl)

        self.d_academic_lbl = QLabel("")
        self.d_academic_lbl.setObjectName("AcademicBox")
        self.d_academic_lbl.setWordWrap(True)
        dbl.addWidget(self.d_academic_lbl)
        cl.addWidget(self.d_defs_box)

        cl.addWidget(self._make_hairline())

        # --- 3. Examples Section (Clean Pull-Quotes + Collapsible Add-Example Form) ---
        ex_hdr = QHBoxLayout()
        self.d_ex_title = QLabel("例句与语境")
        self.d_ex_title.setObjectName("SectionLabel")
        ex_hdr.addWidget(self.d_ex_title)
        ex_hdr.addStretch(1)

        self.toggle_add_ex_btn = QPushButton("添加例句")
        self.toggle_add_ex_btn.setObjectName("SmallChip")
        self.toggle_add_ex_btn.setIconSize(QSize(12, 12))
        self.toggle_add_ex_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_add_ex_btn.clicked.connect(self._toggle_add_example_box)
        ex_hdr.addWidget(self.toggle_add_ex_btn)
        cl.addLayout(ex_hdr)

        self.d_examples_container = QWidget()
        self.d_examples_layout = QVBoxLayout(self.d_examples_container)
        self.d_examples_layout.setContentsMargins(0, 0, 0, 0)
        self.d_examples_layout.setSpacing(10)
        cl.addWidget(self.d_examples_container)

        # Collapsible Add-Example Drawer (HIDDEN by default -> zero form clutter!)
        self.add_ex_box = QWidget()
        self.add_ex_box.setObjectName("SubtleBox")
        ael = QVBoxLayout(self.add_ex_box)
        ael.setContentsMargins(14, 12, 14, 12)
        ael.setSpacing(8)

        aeh = QHBoxLayout()
        add_t = QLabel("添加新例句")
        add_t.setObjectName("SectionLabel")
        aeh.addWidget(add_t)
        aeh.addStretch(1)
        self.d_trans_ex_btn = QPushButton("译句 + AI 句中义")
        self.d_trans_ex_btn.setObjectName("SmallChip")
        self.d_trans_ex_btn.setIconSize(QSize(12, 12))
        self.d_trans_ex_btn.clicked.connect(self._analyze_new_example)
        aeh.addWidget(self.d_trans_ex_btn)
        ael.addLayout(aeh)

        self.d_new_ex_sent = QPlainTextEdit()
        self.d_new_ex_sent.setPlaceholderText("输入或粘贴文献中的英文原句…")
        self.d_new_ex_sent.setFixedHeight(52)
        ael.addWidget(self.d_new_ex_sent)

        self.d_new_ex_tran = QPlainTextEdit()
        self.d_new_ex_tran.setPlaceholderText("例句中文翻译…")
        self.d_new_ex_tran.setFixedHeight(40)
        ael.addWidget(self.d_new_ex_tran)

        self.d_new_ex_ctx = QLineEdit()
        self.d_new_ex_ctx.setPlaceholderText("AI 句中释义（该单词在这句话里的具体含义）…")
        ael.addWidget(self.d_new_ex_ctx)

        add_btn_row = QHBoxLayout()
        add_btn_row.addStretch(1)
        cancel_ex_btn = QPushButton("取消")
        cancel_ex_btn.setObjectName("GhostButton")
        cancel_ex_btn.clicked.connect(self._toggle_add_example_box)
        add_btn_row.addWidget(cancel_ex_btn)

        self.d_add_ex_btn = QPushButton("保存例句")
        self.d_add_ex_btn.setObjectName("PrimaryButton")
        self.d_add_ex_btn.setIconSize(QSize(13, 13))
        self.d_add_ex_btn.clicked.connect(self._add_new_example)
        add_btn_row.addWidget(self.d_add_ex_btn)
        ael.addLayout(add_btn_row)

        self.add_ex_box.hide()
        cl.addWidget(self.add_ex_box)

        cl.addWidget(self._make_hairline())

        # --- 4. Quiet Sources & Tags Footer (Chips First, Inline Inputs Hidden Until Clicked!) ---
        src_hdr = QHBoxLayout()
        self.d_sources_title = QLabel("出现文献")
        self.d_sources_title.setObjectName("SectionLabel")
        src_hdr.addWidget(self.d_sources_title)
        src_hdr.addStretch(1)

        self.toggle_add_src_btn = QPushButton("添加文献")
        self.toggle_add_src_btn.setObjectName("SmallChip")
        self.toggle_add_src_btn.setIconSize(QSize(11, 11))
        self.toggle_add_src_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_add_src_btn.clicked.connect(self._toggle_add_source_row)
        src_hdr.addWidget(self.toggle_add_src_btn)
        cl.addLayout(src_hdr)

        self.d_sources_chips_widget = QWidget()
        self.d_sources_chips_layout = QVBoxLayout(self.d_sources_chips_widget)
        self.d_sources_chips_layout.setContentsMargins(0, 0, 0, 0)
        self.d_sources_chips_layout.setSpacing(6)
        cl.addWidget(self.d_sources_chips_widget)

        self.add_src_bar = QWidget()
        asr = QHBoxLayout(self.add_src_bar)
        asr.setContentsMargins(0, 2, 0, 2)
        asr.setSpacing(6)
        self.d_add_source_edit = QLineEdit()
        self.d_add_source_edit.setPlaceholderText("输入来源文献名，按回车添加…")
        self.d_add_source_edit.returnPressed.connect(self._add_source_to_word)
        asr.addWidget(self.d_add_source_edit, 1)

        add_src_ok = QPushButton("添加")
        add_src_ok.setObjectName("PrimaryButton")
        add_src_ok.clicked.connect(self._add_source_to_word)
        asr.addWidget(add_src_ok)

        self.d_link_pinned_btn = QPushButton("填入固定文献")
        self.d_link_pinned_btn.setObjectName("SmallChip")
        self.d_link_pinned_btn.clicked.connect(self._add_pinned_source_to_word)
        asr.addWidget(self.d_link_pinned_btn)
        self.add_src_bar.hide()
        cl.addWidget(self.add_src_bar)

        # Tags display row + collapsible inline editor
        tag_hdr = QHBoxLayout()
        tag_lbl = QLabel("标签")
        tag_lbl.setObjectName("SectionLabel")
        tag_hdr.addWidget(tag_lbl)

        self.tags_pills_widget = QWidget()
        self.tags_pills_layout = QHBoxLayout(self.tags_pills_widget)
        self.tags_pills_layout.setContentsMargins(4, 0, 0, 0)
        self.tags_pills_layout.setSpacing(6)
        tag_hdr.addWidget(self.tags_pills_widget, 1)

        self.toggle_edit_tag_btn = QPushButton("编辑标签")
        self.toggle_edit_tag_btn.setObjectName("SmallChip")
        self.toggle_edit_tag_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_edit_tag_btn.clicked.connect(self._toggle_tag_editor)
        tag_hdr.addWidget(self.toggle_edit_tag_btn)
        cl.addLayout(tag_hdr)

        self.tag_edit_bar = QWidget()
        ter = QHBoxLayout(self.tag_edit_bar)
        ter.setContentsMargins(0, 2, 0, 2)
        ter.setSpacing(6)
        self.d_tags_edit = QLineEdit()
        self.d_tags_edit.setPlaceholderText("多个标签用逗号分隔，如：单细胞, 方法论, 高频")
        self.d_tags_edit.returnPressed.connect(self._save_tags)
        ter.addWidget(self.d_tags_edit, 1)

        save_tag_btn = QPushButton("保存")
        save_tag_btn.setObjectName("PrimaryButton")
        save_tag_btn.clicked.connect(self._save_tags)
        ter.addWidget(save_tag_btn)
        self.tag_edit_bar.hide()
        cl.addWidget(self.tag_edit_bar)

        cl.addStretch(1)
        dl.addWidget(self.detail_content)
        self.detail_content.hide()

    @staticmethod
    def _make_hairline() -> QFrame:
        f = QFrame()
        f.setFrameShape(QFrame.Shape.HLine)
        f.setStyleSheet("max-height: 1px; background: rgba(60, 60, 67, 0.12); border: none;")
        return f

    def _toggle_add_example_box(self) -> None:
        vis = not self.add_ex_box.isVisible()
        self.add_ex_box.setVisible(vis)
        if vis:
            self.d_new_ex_sent.setFocus()

    def _toggle_add_source_row(self) -> None:
        vis = not self.add_src_bar.isVisible()
        self.add_src_bar.setVisible(vis)
        if vis:
            self.d_add_source_edit.setFocus()

    def _toggle_tag_editor(self) -> None:
        vis = not self.tag_edit_bar.isVisible()
        self.tag_edit_bar.setVisible(vis)
        if vis:
            self.d_tags_edit.setFocus()

    def _open_paper_popover(self) -> None:
        pop = PinPaperPopover(
            current_paper=(self.config.pinned_paper or "").strip(),
            recent_papers=self.storage.get_all_sources(),
            config=self.config,
            parent=self,
        )
        pop.paper_updated.connect(self._on_paper_updated)
        global_pt = self.paper_pill_btn.mapToGlobal(QPoint(0, self.paper_pill_btn.height() + 6))
        pop.move(global_pt)
        pop.exec()

    def _on_paper_updated(self, paper: str) -> None:
        self.config.pinned_paper = paper
        self.config.save()
        self.sync_pinned_paper_bar()
        self.pinned_paper_changed.emit(paper)
        if paper:
            self.toast.show_message(f"已固定当前文献：{paper[:28]}", kind="success")
        else:
            self.toast.show_message("已取消固定，恢复自动识别阅读窗口", kind="neutral")

    def sync_language_pill(self) -> None:
        ul = self.config.ui_lang
        src = get_lang_short_label(self.config.source_lang, ul)
        tgt = get_lang_short_label(self.config.target_lang, ul)
        self.lang_pill_btn.setText(f"{src} → {tgt}")
        is_custom = not (self.config.source_lang == "auto" and self.config.target_lang == "zh-CN")
        self.lang_pill_btn.setProperty("pinned", "true" if is_custom else "false")
        self.lang_pill_btn.style().unpolish(self.lang_pill_btn)
        self.lang_pill_btn.style().polish(self.lang_pill_btn)

    def apply_ui_language(self) -> None:
        """Update all main-window labels, menus, pills, segmented filters, and tooltips live."""
        ul = self.config.ui_lang
        self.search_input.setPlaceholderText(tr("search_ph", ul))
        self.segmented.set_labels(
            [
                ("all", tr("seg_all", ul)),
                ("unmastered", tr("seg_unmastered", ul)),
                ("frequent", tr("seg_frequent", ul)),
                ("mastered", tr("seg_mastered", ul)),
            ]
        )
        if self.source_combo.count() > 0:
            self.source_combo.setItemText(0, tr("filter_all_papers", ul))
        if self.tag_combo.count() > 0:
            self.tag_combo.setItemText(0, tr("filter_tags", ul))
        sort_labels = [
            tr("sort_last_seen", ul),
            tr("sort_encounters", ul),
            tr("sort_created", ul),
            tr("sort_alpha", ul),
        ]
        for i, lbl in enumerate(sort_labels):
            if i < self.sort_combo.count():
                self.sort_combo.setItemText(i, lbl)

        self.sync_pinned_paper_bar()
        self.sync_language_pill()
        self.lang_pill_btn.setToolTip(tr("lang_pill_tip", ul))
        self.ocr_btn.setText(tr("ocr_btn", ul))
        self.ocr_btn.setToolTip(tr("ocr_tip", ul))
        self.mask_btn.setText(tr("self_test_btn", ul))
        self.mask_btn.setToolTip(tr("self_test_tip", ul))
        self.quiz_btn.setText(tr("flashcards_btn", ul))
        self.quiz_btn.setToolTip(tr("flashcards_tip", ul))
        self.data_btn.setText(tr("library_btn", ul))
        self.data_btn.setToolTip(tr("library_tip", ul))
        self.act_import_data.setText(tr("menu_import", ul))
        self.act_exp_csv.setText(tr("menu_export_csv", ul))
        self.act_exp_anki.setText(tr("menu_export_anki", ul))
        self.act_exp_md.setText(tr("menu_export_md", ul))
        self.settings_btn.setToolTip(tr("settings_tip", ul))
        self.min_btn.setToolTip(tr("minimize", ul))
        self.max_btn.setToolTip(tr("maximize", ul))
        self.win_close_btn.setToolTip(tr("hide_to_tray", ul))
        self.empty_detail_lbl.setText(tr("empty_detail", ul))
        self.reveal_detail_btn.setText(tr("reveal_btn", ul))
        self.d_ex_title.setText(tr("examples_section", ul))
        self.toggle_add_ex_btn.setText(tr("add_example_chip", ul))
        self.d_sources_title.setText(tr("sources_section", ul))
        self.toggle_add_src_btn.setText(tr("add_source_chip", ul))
        self.update_enabled_indicator()
        self.refresh_all()

    def _open_language_popover(self) -> None:
        pop = LanguagePopover(
            source_lang=self.config.source_lang,
            target_lang=self.config.target_lang,
            config=self.config,
            parent=self,
        )
        pop.language_updated.connect(self._on_language_updated)
        pop.adjustSize()
        # Open cleanly ABOVE the sidebar footer pill so it never clips off the bottom of the screen
        global_pt = self.lang_pill_btn.mapToGlobal(QPoint(0, -pop.sizeHint().height() - 6))
        pop.move(global_pt)
        pop.exec()

    def _on_language_updated(self, src: str, tgt: str) -> None:
        self.config.source_lang = src
        self.config.target_lang = tgt
        self.config.save()
        self.sync_language_pill()
        self.refresh_theme_icons()
        self.language_changed.emit(src, tgt)
        ul = self.config.ui_lang
        s_lbl = get_lang_short_label(src, ul)
        t_lbl = get_lang_short_label(tgt, ul)
        msg = f"Languages: {s_lbl} → {t_lbl}" if ul == "en" else f"翻译语种已切换为：{s_lbl} → {t_lbl}"
        self.toast.show_message(msg, kind="success")

    def refresh_theme_icons(self) -> None:
        p = get_palette(self.config.theme)
        ic = p["icon"]
        ac = p["accent"]
        cta_fg = p["cta_fg"]

        self.logo_lbl.setPixmap(create_app_icon(self.config.enabled).pixmap(24, 24))
        self.paper_pill_btn.setIcon(draw_icon("pin", ac if self.config.pinned_paper else ic, 12))
        lang_custom = not (self.config.source_lang == "auto" and self.config.target_lang == "zh-CN")
        self.lang_pill_btn.setIcon(draw_icon("globe", ac if lang_custom else ic, 12))
        self.ocr_btn.setIcon(draw_icon("scan", ic, 13))
        self.mask_btn.setIcon(draw_icon("eye", ac if self._mask_mode else ic, 13))
        self.quiz_btn.setIcon(draw_icon("layers", ic, 13))
        self.data_btn.setIcon(draw_icon("download", ic, 13))
        self.settings_btn.setIcon(draw_icon("sliders", ic, 15))
        self.min_btn.setIcon(draw_icon("minimize", ic, 13))
        self.max_btn.setIcon(draw_icon("maximize", ic, 12))
        self.win_close_btn.setIcon(draw_icon("close", ic, 13))
        self.d_us_btn.setIcon(draw_icon("volume", ic, 13))
        self.d_uk_btn.setIcon(draw_icon("volume", ic, 13))
        self.d_del_btn.setIcon(draw_icon("trash", p["danger"], 14))
        self.reveal_detail_btn.setIcon(draw_icon("eye", ac, 15))
        self.toggle_add_ex_btn.setIcon(draw_icon("plus", ic, 11))
        self.toggle_add_src_btn.setIcon(draw_icon("plus", ic, 11))
        self.d_trans_ex_btn.setIcon(draw_icon("sparkles", ac, 12))
        self.d_add_ex_btn.setIcon(draw_icon("plus", cta_fg, 13))
        self.update_enabled_indicator()

    def open_import_dialog(self) -> None:
        dlg = ImportWordbookDialog(self.config, self.storage, self)
        dlg.imported.connect(self._on_imported)
        dlg.exec()

    def _on_imported(self, msg: str) -> None:
        self.refresh_all()
        self.toast.show_message(msg, kind="success", duration_ms=3000)

    def _build_word_card_widget(self, w: WordEntry) -> QWidget:
        p = get_palette(self.config.theme)
        card = QWidget()
        card.setObjectName("WordCardItem")
        vl = QVBoxLayout(card)
        vl.setContentsMargins(10, 8, 10, 8)
        vl.setSpacing(2)

        top = QHBoxLayout()
        top.setSpacing(6)
        w_lbl = QLabel(w.word)
        w_lbl.setStyleSheet(
            f"font-size: 13.8px; font-weight: 600; letter-spacing: -0.2px; color: {p['text']};"
        )
        top.addWidget(w_lbl)

        if w.phonetic_us:
            ph_lbl = QLabel(f"/{w.phonetic_us}/")
            ph_lbl.setStyleSheet(f"font-size: 11px; color: {p['text_muted']};")
            top.addWidget(ph_lbl)

        top.addStretch(1)

        if w.encounter_count >= 2:
            cnt = QLabel(f"×{w.encounter_count}")
            cnt.setStyleSheet(
                f"background: {p['amber_bg']}; color: {p['amber_text']}; "
                f"border: 1px solid {p['amber_border']}; border-radius: 6px; "
                "padding: 1px 5px; font-size: 10.5px; font-weight: 600;"
            )
            top.addWidget(cnt)

        if w.mastered:
            ok = QLabel("已掌握")
            ok.setStyleSheet(
                f"background: {p['green_bg']}; color: {p['green_text']}; "
                f"border: 1px solid {p['green_border']}; border-radius: 6px; "
                "padding: 1px 5px; font-size: 10.5px; font-weight: 600;"
            )
            top.addWidget(ok)
        vl.addLayout(top)

        if self._mask_mode:
            meaning_text = "释义已遮挡"
            m_color = p["text_muted"]
        else:
            raw_m = w.formatted_definitions() or "暂无释义"
            meaning_text = raw_m if len(raw_m) <= 22 else raw_m[:21] + "…"
            m_color = p["text_secondary"]

        m_lbl = QLabel(meaning_text)
        m_lbl.setStyleSheet(f"font-size: 12px; color: {m_color};")
        vl.addWidget(m_lbl)

        if w.sources:
            src_txt = w.sources[0]
            if len(src_txt) > 25:
                src_txt = src_txt[:23] + "…"
            extra = f" 等{len(w.sources)}篇" if len(w.sources) > 1 else ""
            s_lbl = QLabel(f"{src_txt}{extra}")
            s_lbl.setStyleSheet(f"font-size: 11px; color: {p['text_muted']};")
            vl.addWidget(s_lbl)

        return card

    def sync_pinned_paper_bar(self) -> None:
        ul = self.config.ui_lang
        pinned = (self.config.pinned_paper or "").strip()
        if pinned:
            short = pinned if len(pinned) <= 22 else pinned[:20] + "…"
            self.paper_pill_btn.setText(tr("pin_paper_active", ul, name=short))
            self.paper_pill_btn.setProperty("pinned", "true")
        else:
            self.paper_pill_btn.setText(tr("pin_paper_default", ul))
            self.paper_pill_btn.setProperty("pinned", "false")
        self.paper_pill_btn.style().unpolish(self.paper_pill_btn)
        self.paper_pill_btn.style().polish(self.paper_pill_btn)
        self.d_link_pinned_btn.setVisible(bool(pinned))
        self.refresh_theme_icons()

    def set_really_quit(self) -> None:
        self._really_quit = True

    def closeEvent(self, event) -> None:  # type: ignore[override]
        if self._really_quit:
            event.accept()
            return
        event.ignore()
        self.hide()

    def update_enabled_indicator(self) -> None:
        p = get_palette(self.config.theme)
        ul = self.config.ui_lang
        if self.config.enabled:
            self.pause_btn.setText(tr("listening_on", ul))
            self.pause_btn.setIcon(draw_icon("pause", p["green_text"], 11))
            self.pause_btn.setStyleSheet(
                f"background: {p['green_bg']}; color: {p['green_text']}; "
                f"border: 1px solid {p['green_border']}; font-weight: 600; border-radius: 7px; padding: 4px 9px; font-size: 12px;"
            )
        else:
            self.pause_btn.setText(tr("listening_off", ul))
            self.pause_btn.setIcon(draw_icon("play", p["amber_text"], 11))
            self.pause_btn.setStyleSheet(
                f"background: {p['amber_bg']}; color: {p['amber_text']}; "
                f"border: 1px solid {p['amber_border']}; font-weight: 600; border-radius: 7px; padding: 4px 9px; font-size: 12px;"
            )

    def _set_filter_mode(self, mode: str) -> None:
        self._filter_mode = mode
        self.refresh_list()

    def refresh_all(self) -> None:
        self._refresh_filter_options()
        self.sync_pinned_paper_bar()
        self.refresh_list()
        self._refresh_stats()

    def _refresh_stats(self) -> None:
        ul = self.config.ui_lang
        st = self.storage.get_stats()
        local_cnt = self.storage.get_local_dict_total()
        if local_cnt > 0:
            self.stats_lbl.setText(tr("stats_fmt", ul, words=st["total"], dicts=local_cnt))
        else:
            self.stats_lbl.setText(tr("stats_words_only", ul, words=st["total"]))
        due = int(st.get("due", 0))
        if due > 0:
            self.quiz_btn.setText(tr("cards_due_fmt", ul, n=due))
        else:
            self.quiz_btn.setText(tr("flashcards_btn", ul))

    def _refresh_filter_options(self) -> None:
        ul = self.config.ui_lang
        cur_src = self.source_combo.currentData() or ""
        cur_tag = self.tag_combo.currentData() or ""

        self.source_combo.blockSignals(True)
        self.source_combo.clear()
        self.source_combo.addItem(tr("filter_all_papers", ul), "")
        for s in self.storage.get_all_sources():
            label = s if len(s) <= 20 else s[:18] + "…"
            self.source_combo.addItem(label, s)
        s_idx = self.source_combo.findData(cur_src)
        if s_idx >= 0:
            self.source_combo.setCurrentIndex(s_idx)
        self.source_combo.blockSignals(False)

        self.tag_combo.blockSignals(True)
        self.tag_combo.clear()
        self.tag_combo.addItem(tr("filter_tags", ul), "")
        for t in self.storage.get_all_tags():
            self.tag_combo.addItem(f"#{t}", t)
        t_idx = self.tag_combo.findData(cur_tag)
        if t_idx >= 0:
            self.tag_combo.setCurrentIndex(t_idx)
        self.tag_combo.blockSignals(False)

    def refresh_list(self) -> None:
        self._words = self.storage.list_words(
            search=self.search_input.text(),
            filter_mode=self._filter_mode,
            source_filter=self.source_combo.currentData() or "",
            tag_filter=self.tag_combo.currentData() or "",
            sort_by=self.sort_combo.currentData() or "last_seen",
        )
        self._refresh_stats()

        self.word_list.blockSignals(True)
        self.word_list.clear()
        reselect_row = -1
        for i, w in enumerate(self._words):
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, w.id)
            card = self._build_word_card_widget(w)
            hint = card.sizeHint()
            item.setSizeHint(QSize(hint.width(), max(hint.height(), 58)))
            self.word_list.addItem(item)
            self.word_list.setItemWidget(item, card)
            if w.id == self._selected_word_id:
                reselect_row = i

        self.word_list.blockSignals(False)
        if reselect_row >= 0:
            self.word_list.setCurrentRow(reselect_row)
            self._render_detail(self._words[reselect_row])
        elif self._words:
            self.word_list.setCurrentRow(0)
            self._render_detail(self._words[0])
        else:
            self._selected_word_id = None
            self.detail_content.hide()
            self.empty_detail_lbl.show()

    def _on_selection_changed(self, current: QListWidgetItem | None, _prev: QListWidgetItem | None) -> None:
        if current is None:
            return
        word_id = current.data(Qt.ItemDataRole.UserRole)
        entry = self.storage.get_word(word_id)
        if entry is not None:
            self._selected_word_id = entry.id
            self._detail_revealed = False
            # Reset scroll cleanly to top when switching words so hero title is always visible!
            self.detail_scroll.verticalScrollBar().setValue(0)
            self.add_ex_box.hide()
            self.add_src_bar.hide()
            self.tag_edit_bar.hide()
            self._render_detail(entry)

    def _render_detail(self, w: WordEntry) -> None:
        self.empty_detail_lbl.hide()
        self.detail_content.show()

        p = get_palette(self.config.theme)
        ic = p["icon"]

        self.d_word_lbl.setText(w.word)
        self.d_encounter_badge.setText(f"遇到 {w.encounter_count} 次")
        self.d_master_btn.setText("已掌握" if w.mastered else "标为已掌握")
        self.d_master_btn.setObjectName("SuccessButton" if w.mastered else "")
        self.d_master_btn.setIcon(draw_icon("check", p["green_text"] if w.mastered else ic, 13))
        self.d_master_btn.style().unpolish(self.d_master_btn)
        self.d_master_btn.style().polish(self.d_master_btn)

        self.d_us_btn.setText(f"美 /{w.phonetic_us}/" if w.phonetic_us else "美式发音")
        self.d_uk_btn.setText(f"英 /{w.phonetic_uk}/" if w.phonetic_uk else "英式发音")
        self.d_time_lbl.setText(f"最近遇到 · {format_smart_time(w.last_seen_at)}")

        masked = self._mask_mode and not self._detail_revealed
        self.reveal_detail_btn.setVisible(masked)
        self.d_defs_box.setVisible(not masked)

        if w.definitions:
            lines = [
                f"<span style='color:{p['accent_text']}; font-weight:600;'>{d.get('pos', '')}</span>  {d.get('meaning', '')}".strip()
                for d in w.definitions
            ]
            self.d_defs_lbl.setText("<br>".join(lines))
        else:
            self.d_defs_lbl.setText(w.summary or "暂无释义")

        if w.academic_note:
            self.d_academic_lbl.setText(f"学术语境：{w.academic_note}")
            self.d_academic_lbl.show()
        else:
            self.d_academic_lbl.hide()

        # Render examples
        while self.d_examples_layout.count():
            item = self.d_examples_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not w.examples:
            empty_ex = QLabel("暂无例句，点击右上角「+ 添加例句」可补充文献原句与 AI 句中释义。")
            empty_ex.setObjectName("MutedLabel")
            self.d_examples_layout.addWidget(empty_ex)
        else:
            for ex in w.examples:
                card = QWidget()
                card.setObjectName("ExampleCard")
                el = QVBoxLayout(card)
                el.setContentsMargins(15, 11, 12, 11)
                el.setSpacing(6)

                top = QHBoxLayout()
                sent_lbl = QLabel(ex.sentence)
                sent_lbl.setWordWrap(True)
                sent_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                sent_lbl.setStyleSheet(f"font-size: 14px; font-weight: 500; line-height: 1.55; color: {p['text']};")
                top.addWidget(sent_lbl, 1)

                ex_id = ex.id
                if not ex.context_meaning:
                    ai_ex_btn = QPushButton("AI 句中义")
                    ai_ex_btn.setObjectName("SmallChip")
                    ai_ex_btn.setIcon(draw_icon("sparkles", p["accent"], 12))
                    ai_ex_btn.setIconSize(QSize(12, 12))
                    ai_ex_btn.setToolTip("使用 AI 补充该词在此例句中的语境释义")
                    ai_ex_btn.clicked.connect(
                        lambda _=False, eid=ex_id, ww=w.word, ss=ex.sentence: self._analyze_existing_example(eid, ww, ss)
                    )
                    top.addWidget(ai_ex_btn, 0, Qt.AlignmentFlag.AlignTop)

                del_ex_btn = QPushButton("")
                del_ex_btn.setObjectName("IconButton")
                del_ex_btn.setIcon(draw_icon("close", p["icon_muted"], 12))
                del_ex_btn.setIconSize(QSize(12, 12))
                del_ex_btn.setFixedSize(24, 24)
                del_ex_btn.setToolTip("删除这条例句")
                del_ex_btn.clicked.connect(lambda _=False, eid=ex_id: self._delete_example(eid))
                top.addWidget(del_ex_btn, 0, Qt.AlignmentFlag.AlignTop)
                el.addLayout(top)

                if ex.translation and not masked:
                    tr_lbl = QLabel(ex.translation)
                    tr_lbl.setWordWrap(True)
                    tr_lbl.setObjectName("SecondaryLabel")
                    el.addWidget(tr_lbl)
                elif ex.translation and masked:
                    tr_lbl = QLabel("译文已遮挡")
                    tr_lbl.setObjectName("MutedLabel")
                    el.addWidget(tr_lbl)

                if ex.context_meaning and not masked:
                    ctx_lbl = QLabel(f"句中释义：{ex.context_meaning}")
                    ctx_lbl.setObjectName("AcademicBox")
                    ctx_lbl.setWordWrap(True)
                    ctx_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                    el.addWidget(ctx_lbl)

                if ex.source:
                    src_l = QLabel(ex.source)
                    src_l.setObjectName("MutedLabel")
                    el.addWidget(src_l)

                self.d_examples_layout.addWidget(card)

        # Render interactive source paper chips
        self.d_sources_title.setText(f"出现文献（{len(w.sources)} 篇）")
        while self.d_sources_chips_layout.count():
            item = self.d_sources_chips_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not w.sources:
            no_src = QLabel("暂未关联文献")
            no_src.setObjectName("MutedLabel")
            self.d_sources_chips_layout.addWidget(no_src)
        else:
            for src in w.sources:
                row_w = QWidget()
                rl = QHBoxLayout(row_w)
                rl.setContentsMargins(0, 0, 0, 0)
                rl.setSpacing(6)

                src_btn = QPushButton(f"  {src}")
                src_btn.setObjectName("SmallChip")
                src_btn.setIcon(draw_icon("file", p["icon_muted"], 12))
                src_btn.setIconSize(QSize(12, 12))
                src_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                src_btn.setToolTip("点击筛选该文献中出现过的全部单词")
                src_btn.setStyleSheet("text-align: left; padding: 5px 10px;")
                s_val = src
                src_btn.clicked.connect(lambda _=False, sv=s_val: self._filter_by_source(sv))
                rl.addWidget(src_btn, 1)

                rm_btn = QPushButton("")
                rm_btn.setObjectName("IconButton")
                rm_btn.setIcon(draw_icon("close", p["icon_muted"], 12))
                rm_btn.setIconSize(QSize(12, 12))
                rm_btn.setToolTip("移除该来源文献")
                rm_btn.setFixedSize(26, 26)
                rm_btn.clicked.connect(lambda _=False, sv=s_val: self._remove_source_from_word(sv))
                rl.addWidget(rm_btn)
                self.d_sources_chips_layout.addWidget(row_w)

        # Render clean Tag pills
        while self.tags_pills_layout.count():
            item = self.tags_pills_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if w.tags:
            for t in w.tags:
                pill = QLabel(f"#{t}")
                pill.setObjectName("TagPill")
                self.tags_pills_layout.addWidget(pill)
        else:
            none_lbl = QLabel("无标签")
            none_lbl.setObjectName("MutedLabel")
            self.tags_pills_layout.addWidget(none_lbl)
        self.tags_pills_layout.addStretch(1)
        self.d_tags_edit.setText(", ".join(w.tags))

    def _filter_by_source(self, source_name: str) -> None:
        idx = self.source_combo.findData(source_name)
        if idx >= 0:
            self.source_combo.setCurrentIndex(idx)
            self.toast.show_message(f"已筛选文献：{source_name[:28]}", kind="neutral")

    def _add_source_to_word(self) -> None:
        if self._selected_word_id is None:
            return
        new_src = self.d_add_source_edit.text().strip()
        if not new_src:
            return
        entry = self.storage.get_word(self._selected_word_id)
        if not entry:
            return
        sources = [new_src] + [s for s in entry.sources if s != new_src]
        self.storage.update_word_sources(entry.id, sources)
        self.d_add_source_edit.clear()
        self.add_src_bar.hide()
        self.refresh_all()
        self.toast.show_message("已添加来源文献", kind="success")

    def _add_pinned_source_to_word(self) -> None:
        pinned = (self.config.pinned_paper or "").strip()
        if pinned:
            self.d_add_source_edit.setText(pinned)
            self._add_source_to_word()

    def _remove_source_from_word(self, source_name: str) -> None:
        if self._selected_word_id is None:
            return
        entry = self.storage.get_word(self._selected_word_id)
        if not entry:
            return
        updated = [s for s in entry.sources if s != source_name]
        self.storage.update_word_sources(entry.id, updated)
        self.refresh_all()
        self.toast.show_message("已移除该来源文献", kind="neutral")

    def _reveal_detail(self) -> None:
        self._detail_revealed = True
        if self._selected_word_id is not None:
            entry = self.storage.get_word(self._selected_word_id)
            if entry:
                self._render_detail(entry)

    def _toggle_mask_mode(self) -> None:
        self._mask_mode = self.mask_btn.isChecked()
        self._detail_revealed = False
        self.config.vocab_mask_meanings = self._mask_mode
        self.config.save()
        self.refresh_theme_icons()
        self.refresh_list()

    def _on_sort_changed(self) -> None:
        self.config.vocab_sort_by = self.sort_combo.currentData() or "last_seen"
        self.config.save()
        self.refresh_list()

    def _toggle_mastered(self) -> None:
        if self._selected_word_id is None:
            return
        entry = self.storage.get_word(self._selected_word_id)
        if not entry:
            return
        new_state = not entry.mastered
        self.storage.set_mastered(entry.id, new_state)
        self.refresh_list()
        self.toast.show_message("已标记为掌握" if new_state else "已移回学习中", kind="success" if new_state else "neutral")

    def _delete_current_word(self) -> None:
        if self._selected_word_id is None:
            return
        entry = self.storage.get_word(self._selected_word_id)
        if not entry:
            return
        reply = QMessageBox.question(
            self,
            "删除单词",
            f"确定要从单词本中删除「{entry.word}」及其例句吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.storage.delete_word(entry.id)
            self._selected_word_id = None
            self.refresh_all()
            self.toast.show_message(f"已删除 {entry.word}", kind="neutral")

    def _save_tags(self) -> None:
        if self._selected_word_id is None:
            return
        raw = self.d_tags_edit.text().replace("，", ",")
        tags = [t.strip() for t in raw.split(",") if t.strip()]
        self.storage.update_word_details(self._selected_word_id, tags=tags)
        self.tag_edit_bar.hide()
        self.refresh_all()
        self.toast.show_message("标签已保存", kind="success")

    def _add_new_example(self) -> None:
        if self._selected_word_id is None:
            return
        sent = self.d_new_ex_sent.toPlainText().strip()
        tran = self.d_new_ex_tran.toPlainText().strip()
        ctx = self.d_new_ex_ctx.text().strip()
        if not sent:
            return
        src = (self.config.pinned_paper or "").strip()
        self.storage.add_example(self._selected_word_id, sent, tran, context_meaning=ctx, source=src)
        self.d_new_ex_sent.clear()
        self.d_new_ex_tran.clear()
        self.d_new_ex_ctx.clear()
        self.add_ex_box.hide()
        self.refresh_all()
        self.toast.show_message("新例句已保存", kind="success")

    def _delete_example(self, example_id: int) -> None:
        self.storage.delete_example(example_id)
        self.refresh_list()
        self.toast.show_message("已删除例句", kind="neutral")

    def _analyze_new_example(self) -> None:
        sent = self.d_new_ex_sent.toPlainText().strip()
        if not sent or self._selected_word_id is None:
            return
        entry = self.storage.get_word(self._selected_word_id)
        word = entry.word if entry else ""
        self.d_trans_ex_btn.setEnabled(False)
        self.d_trans_ex_btn.setText("解析中…")

        def _worker() -> None:
            tran, cm, notice = self.translator.analyze_word_in_sentence(word, sent)
            self._ex_analyzed.emit(tran, cm, notice)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_new_example_analyzed(self, tran: str, ctx: str, _notice: str) -> None:
        self.d_trans_ex_btn.setEnabled(True)
        self.d_trans_ex_btn.setText("译句 + AI 句中义")
        if tran:
            self.d_new_ex_tran.setPlainText(tran)
        if ctx:
            self.d_new_ex_ctx.setText(ctx)
        if ctx:
            self.toast.show_message("已生成例句翻译与 AI 句中释义", kind="success")

    def _analyze_existing_example(self, example_id: int, word: str, sentence: str) -> None:
        self.toast.show_message("正在请求 AI 生成句中释义…", kind="neutral", duration_ms=1800)

        def _worker() -> None:
            tran, cm, _notice = self.translator.analyze_word_in_sentence(word, sentence)
            self._existing_ex_analyzed.emit(example_id, tran, cm)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_existing_example_analyzed(self, example_id: int, tran: str, ctx: str) -> None:
        if tran or ctx:
            self.storage.update_example_context(
                example_id,
                translation=tran if tran else None,
                context_meaning=ctx if ctx else None,
            )
            self.refresh_list()
            self.toast.show_message("已补全 AI 句中释义", kind="success")
        else:
            self.toast.show_message("请先在设置中配置并连接 AI 模型", kind="warn")

    def _play_selected(self, accent: str) -> None:
        if self._selected_word_id is None:
            return
        entry = self.storage.get_word(self._selected_word_id)
        if entry:
            self.audio.play(entry.word, accent=accent)

    def _on_search_enter(self) -> None:
        word = self.search_input.text().strip()
        if word:
            self.quick_lookup_requested.emit(word)

    def _open_flashcards(self) -> None:
        all_words = self.storage.list_words()
        if not all_words:
            msg = (
                "Your vocabulary book is empty. Add words first to review."
                if self.config.ui_lang == "en"
                else "单词本暂无词条，请先划词收藏后再抽卡复习"
            )
            self.toast.show_message(msg, kind="warn")
            return
        dlg = FlashcardReviewDialog(all_words, self.config, self.storage, self.audio, self)
        dlg.vocab_changed.connect(self.refresh_list)
        dlg.exec()

    def _export(self, fmt: str) -> None:
        words = self._words or self.storage.list_words()
        if not words:
            self.toast.show_message("单词本为空，暂无可导出内容", kind="warn")
            return

        if fmt == "csv":
            path, _ = QFileDialog.getSaveFileName(self, "导出 CSV", "LumenWord_vocab.csv", "CSV (*.csv)")
            if path:
                self.storage.export_csv(Path(path), words)
                self.toast.show_message(f"已导出 {len(words)} 个单词为 CSV", kind="success")
        elif fmt == "anki":
            path, _ = QFileDialog.getSaveFileName(self, "导出 Anki 牌组", "LumenWord_anki.tsv", "Anki TSV (*.tsv *.txt)")
            if path:
                self.storage.export_anki_tsv(Path(path), words)
                self.toast.show_message(f"已导出 {len(words)} 张 Anki 卡片（导入时勾选允许 HTML）", kind="success", duration_ms=3400)
        elif fmt == "md":
            path, _ = QFileDialog.getSaveFileName(self, "导出 Markdown", "LumenWord_vocab.md", "Markdown (*.md)")
            if path:
                self.storage.export_markdown(Path(path), words)
                self.toast.show_message(f"已导出 {len(words)} 个单词为 Markdown", kind="success")
