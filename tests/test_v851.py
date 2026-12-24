"""8.5.1: tamaño de la barra."""
from PySide6.QtWidgets import QApplication

from echoz.config import Settings, sanitize
from echoz.ui.osd import BASE_W, MIN_SCALE, OsdWindow, osd_scale


def test_scale_follows_the_screen():
    assert osd_scale("small") < osd_scale("normal") < osd_scale("large") <= 1.0
    for size in ("small", "normal", "large"):
        assert osd_scale(size, 2560, 1440) == osd_scale(size)          # no crece en pantallas grandes
        assert osd_scale(size, 3440, 1440) == osd_scale(size)
        assert MIN_SCALE <= osd_scale(size, 1280, 960) <= osd_scale(size)
    assert BASE_W * osd_scale("normal", 1280, 960) / 1280 < 0.15       # antes, un 25 %


def test_window_uses_the_size_setting(tmp_path):
    QApplication.instance() or QApplication([])
    s = Settings(tmp_path / "s.json", tmp_path / "n.json").load()
    osd = OsdWindow(s)
    s.data["osd"]["size"] = "large"
    osd.show_data({"kind": "message", "text": "x"})
    geo = osd.screen().geometry()
    assert osd.width() == round(BASE_W * osd_scale("large", geo.width(), geo.height()))
    osd.hide()
    assert sanitize({"osd": {"size": "small"}})["osd"]["size"] == "small"
    assert sanitize({"osd": {"size": "enorme"}})["osd"]["size"] == "normal"
