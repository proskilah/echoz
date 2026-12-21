"""Comprueba que toda la interfaz se construye y responde con audio simulado."""
import time

from PySide6.QtWidgets import QApplication

from echoz.config import Settings
from echoz.core.audio import FakeAudioBackend
from echoz.core.audio_service import AudioService
from echoz.core.controller import Controller
from echoz.core.hotkeys import HotkeyService
from echoz.core.media import MediaService
from echoz.ui.main_window import PAGES, MainWindow, apply_theme
from echoz.ui.osd import OsdWindow
from echoz.ui.tray import Tray, render_tray_pixmap


def pump(app, sec):
    end = time.monotonic() + sec
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def test_ui_builds_and_reacts(tmp_path, monkeypatch):
    monkeypatch.setenv("ECHOZ_DATA_DIR", str(tmp_path))
    app = QApplication.instance() or QApplication([])
    s = Settings(tmp_path / "s.json", tmp_path / "n.json").load()
    apply_theme(app, s)
    backend = FakeAudioBackend()
    c = Controller(s, AudioService(lambda: backend), HotkeyService(), MediaService())
    osd = OsdWindow(s)
    c.osd.connect(osd.show_data)
    w = MainWindow(c, osd, app.quit)
    w.tray = Tray(c, w.bring_to_front, app.quit)
    c.start()
    w.show()
    pump(app, 2.4)
    assert "spotify" in w.pages["mixer"].cards
    for key, _ in PAGES:
        w.go(key)
        pump(app, 0.1)
    c.set_enabled(True)
    c.select_app("spotify")
    pump(app, 0.3)
    assert osd.isVisible()
    assert "Spotify" in w.tray.toolTip()
    # Cambio de idioma y tema: la ventana se reconstruye sin errores
    c.update("", "language", "en")
    c.update("", "theme", "light")
    pump(app, 0.3)
    assert w.nav_buttons["mixer"].text() == "Mixer"
    for st in (dict(enabled=False, app=None), dict(enabled=True, app="spotify", volume=0.5, focus=True)):
        assert not render_tray_pixmap(16, **st).isNull()
    c.shutdown()
    w.tray.hide()
