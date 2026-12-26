"""Emil Kowalski design-engineering motion primitives, sliding segmented control,
Sonner-style toast banner, and human-friendly smart timestamps.
"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import (
    QEasingCurve,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    Qt,
    QTimer,
    Property,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsOpacityEffect, QHBoxLayout, QLabel, QPushButton, QWidget


def ease_out_curve() -> QEasingCurve:
    """Emil's strong ease-out: cubic-bezier(0.23, 1, 0.32, 1) — snappy UI entrance."""
    curve = QEasingCurve(QEasingCurve.Type.BezierSpline)
    curve.addCubicBezierSegment(QPointF(0.23, 1.0), QPointF(0.32, 1.0), QPointF(1.0, 1.0))
    return curve


def ease_in_out_curve() -> QEasingCurve:
    """Emil's strong ease-in-out: cubic-bezier(0.77, 0, 0.175, 1) — on-screen movement."""
    curve = QEasingCurve(QEasingCurve.Type.BezierSpline)
    curve.addCubicBezierSegment(QPointF(0.77, 0.0), QPointF(0.175, 1.0), QPointF(1.0, 1.0))
    return curve


def format_smart_time(iso_str: str) -> str:
    """UI Cheatsheet rule: relative time under 7 days, crisp absolute date after a week."""
    raw = (iso_str or "").strip()
    if not raw:
        return ""
    try:
        dt = datetime.strptime(raw[:19], "%Y-%m-%d %H:%M:%S")
    except Exception:
        return raw[:10]

    delta = datetime.now() - dt
    secs = int(delta.total_seconds())
    if secs < 60:
        return "刚刚"
    if secs < 3600:
        return f"{secs // 60} 分钟前"
    if secs < 86400:
        return f"{secs // 3600} 小时前"
    if delta.days < 7:
        return f"{delta.days} 天前"
    if dt.year == datetime.now().year:
        return dt.strftime("%m月%d日")
    return dt.strftime("%Y-%m-%d")


class SlidingSegmentedControl(QWidget):
    """Linear/Apple-style segmented filter bar with interruptible ease-in-out sliding indicator."""

    changed = Signal(str)

    def __init__(self, options: list[tuple[str, str]], theme: str = "light", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._options = options
        self._keys = [k for k, _ in options]
        self._labels = [lbl for _, lbl in options]
        self._index = 0
        self._hover_idx = -1
        self._theme = theme
        self._pill_x = 0.0
        self._pill_w = 0.0

        self.setFixedHeight(36)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._anim_x = QPropertyAnimation(self, b"pillX", self)
        self._anim_x.setDuration(200)
        self._anim_x.setEasingCurve(ease_in_out_curve())

        self._anim_w = QPropertyAnimation(self, b"pillW", self)
        self._anim_w.setDuration(200)
        self._anim_w.setEasingCurve(ease_in_out_curve())

    def get_pill_x(self) -> float:
        return self._pill_x

    def set_pill_x(self, val: float) -> None:
        self._pill_x = val
        self.update()

    pillX = Property(float, get_pill_x, set_pill_x)

    def get_pill_w(self) -> float:
        return self._pill_w

    def set_pill_w(self, val: float) -> None:
        self._pill_w = val
        self.update()

    pillW = Property(float, get_pill_w, set_pill_w)

    def set_theme(self, theme: str) -> None:
        self._theme = theme
        self.update()

    def set_labels(self, options: list[tuple[str, str]]) -> None:
        """Update displayed segment labels live (e.g. when switching UI language)."""
        cur_key = self._keys[self._index] if self._keys else ""
        self._options = options
        self._keys = [k for k, _ in options]
        self._labels = [lbl for _, lbl in options]
        if cur_key in self._keys:
            self._index = self._keys.index(cur_key)
        else:
            self._index = 0
        r = self._segment_rect(self._index)
        self._pill_x = r.x()
        self._pill_w = r.width()
        self.update()

    def current_key(self) -> str:
        return self._keys[self._index]

    def _segment_rect(self, idx: int) -> QRectF:
        pad = 3.5
        n = max(1, len(self._options))
        inner_w = max(1.0, self.width() - pad * 2)
        seg_w = inner_w / n
        return QRectF(pad + idx * seg_w, pad, seg_w, self.height() - pad * 2)

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        r = self._segment_rect(self._index)
        self._pill_x = r.x()
        self._pill_w = r.width()
        self.update()

    def set_current_key(self, key: str, animate: bool = True) -> None:
        if key not in self._keys:
            return
        idx = self._keys.index(key)
        if idx == self._index:
            return
        self._index = idx
        target = self._segment_rect(idx)
        if animate and self.isVisible():
            self._anim_x.stop()
            self._anim_w.stop()
            self._anim_x.setStartValue(self._pill_x)
            self._anim_x.setEndValue(target.x())
            self._anim_w.setStartValue(self._pill_w)
            self._anim_w.setEndValue(target.width())
            self._anim_x.start()
            self._anim_w.start()
        else:
            self._pill_x = target.x()
            self._pill_w = target.width()
            self.update()

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        x = event.position().x()
        new_hover = -1
        for i in range(len(self._options)):
            if self._segment_rect(i).contains(QPointF(x, self.height() / 2)):
                new_hover = i
                break
        if new_hover != self._hover_idx:
            self._hover_idx = new_hover
            self.update()

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        self._hover_idx = -1
        self.update()

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            x = event.position().x()
            for i in range(len(self._options)):
                if self._segment_rect(i).contains(QPointF(x, self.height() / 2)):
                    if i != self._index:
                        self.set_current_key(self._keys[i], animate=True)
                        self.changed.emit(self._keys[i])
                    break

    def paintEvent(self, event) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        dark = self._theme == "dark"
        track_bg = QColor(255, 255, 255, 22) if dark else QColor(118, 118, 128, 30)
        track_border = QColor(255, 255, 255, 26) if dark else QColor(60, 60, 67, 22)

        outer = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        track_path = QPainterPath()
        track_path.addRoundedRect(outer, 9, 9)
        p.fillPath(track_path, track_bg)
        p.setPen(QPen(track_border, 1.0))
        p.drawPath(track_path)

        # Sliding elevated thumb pill
        if self._pill_w <= 1:
            r = self._segment_rect(self._index)
            self._pill_x, self._pill_w = r.x(), r.width()
        thumb_rect = QRectF(self._pill_x, 3.0, self._pill_w, self.height() - 6.0)

        shadow_path = QPainterPath()
        shadow_path.addRoundedRect(thumb_rect.translated(0, 1.2), 7.0, 7.0)
        p.fillPath(shadow_path, QColor(0, 0, 0, 65 if dark else 26))

        thumb_path = QPainterPath()
        thumb_path.addRoundedRect(thumb_rect, 7.0, 7.0)
        thumb_bg = QColor(58, 58, 62, 248) if dark else QColor(255, 255, 255, 252)
        thumb_border = QColor(255, 255, 255, 32) if dark else QColor(0, 0, 0, 16)
        p.fillPath(thumb_path, thumb_bg)
        p.setPen(QPen(thumb_border, 1.0))
        p.drawPath(thumb_path)

        # Crisp Apple-contrast segment labels
        font = QFont(self.font())
        font.setPixelSize(12)
        for i, label in enumerate(self._labels):
            rect = self._segment_rect(i)
            is_active = i == self._index
            is_hover = i == self._hover_idx and not is_active
            font.setWeight(QFont.Weight.DemiBold if is_active else QFont.Weight.Medium)
            p.setFont(font)
            if is_active:
                col = QColor("#FFFFFF") if dark else QColor("#1D1D1F")
            elif is_hover:
                col = QColor("#F5F5F7") if dark else QColor("#1D1D1F")
            else:
                col = QColor("#AEAEB2") if dark else QColor("#48484A")
            p.setPen(col)
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)
        p.end()


