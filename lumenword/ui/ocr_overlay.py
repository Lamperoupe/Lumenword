"""Frameless Apple-style fullscreen rubber-band snip overlay for Screenshot OCR Lookup."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

from lumenword.i18n import tr


class OcrSnipOverlay(QWidget):
    """Fullscreen translucent dim overlay allowing drag-to-crop OCR selection."""

    region_captured = Signal(object, int, int)  # (cropped_pixmap, global_x, global_y)
    cancelled = Signal()

    def __init__(self, ui_lang: str = "zh", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ui_lang = ui_lang
        self._origin: QPoint | None = None
        self._current: QPoint | None = None
        self._screen_geo = QRect()
        self._bg_pixmap = QPixmap()
        self._dpr = 1.0

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)

    def start_capture(self) -> None:
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        if screen is None:
            self.cancelled.emit()
            return
        self._screen_geo = screen.geometry()
        self._dpr = float(screen.devicePixelRatio() or 1.0)
        self._bg_pixmap = screen.grabWindow(0)
        self._origin = None
        self._current = None
        self.setGeometry(self._screen_geo)
        self.show()
        self.raise_()
        self.activateWindow()

    def _selection_rect(self) -> QRect:
        if self._origin is None or self._current is None:
            return QRect()
        return QRect(self._origin, self._current).normalized()

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            self.cancelled.emit()
            return
        super().keyPressEvent(event)

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.RightButton:
            self.hide()
            self.cancelled.emit()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._origin = event.position().toPoint()
            self._current = self._origin
            self.update()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[override]
        if self._origin is not None:
            self._current = event.position().toPoint()
            self.update()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton and self._origin is not None:
            self._current = event.position().toPoint()
            sel = self._selection_rect()
            self.hide()
            if sel.width() >= 8 and sel.height() >= 8 and not self._bg_pixmap.isNull():
                dpr = self._bg_pixmap.devicePixelRatio() or self._dpr
                crop_rect = QRect(
                    int(round(sel.x() * dpr)),
                    int(round(sel.y() * dpr)),
                    int(round(sel.width() * dpr)),
                    int(round(sel.height() * dpr)),
                )
                cropped = self._bg_pixmap.copy(crop_rect)
                gx = self._screen_geo.left() + sel.right()
                gy = self._screen_geo.top() + sel.bottom()
                self.region_captured.emit(cropped, gx, gy)
            else:
                self.cancelled.emit()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if not self._bg_pixmap.isNull():
            painter.drawPixmap(self.rect(), self._bg_pixmap)

        sel = self._selection_rect()
        dim_color = QColor(0, 0, 0, 92)
        if sel.isValid() and sel.width() > 2 and sel.height() > 2:
            full_path = QPainterPath()
            full_path.addRect(QRectF(self.rect()))
            cut_path = QPainterPath()
            cut_path.addRect(QRectF(sel))
            painter.fillPath(full_path.subtracted(cut_path), dim_color)

            painter.setPen(QPen(QColor("#007AFF"), 2.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(sel)

            # Live dimension pill
            dim_txt = f"{sel.width()} × {sel.height()}"
            font = QFont(self.font())
            font.setPixelSize(11)
            font.setWeight(QFont.Weight.DemiBold)
            painter.setFont(font)
            fm = painter.fontMetrics()
            tw = fm.horizontalAdvance(dim_txt) + 14
            th = 22
            bx = sel.left()
            by = sel.top() - th - 6 if sel.top() > th + 10 else sel.bottom() + 6
            badge = QRectF(bx, by, tw, th)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(24, 24, 27, 215))
            painter.drawRoundedRect(badge, 6, 6)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, dim_txt)
        else:
            painter.fillRect(self.rect(), dim_color)

        # Sleek top instruction pill
        hint = tr("ocr_overlay_hint", self._ui_lang)
        font = QFont(self.font())
        font.setPixelSize(13)
        font.setWeight(QFont.Weight.Medium)
        painter.setFont(font)
        fm = painter.fontMetrics()
        pw = fm.horizontalAdvance(hint) + 32
        ph = 34
        px = (self.width() - pw) / 2.0
        pill = QRectF(px, 24, pw, ph)
        painter.setPen(QPen(QColor(255, 255, 255, 45), 1.0))
        painter.setBrush(QColor(24, 24, 27, 220))
        painter.drawRoundedRect(pill, 17, 17)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, hint)
