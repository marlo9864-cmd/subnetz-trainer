"""Erzeugt das App-Icon (assets/icon.png + assets/icon.ico mit mehreren Größen).

Aufruf:  python tools/make_icon.py
"""
from __future__ import annotations

import os
import struct
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen  # noqa: E402

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


def render(size: int) -> QImage:
    img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 256.0

    # Hintergrund: abgerundetes Quadrat mit Violett-Verlauf
    grad = QLinearGradient(QPointF(0, 0), QPointF(size, size))
    grad.setColorAt(0.0, QColor("#8F73FF"))
    grad.setColorAt(1.0, QColor("#5B3FE0"))
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, size, size), 58 * s, 58 * s)
    p.fillPath(path, grad)

    # Drei Knoten + Verbindungen (Netz-Symbol)
    pen = QPen(QColor("#FFFFFF"), max(1.0, 16 * s), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    top = QRectF(96 * s, 44 * s, 64 * s, 52 * s)
    left = QRectF(36 * s, 160 * s, 64 * s, 52 * s)
    right = QRectF(156 * s, 160 * s, 64 * s, 52 * s)
    p.drawLine(QPointF(128 * s, 96 * s), QPointF(128 * s, 128 * s))
    p.drawLine(QPointF(68 * s, 128 * s), QPointF(188 * s, 128 * s))
    p.drawLine(QPointF(68 * s, 128 * s), QPointF(68 * s, 160 * s))
    p.drawLine(QPointF(188 * s, 128 * s), QPointF(188 * s, 160 * s))
    p.setBrush(QColor("#FFFFFF"))
    p.setPen(Qt.PenStyle.NoPen)
    for r in (top, left, right):
        rp = QPainterPath()
        rp.addRoundedRect(r, 12 * s, 12 * s)
        p.fillPath(rp, QColor("#FFFFFF"))
    # kleine "Bits" in den Knoten
    p.setPen(QPen(QColor("#6A4CF5"), max(1.0, 6 * s), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    if size >= 48:
        for r in (top, left, right):
            y = r.center().y()
            for k, x in enumerate((r.left() + 16 * s, r.center().x(), r.right() - 16 * s)):
                if k % 2 == 0:
                    p.drawLine(QPointF(x, y - 10 * s), QPointF(x, y + 10 * s))
                else:
                    p.drawEllipse(QPointF(x, y), 5 * s, 5 * s)
    p.end()
    return img


def png_bytes(img: QImage) -> bytes:
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def write_ico(path: str, images: list[QImage]) -> None:
    """Schreibt eine .ico mit PNG-komprimierten Einträgen (Windows Vista+)."""
    entries = [(img.width(), png_bytes(img)) for img in images]
    header = struct.pack("<HHH", 0, 1, len(entries))
    offset = 6 + 16 * len(entries)
    directory = b""
    data = b""
    for size, blob in entries:
        w = h = 0 if size >= 256 else size
        directory += struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
        data += blob
    with open(path, "wb") as fh:
        fh.write(header + directory + data)


def main() -> None:
    QGuiApplication(sys.argv)
    os.makedirs(ASSETS, exist_ok=True)
    sizes = [16, 24, 32, 48, 64, 128, 256]
    images = [render(s) for s in sizes]
    images[-1].save(os.path.join(ASSETS, "icon.png"))
    write_ico(os.path.join(ASSETS, "icon.ico"), images)
    print("Icon geschrieben:", os.path.join(ASSETS, "icon.ico"))


if __name__ == "__main__":
    main()
