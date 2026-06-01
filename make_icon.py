# -*- coding: utf-8 -*-
"""캘린더 모양 아이콘(icon.ico)을 생성한다. (한 번만 실행하면 됨)"""
import sys
import struct
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QPainter, QColor, QFont
from PySide6.QtCore import Qt, QRectF, QBuffer, QByteArray


def make_png(size):
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    s = size / 256.0
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    # 흰 카드
    p.setBrush(QColor("#ffffff"))
    p.drawRoundedRect(QRectF(28 * s, 40 * s, 200 * s, 188 * s), 28 * s, 28 * s)
    # 빨강 헤더
    p.setBrush(QColor("#e63946"))
    p.drawRoundedRect(QRectF(28 * s, 40 * s, 200 * s, 60 * s), 28 * s, 28 * s)
    p.drawRect(QRectF(28 * s, 70 * s, 200 * s, 30 * s))
    # 고리 2개
    p.setBrush(QColor("#adb5bd"))
    p.drawRoundedRect(QRectF(78 * s, 22 * s, 18 * s, 44 * s), 8 * s, 8 * s)
    p.drawRoundedRect(QRectF(160 * s, 22 * s, 18 * s, 44 * s), 8 * s, 8 * s)
    # 숫자 1
    p.setPen(QColor("#2b2d42"))
    f = QFont("Segoe UI")
    f.setPixelSize(int(96 * s))
    f.setBold(True)
    p.setFont(f)
    p.drawText(QRectF(28 * s, 96 * s, 200 * s, 132 * s), Qt.AlignCenter, "1")
    p.end()
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QBuffer.WriteOnly)
    img.save(buf, "PNG")
    buf.close()
    return bytes(ba.data())


def main():
    app = QApplication(sys.argv)
    sizes = [16, 32, 48, 64, 128, 256]
    pngs = [(sz, make_png(sz)) for sz in sizes]
    hdr = struct.pack("<HHH", 0, 1, len(pngs))
    entries = b""
    blobs = b""
    offset = 6 + 16 * len(pngs)
    for sz, data in pngs:
        w = h = 0 if sz == 256 else sz
        entries += struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
        blobs += data
    out = hdr + entries + blobs
    from pathlib import Path
    Path(__file__).resolve().parent.joinpath("icon.ico").write_bytes(out)
    print("icon.ico generated:", len(out), "bytes")


if __name__ == "__main__":
    main()
