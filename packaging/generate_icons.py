"""Generate high-resolution Windows (.ico) and macOS (.png) app icons from vector artwork."""

from __future__ import annotations

import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath
from PySide6.QtWidgets import QApplication


def render_icon_image(size: int) -> QImage:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    pad = size * 0.06
    rect = QRectF(pad, pad, size - 2 * pad, size - 2 * pad)
    radius = size * 0.24

    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)

    grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    grad.setColorAt(0.0, QColor("#2C2C2E"))
    grad.setColorAt(1.0, QColor("#111113"))
    p.fillPath(path, grad)

    p.setPen(QColor("#FFFFFF"))
    font = QFont("Segoe UI", max(8, int(size * 0.48)), QFont.Weight.Bold)
    p.setFont(font)
    p.drawText(rect.adjusted(-size * 0.04, 0, 0, size * 0.02), Qt.AlignmentFlag.AlignCenter, "L")

    # Apple System Blue accent dot
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#0A84FF"))
    dot = size * 0.125
    p.drawEllipse(QRectF(size * 0.65, size * 0.21, dot, dot))
    p.end()
    return img


def image_to_png_bytes(img: QImage) -> bytes:
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba.data())


def write_ico(path: Path, sizes: list[int]) -> None:
    pngs = [image_to_png_bytes(render_icon_image(s)) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = []
    for s, data in zip(sizes, pngs):
        dim = 0 if s >= 256 else s
        entries.append(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset))
        offset += len(data)
    path.write_bytes(header + b"".join(entries) + b"".join(pngs))


def main() -> None:
    app = QApplication([])
    out_dir = Path(__file__).resolve().parent
    png_512 = render_icon_image(512)
    png_512.save(str(out_dir / "icon.png"), "PNG")
    write_ico(out_dir / "icon.ico", [16, 24, 32, 48, 64, 128, 256])
    print("Generated:", out_dir / "icon.ico", "and", out_dir / "icon.png")
    app.quit()


if __name__ == "__main__":
    main()
