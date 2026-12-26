"""Emil-crafted glassmorphic floating trigger icon: scale(0.92)->1.0 ease-out entry & tactile press."""

from __future__ import annotations

from PySide6.QtCore import Property, QPoint, QPropertyAnimation, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QWidget

from lumenword.i18n import tr
from lumenword.ui.motion import ease_out_curve


class FloatingTriggerIcon(QWidget):
    """Compact monochrome pill near cursor; 140ms ease-out entrance from 0.92, never from 0."""

    triggered = Signal()

    def __init__(self, hover_to_expand: bool = True, theme: str = "light", ui_lang: str = "zh") -> None:
        super().__init__(None)
        self._hover_to_expand = hover_to_expand
        self._theme = theme
        self._ui_lang = ui_lang
        self._hovered = False
        self._pressed = False
        self._scale = 1.0

        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedSize(44, 44)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tr("float_tooltip", ui_lang))

        self._auto_hide_timer = QTimer(self)
        self._auto_hide_timer.setSingleShot(True)
        self._auto_hide_timer.timeout.connect(self.hide)

        self._hover_timer = QTimer(self)
        self._hover_timer.setSingleShot(True)
        self._hover_timer.setInterval(55)
        self._hover_timer.timeout.connect(self._emit_trigger)

        self._scale_anim = QPropertyAnimation(self, b"badgeScale", self)
        self._scale_anim.setEasingCurve(ease_out_curve())

        self._opacity_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._opacity_anim.setEasingCurve(ease_out_curve())

    def get_badge_scale(self) -> float:
        return self._scale

    def set_badge_scale(self, v: float) -> None:
        self._scale = v
        self.update()

    badgeScale = Property(float, get_badge_scale, set_badge_scale)

    def set_preferences(self, hover_to_expand: bool, theme: str, ui_lang: str | None = None) -> None:
        self._hover_to_expand = hover_to_expand
        self._theme = theme
        if ui_lang is not None:
            self._ui_lang = ui_lang
            self.setToolTip(tr("float_tooltip", ui_lang))
        self.update()

    def show_near(self, x: int, y: int) -> None:
        screen = QApplication.screenAt(QPoint(x, y)) or QApplication.primaryScreen()
        geo = screen.availableGeometry()
        px = min(max(geo.left() + 6, x + 12), geo.right() - self.width() - 6)
        py = min(max(geo.top() + 6, y + 12), geo.bottom() - self.height() - 6)
        self.move(px, py)
        self._hovered = False
        self._pressed = False
        self._hover_timer.stop()

        # Subtle origin entrance from scale(0.92) + opacity(0) in 140ms strong ease-out
        self._scale_anim.stop()
        self._opacity_anim.stop()
        self._scale = 0.92
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()

        self._scale_anim.setDuration(100)
        self._scale_anim.setStartValue(0.92)
        self._scale_anim.setEndValue(1.0)
        self._scale_anim.start()

        self._opacity_anim.setDuration(100)
        self._opacity_anim.setStartValue(0.0)
        self._opacity_anim.setEndValue(1.0)
        self._opacity_anim.start()

        self._auto_hide_timer.start(5500)

    def contains_global_point(self, x: int, y: int) -> bool:
        return self.isVisible() and self.frameGeometry().contains(x, y)

    def _emit_trigger(self) -> None:
        if self.isVisible():
            self._auto_hide_timer.stop()
            self.hide()
            self.triggered.emit()

    def enterEvent(self, event) -> None:  # type: ignore[override]
        self._hovered = True
        self._auto_hide_timer.stop()
        self.update()
        if self._hover_to_expand:
            self._hover_timer.start()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        self._hovered = False
        self._pressed = False
        self._hover_timer.stop()
        self.update()
        self._auto_hide_timer.start(3500)
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self._scale = 0.95
            self.update()
            self._hover_timer.stop()
            self._emit_trigger()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        self._pressed = False
        self._scale = 1.0
        self.update()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        cx = self.width() / 2.0
        cy = self.height() / 2.0
        painter.translate(cx, cy)
        painter.scale(self._scale, self._scale)
        painter.translate(-cx, -cy)

        rect = QRectF(6, 5, 32, 32)

        # Layered subtle ambient shadow (no crude heavy halo)
        shadow_path = QPainterPath()
        shadow_path.addRoundedRect(rect.translated(0, 2.0), 10, 10)
        painter.fillPath(shadow_path, QColor(9, 9, 11, 28 if self._theme == "light" else 90))

        bg_path = QPainterPath()
        bg_path.addRoundedRect(rect, 10, 10)

        dark = self._theme == "dark"
        if self._hovered:
            bg = QColor("#0A84FF") if dark else QColor("#007AFF")
            border_color = QColor(255, 255, 255, 65)
            fg_color = QColor("#FFFFFF")
        else:
            bg = QColor(30, 30, 34, 242) if dark else QColor(255, 255, 255, 248)
            border_color = QColor(255, 255, 255, 38) if dark else QColor(60, 60, 67, 36)
            fg_color = QColor("#F5F5F7") if dark else QColor("#1D1D1F")

        painter.fillPath(bg_path, bg)
        painter.setPen(QPen(border_color, 1.0))
        painter.drawPath(bg_path)

        painter.setPen(fg_color)
        font = QFont(self.font())
        font.setPixelSize(14)
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(rect.adjusted(-1.5, 0, 0, 0), Qt.AlignmentFlag.AlignCenter, "L")

        # Quiet Apple Blue dot (turns white when hovered on blue)
        dot_color = QColor("#FFFFFF") if self._hovered else (QColor("#0A84FF") if dark else QColor("#007AFF"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(dot_color)
        painter.drawEllipse(QRectF(rect.right() - 9.5, rect.top() + 6.5, 4.0, 4.0))
