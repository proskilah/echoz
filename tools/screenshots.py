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
from echoz.i18n import set_language, tr  # noqa: E402
from echoz.ui import theme  # noqa: E402
from echoz.ui.main_window import MainWindow, apply_theme  # noqa: E402
from echoz.ui.osd import OsdView, OsdWindow  # noqa: E402
from echoz.ui.tray import render_tray_pixmap  # noqa: E402


def pump(app, sec):
    end = time.monotonic() + sec
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def _demo_cover() -> bytes:
    from PySide6.QtCore import QBuffer, QIODevice, QPointF
    from PySide6.QtGui import QLinearGradient
    img = QImage(120, 120, QImage.Format.Format_ARGB32)
    p = QPainter(img)
    g = QLinearGradient(QPointF(0, 0), QPointF(120, 120))
    g.setColorAt(0, QColor("#b91c1c"))
    g.setColorAt(1, QColor("#111827"))
    p.fillRect(img.rect(), g)
    p.end()
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def main(out: Path, theme_name="dark"):
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    s = Settings().load()
    s.data["theme"] = theme_name
    s.data["language"] = os.environ.get("ECHOZ_LANG", "es")
    s.pin_app("spotify", "Spotify")["hotkey"] = "S"
    s.pin_app("discord", "Discord")["hotkey"] = "D"
    s.pin_app("valorant", "VALORANT")
    s.data["hotkeys"].update({"focus": "Delete", "media_next": "Ctrl+Right", "media_prev": "Ctrl+Left",
                              "media_play_pause": "Ctrl+Down"})
    s.data["ducking"]["enabled"] = True
    s.data["hotkeys"]["mic_mute"] = "Ctrl+M"
    en = os.environ.get("ECHOZ_LANG", "es") == "en"
    s.data["scenes"] = [
        {"id": "match", "name": "Match" if en else "Partida", "hotkey": "F9",
         "volumes": {"valorant": {"volume": 1.0, "muted": False}, "discord": {"volume": 0.8, "muted": False},
                     "spotify": {"volume": 0.15, "muted": False}}},
        {"id": "music", "name": "Music" if en else "Música", "hotkey": "F10",
         "volumes": {"spotify": {"volume": 0.7, "muted": False}, "discord": {"volume": 0.5, "muted": False},
                     "chrome": {"volume": 0.0, "muted": True}}},
        {"id": "stream", "name": "Stream", "hotkey": "F11",
         "volumes": {"valorant": {"volume": 0.6, "muted": False}, "spotify": {"volume": 0.25, "muted": False},
                     "discord": {"volume": 0.9, "muted": False}, "obs64": {"volume": 1.0, "muted": False}}},
    ]
    s.data["auto_enable"] = {"enabled": True, "apps": ["valorant", "cs2"]}
    s.save()
    set_language(s["language"])
    apply_theme(app, s)
    backend = FakeAudioBackend()
    c = Controller(s, AudioService(lambda: backend), HotkeyService(), MediaService())
    from echoz.core.audio import AppAudio
    now = time.time()
    c.history.observe([AppAudio("cs2", "Counter-Strike 2"), AppAudio("obs64", "OBS Studio")], now=now - 86400 * 3)
    c.history.observe([AppAudio("steam", "Steam")], now=now - 86400)
    osd = OsdWindow(s)
    w = MainWindow(c, osd, app.quit)
    w.tray = None
    c.start()
    c.set_enabled(True, notify=False)
    c.select_app("spotify", notify=False)
    w.resize(1180, 820)
    w.show()
    pump(app, 2.6)
    c.apply_scene("match", notify=False)
    pump(app, 0.4)
    for page in ("mixer", "scenes", "hotkeys", "ducking", "osd", "settings"):
        w.go(page)
        pump(app, 1.2)
        w.grab().save(str(out / f"{theme_name}_{page}.png"))
    w.go("mixer")
    w.pages["mixer"].hist_toggle.setChecked(True)
    pump(app, 0.6)
    sc = w.stack.currentWidget()
    sc.verticalScrollBar().setValue(sc.verticalScrollBar().maximum())
    pump(app, 0.3)
    w.grab().save(str(out / f"{theme_name}_mixer_history.png"))
    w.go("osd")
    sc = w.stack.currentWidget()
    sc.verticalScrollBar().setValue(sc.verticalScrollBar().maximum())
    pump(app, 0.3)
    w.grab().save(str(out / f"{theme_name}_osd_bottom.png"))
    from echoz.ui.icon_picker import IconPicker
    dlg = IconPicker("cs2", "Counter-Strike 2", w)
    dlg.resize(600, 520)
    dlg.show()
    pump(app, 0.5)
    dlg.grab().save(str(out / f"{theme_name}_icon_picker.png"))
    dlg.close()

    # OSD y bandeja
    pal = theme.current()
    samples = [
        {"kind": "volume", "app": "spotify", "name": "Spotify", "volume": 0.45, "muted": False},
        {"kind": "volume", "app": "discord", "name": "Discord", "volume": 0.8, "muted": True},
        {"kind": "volume", "app": "obs64", "name": "OBS", "volume": None},
        {"kind": "state", "on": True, "text": tr("osd.enabled"), "app": "spotify", "detail": "Spotify"},
        {"kind": "state", "on": False, "text": tr("osd.disabled")},
        {"kind": "track", "app": "spotify", "title": "Blinding Lights", "artist": "The Weeknd", "cover": _demo_cover()},
        {"kind": "playback", "app": "spotify", "playing": True, "title": "Blinding Lights", "artist": "The Weeknd", "cover": _demo_cover()},
        {"kind": "playback", "app": "spotify", "playing": False, "title": "Blinding Lights", "artist": "The Weeknd"},
        {"kind": "mic", "muted": True, "text": tr("osd.mic_off")},
        {"kind": "scene", "text": "Match" if en else "Partida", "detail": tr("osd.scene_detail", n=3)},
    ]
    img = QImage(1120, 40 + 88 * ((len(samples) + 1) // 2) + 80, QImage.Format.Format_ARGB32)
    img.fill(QColor("#3a3f4b"))
    p = QPainter(img)
    for i, d in enumerate(samples):
        v = OsdView(d)
        x, y = 20 + (i % 2) * 360, 20 + (i // 2) * 88
        from PySide6.QtGui import QRegion
        from PySide6.QtWidgets import QWidget
        v.render(p, QPoint(x, y), QRegion(), QWidget.RenderFlag.DrawChildren)
    y0 = 30 + 88 * ((len(samples) + 1) // 2)
    x = 20
    for st in [dict(enabled=False, app=None), dict(enabled=True, app=None),
               dict(enabled=True, app="spotify", volume=0.45), dict(enabled=True, app="discord", volume=0.8, muted=True),
               dict(enabled=True, app="spotify", volume=0.7, focus=True),
               dict(enabled=True, app="spotify", volume=0.45, mic_muted=True)]:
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
