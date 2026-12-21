"""Genera assets/echoz.ico y assets/echoz.png a partir del logo vectorial."""
import io
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402
from PySide6.QtCore import QBuffer, QIODevice  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from echoz.ui.icons import logo_pixmap  # noqa: E402


def to_pil(px):
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    px.toImage().save(buf, "PNG")
    return Image.open(io.BytesIO(bytes(buf.data()))).convert("RGBA")


def main():
    QGuiApplication.instance() or QGuiApplication([])
    out = ROOT / "assets"
    out.mkdir(exist_ok=True)
    sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    imgs = [to_pil(logo_pixmap(s, 1.0)) for s in sizes]
    imgs[-1].save(out / "echoz.ico", sizes=[(s, s) for s in sizes], append_images=imgs[:-1])
    to_pil(logo_pixmap(512, 1.0)).save(out / "echoz.png")
    print("ok", out / "echoz.ico")


if __name__ == "__main__":
    main()