class SonnerToast(QWidget):
    """Quiet Sonner-inspired bottom toast: 220ms ease-out enter, 170ms faster exit, interruptible."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("SonnerToast")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 9, 14, 9)
        layout.setSpacing(7)

        self._dot = QLabel("●")
        self._dot.setStyleSheet("font-size: 9px;")
        layout.addWidget(self._dot)

        self._label = QLabel("")
        self._label.setStyleSheet("font-size: 12.5px; font-weight: 500;")
        layout.addWidget(self._label)

        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity)

        self._fade_anim = QPropertyAnimation(self._opacity, b"opacity", self)
        self._pos_anim = QPropertyAnimation(self, b"pos", self)
        self._fade_anim.finished.connect(self._on_anim_finished)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._animate_out)

        self._exiting = False
        self.hide()

    def show_message(self, text: str, kind: str = "neutral", duration_ms: int = 2300) -> None:
        if kind == "success":
            self._dot.setStyleSheet("color: #10B981; font-size: 9px;")
        elif kind == "warn":
            self._dot.setStyleSheet("color: #F59E0B; font-size: 9px;")
        else:
            self._dot.setStyleSheet("color: #6366F1; font-size: 9px;")

        self._label.setText(text)
        self.adjustSize()

        pw = self.parentWidget()
        if not pw:
            return
        tx = max(12, (pw.width() - self.width()) // 2)
        ty = max(12, pw.height() - self.height() - 22)

        self._exiting = False
        self._hide_timer.stop()
        self._fade_anim.stop()
        self._pos_anim.stop()

        start_y = ty + 10 if not self.isVisible() else self.y()
        self.move(tx, start_y)
        self.show()
        self.raise_()

        self._fade_anim.setDuration(220)
        self._fade_anim.setEasingCurve(ease_out_curve())
        self._fade_anim.setStartValue(self._opacity.opacity())
        self._fade_anim.setEndValue(1.0)

        self._pos_anim.setDuration(220)
        self._pos_anim.setEasingCurve(ease_out_curve())
        self._pos_anim.setStartValue(QPoint(tx, start_y))
        self._pos_anim.setEndValue(QPoint(tx, ty))

        self._fade_anim.start()
        self._pos_anim.start()
        self._hide_timer.start(duration_ms)

    def _animate_out(self) -> None:
        self._exiting = True
        self._fade_anim.stop()
        self._pos_anim.stop()

        # Exit ~20% faster than enter (170ms vs 220ms) and leave the same direction it entered
        self._fade_anim.setDuration(170)
        self._fade_anim.setEasingCurve(ease_out_curve())
        self._fade_anim.setStartValue(self._opacity.opacity())
        self._fade_anim.setEndValue(0.0)

        self._pos_anim.setDuration(170)
        self._pos_anim.setEasingCurve(ease_out_curve())
        self._pos_anim.setStartValue(self.pos())
        self._pos_anim.setEndValue(QPoint(self.x(), self.y() + 8))

        self._fade_anim.start()
        self._pos_anim.start()

    def _on_anim_finished(self) -> None:
        if self._exiting and self._opacity.opacity() <= 0.01:
            self.hide()
