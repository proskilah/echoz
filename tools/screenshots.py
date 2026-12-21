"""Genera capturas de la interfaz con audio simulado (sirve fuera de Windows).

Uso:  python tools/screenshots.py salida/
"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ECHOZ_DATA_DIR"] = tempfile.mkdtemp(prefix="echoz-shots-")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from echoz.config import Settings  # noqa: E402
from echoz.core.audio import FakeAudioBackend  # noqa: E402
from echoz.core.audio_service import AudioService  # noqa: E402
from echoz.core.controller import Controller  # noqa: E402
from echoz.core.hotkeys import HotkeyService  # noqa: E402
from echoz.core.media import MediaService  # noqa: E402
from echoz.i18n import set_language  # noqa: E402
from echoz.ui import theme  # noqa: E402
from echoz.ui.main_window import MainWindow, apply_theme  # noqa: E402
from echoz.ui.osd import OsdView, OsdWindow  # noqa: E402
from echoz.ui.tray import render_tray_pixmap  # noqa: E402


def pump(app, sec):
    end = time.monotonic() + sec
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def main(out: Path, theme_name="dark"):
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    s = Settings().load()
    s.data["theme"] = theme_name
    s.pin_app("spotify", "Spotify")["hotkey"] = "S"
    s.pin_app("discord", "Discord")["hotkey"] = "D"
    s.pin_app("valorant", "VALORANT")
    s.data["hotkeys"].update({"focus": "Delete", "media_next": "Ctrl+Right", "media_prev": "Ctrl+Left",
                              "media_play_pause": "Ctrl+Down"})
    s.data["ducking"]["enabled"] = True
    s.save()
    set_language(s["language"])
    apply_theme(app, s)
    backend = FakeAudioBackend()
    c = Controller(s, AudioService(lambda: backend), HotkeyService(), MediaService())
    osd = OsdWindow(s)
    w = MainWindow(c, osd, app.quit)
    w.tray = None
    c.start()
    c.set_enabled(True, notify=False)
    c.select_app("spotify", notify=False)
    w.resize(1180, 820)
    w.show()
    pump(app, 2.6)
    for page in ("mixer", "hotkeys", "ducking", "osd", "settings"):
        w.go(page)
        pump(app, 1.2)
        w.grab().save(str(out / f"{theme_name}_{page}.png"))

    # OSD y bandeja
    pal = theme.current()
    samples = [
        {"kind": "volume", "app": "spotify", "name": "Spotify", "volume": 0.45, "muted": False},
        {"kind": "volume", "app": "discord", "name": "Discord", "volume": 0.8, "muted": True},
        {"kind": "volume", "app": "obs64", "name": "OBS", "volume": None},
        {"kind": "state", "on": True, "text": "Control activado", "app": "spotify", "detail": "Spotify"},
        {"kind": "state", "on": False, "text": "Control en pausa"},
        {"kind": "track", "app": "spotify", "title": "Blinding Lights", "artist": "The Weeknd"},
    ]
    img = QImage(760, 40 + 90 * len(samples) // 2 + 120, QImage.Format.Format_ARGB32)
    img.fill(QColor("#3a3f4b"))
    p = QPainter(img)
    for i, d in enumerate(samples):
        v = OsdView(d)
        x, y = 20 + (i % 2) * 360, 20 + (i // 2) * 88
        v.render(p, QPoint(x, y))
    y0 = 40 + 88 * 3
    x = 20
    for st in [dict(enabled=False, app=None), dict(enabled=True, app=None),
               dict(enabled=True, app="spotify", volume=0.45), dict(enabled=True, app="discord", volume=0.8, muted=True),
               dict(enabled=True, app="spotify", volume=0.7, focus=True)]:
        for size in (16, 24, 32, 48):
            px = render_tray_pixmap(size, name="", accent=pal.accent, **st)
            p.drawPixmap(x, y0 + (48 - size), px)
            x += size + 10
        x += 18
    p.end()
    img.save(str(out / f"{theme_name}_osd_tray.png"))
    c.shutdown()


if __name__ == "__main__":
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "shots")
    main(target, sys.argv[2] if len(sys.argv) > 2 else "dark")
