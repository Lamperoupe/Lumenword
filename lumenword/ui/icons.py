"""Crisp Lucide-inspired 1.6px vector icon library rendered cleanly at high DPI."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def draw_icon(name: str, color: str = "#18181B", size: int = 16) -> QIcon:
    """Render a crisp 2x supersampled minimalist vector icon."""
    dpr = 2
    px = size * dpr
    pm = QPixmap(px, px)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 1.55, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    s = size / 24.0
    p.scale(s, s)

    if name == "sparkles":
        path = QPainterPath()
        path.moveTo(12, 3)
        path.quadTo(12.5, 11.5, 21, 12)
        path.quadTo(12.5, 12.5, 12, 21)
        path.quadTo(11.5, 12.5, 3, 12)
        path.quadTo(11.5, 11.5, 12, 3)
        p.drawPath(path)
        p.drawLine(QPointF(18.5, 4), QPointF(18.5, 7))
        p.drawLine(QPointF(17, 5.5), QPointF(20, 5.5))
    elif name == "pin":
        p.drawLine(QPointF(12, 17), QPointF(12, 22))
        path = QPainterPath()
        path.moveTo(5, 17)
        path.lineTo(19, 17)
        path.lineTo(17, 13)
        path.lineTo(16, 6)
        path.lineTo(18, 4)
        path.lineTo(6, 4)
        path.lineTo(8, 6)
        path.lineTo(7, 13)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "book":
        p.drawRoundedRect(QRectF(4, 3.5, 16, 17), 2.2, 2.2)
        p.drawLine(QPointF(8.5, 3.5), QPointF(8.5, 20.5))
        p.drawLine(QPointF(11.5, 8.5), QPointF(16.5, 8.5))
        p.drawLine(QPointF(11.5, 12.5), QPointF(15, 12.5))
    elif name == "close":
        p.drawLine(QPointF(6.5, 6.5), QPointF(17.5, 17.5))
        p.drawLine(QPointF(17.5, 6.5), QPointF(6.5, 17.5))
    elif name == "volume":
        path = QPainterPath()
        path.moveTo(4, 9.5)
        path.lineTo(8, 9.5)
        path.lineTo(13, 5.5)
        path.lineTo(13, 18.5)
        path.lineTo(8, 14.5)
        path.lineTo(4, 14.5)
        path.closeSubpath()
        p.drawPath(path)
        p.drawArc(QRectF(14, 8.5, 4.5, 7), -50 * 16, 100 * 16)
        p.drawArc(QRectF(15.5, 6, 6, 12), -55 * 16, 110 * 16)
    elif name == "eye":
        path = QPainterPath()
        path.moveTo(2.5, 12)
        path.quadTo(12, 4.5, 21.5, 12)
        path.quadTo(12, 19.5, 2.5, 12)
        p.drawPath(path)
        p.drawEllipse(QPointF(12, 12), 2.8, 2.8)
    elif name == "layers":
        p.drawPolygon([QPointF(12, 4), QPointF(21, 8.5), QPointF(12, 13), QPointF(3, 8.5)])
        p.drawPolyline([QPointF(3, 13), QPointF(12, 17.5), QPointF(21, 13)])
        p.drawPolyline([QPointF(3, 17), QPointF(12, 21.5), QPointF(21, 17)])
    elif name == "download":
        p.drawLine(QPointF(12, 4), QPointF(12, 15))
        p.drawPolyline([QPointF(7.5, 11), QPointF(12, 15.5), QPointF(16.5, 11)])
        p.drawPolyline([QPointF(4, 16.5), QPointF(4, 19.5), QPointF(20, 19.5), QPointF(20, 16.5)])
    elif name == "sliders":
        for y, cx in [(6.5, 9), (12, 15.5), (17.5, 10.5)]:
            p.drawLine(QPointF(4, y), QPointF(cx - 2.4, y))
            p.drawLine(QPointF(cx + 2.4, y), QPointF(20, y))
            p.drawEllipse(QPointF(cx, y), 2.2, 2.2)
    elif name == "check":
        p.drawPolyline([QPointF(5, 12.5), QPointF(10, 17.5), QPointF(19.5, 7)])
    elif name == "trash":
        p.drawLine(QPointF(4.5, 6.5), QPointF(19.5, 6.5))
        p.drawLine(QPointF(9, 6.5), QPointF(9.5, 4))
        p.drawLine(QPointF(15, 6.5), QPointF(14.5, 4))
        p.drawLine(QPointF(9.5, 4), QPointF(14.5, 4))
        p.drawRoundedRect(QRectF(6.5, 6.5, 11, 13.5), 1.5, 1.5)
        p.drawLine(QPointF(10, 10.5), QPointF(10, 16.5))
        p.drawLine(QPointF(14, 10.5), QPointF(14, 16.5))
    elif name == "file":
        path = QPainterPath()
        path.moveTo(6, 3.5)
        path.lineTo(14, 3.5)
        path.lineTo(18.5, 8)
        path.lineTo(18.5, 20.5)
        path.lineTo(6, 20.5)
        path.closeSubpath()
        p.drawPath(path)
        p.drawPolyline([QPointF(14, 3.5), QPointF(14, 8), QPointF(18.5, 8)])
    elif name == "plus":
        p.drawLine(QPointF(12, 5.5), QPointF(12, 18.5))
        p.drawLine(QPointF(5.5, 12), QPointF(18.5, 12))
    elif name == "link":
        p.drawRoundedRect(QRectF(3.5, 8.5, 8.5, 7), 3.5, 3.5)
        p.drawRoundedRect(QRectF(12, 8.5, 8.5, 7), 3.5, 3.5)
    elif name == "search":
        p.drawEllipse(QPointF(10.5, 10.5), 6.2, 6.2)
        p.drawLine(QPointF(15.2, 15.2), QPointF(20, 20))
    elif name == "clipboard":
        p.drawRoundedRect(QRectF(5.5, 5.5, 13, 15), 2, 2)
        p.drawRoundedRect(QRectF(9, 3.5, 6, 3.5), 1.2, 1.2)
    elif name == "refresh":
        p.drawArc(QRectF(4.5, 4.5, 15, 15), 35 * 16, 290 * 16)
        p.drawPolyline([QPointF(16.5, 5.5), QPointF(19.5, 8.5), QPointF(15.5, 9.5)])
    elif name == "pause":
        p.drawLine(QPointF(9, 6), QPointF(9, 18))
        p.drawLine(QPointF(15, 6), QPointF(15, 18))
    elif name == "play":
        path = QPainterPath()
        path.moveTo(7, 5.5)
        path.lineTo(18.5, 12)
        path.lineTo(7, 18.5)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "arrow_left":
        p.drawLine(QPointF(18, 12), QPointF(6, 12))
        p.drawPolyline([QPointF(11, 7), QPointF(6, 12), QPointF(11, 17)])
    elif name == "arrow_right":
        p.drawLine(QPointF(6, 12), QPointF(18, 12))
        p.drawPolyline([QPointF(13, 7), QPointF(18, 12), QPointF(13, 17)])
    elif name == "upload":
        p.drawLine(QPointF(12, 15.5), QPointF(12, 4.5))
        p.drawPolyline([QPointF(7.5, 9), QPointF(12, 4.5), QPointF(16.5, 9)])
        p.drawPolyline([QPointF(4, 16.5), QPointF(4, 19.5), QPointF(20, 19.5), QPointF(20, 16.5)])
    elif name == "minimize":
        p.drawLine(QPointF(6, 12), QPointF(18, 12))
    elif name == "maximize":
        p.drawRoundedRect(QRectF(6, 6, 12, 12), 1.8, 1.8)
    elif name == "chevron_down":
        p.drawPolyline([QPointF(6.5, 9.5), QPointF(12, 15), QPointF(17.5, 9.5)])
    elif name == "chevron_up":
        p.drawPolyline([QPointF(6.5, 14.5), QPointF(12, 9), QPointF(17.5, 14.5)])
    elif name == "globe":
        p.drawEllipse(QRectF(4, 4, 16, 16))
        p.drawEllipse(QRectF(8.2, 4, 7.6, 16))
        p.drawLine(QPointF(4.4, 12), QPointF(19.6, 12))
    elif name == "swap":
        p.drawLine(QPointF(5, 9), QPointF(19, 9))
        p.drawPolyline([QPointF(15.5, 5.5), QPointF(19, 9), QPointF(15.5, 12.5)])
        p.drawLine(QPointF(19, 15.5), QPointF(5, 15.5))
        p.drawPolyline([QPointF(8.5, 12), QPointF(5, 15.5), QPointF(8.5, 19)])
    elif name == "copy":
        p.drawRoundedRect(QRectF(8.5, 8.5, 11.5, 11.5), 2, 2)
        path = QPainterPath()
        path.moveTo(6, 15.5)
        path.lineTo(5.5, 15.5)
        path.quadTo(4, 15.5, 4, 14)
        path.lineTo(4, 5.5)
        path.quadTo(4, 4, 5.5, 4)
        path.lineTo(14, 4)
        path.quadTo(15.5, 4, 15.5, 5.5)
        path.lineTo(15.5, 6)
        p.drawPath(path)
    elif name == "scan":
        # Four viewfinder corner brackets + center scan line
        p.drawPolyline([QPointF(4, 8.5), QPointF(4, 5.5), QPointF(5.5, 4), QPointF(8.5, 4)])
        p.drawPolyline([QPointF(15.5, 4), QPointF(18.5, 4), QPointF(20, 5.5), QPointF(20, 8.5)])
        p.drawPolyline([QPointF(4, 15.5), QPointF(4, 18.5), QPointF(5.5, 20), QPointF(8.5, 20)])
        p.drawPolyline([QPointF(15.5, 20), QPointF(18.5, 20), QPointF(20, 18.5), QPointF(20, 15.5)])
        p.drawLine(QPointF(6.5, 12), QPointF(17.5, 12))

    p.end()
    return QIcon(pm)
