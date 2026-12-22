"""8.4: logo nuevo y correcciones pensando en el uso real (escribir, cerrar, nombres)."""
import json
import time

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from echoz.config import Settings
from echoz.core import keys
from echoz.core.audio import FakeAudioBackend, nice_name
from echoz.core.audio_service import AudioService
from echoz.core.controller import Controller
from echoz.core.history import AppHistory
from echoz.core.hotkeys import HotkeyEntry, HotkeyService
from echoz.core.media import MediaService

VK_RIGHT, VK_DELETE, VK_INSERT = 0x27, 0x2E, 0x2D


def test_nice_name():
    assert nice_name("Microsoft® Windows® Operating System", "TextInputHost.exe") == "TextInputHost"
    assert nice_name("Opera GX Internet Browser", "opera.exe") == "Opera GX Internet Browser"
    assert nice_name("Spotify™", "Spotify.exe") == "Spotify"
    assert nice_name(None, "cs2.exe") == "Cs2"
    assert nice_name("x" * 60, "vodka.exe") == "Vodka"


def test_history_drops_windows_components(tmp_path):
    p = tmp_path / "apps.json"
    p.write_text(json.dumps({"textinputhost": {"name": "Microsoft"}, "spotify": {"name": "Spotify"}}), encoding="utf-8")
    assert list(AppHistory(p).load().apps) == ["spotify"]


def test_known_names_for_pinned_apps(tmp_path):
    QApplication.instance() or QApplication([])
    s = Settings(tmp_path / "s.json", tmp_path / "n.json").load()
    s.pin_app("cs2", "cs2")
    c = Controller(s, AudioService(lambda: FakeAudioBackend()), HotkeyService(), MediaService())
    assert c.app_name("cs2") == "Counter-Strike 2"


def _hk(caret=False):
    hk = HotkeyService()
    hk.caret_fn = lambda: caret
    hits = []
    hk.triggered.connect(lambda a, r: hits.append(a))
    hk.set_table({keys.Binding(VK_RIGHT, 0): HotkeyEntry("media_next", False),
                  keys.Binding(VK_DELETE, 0): HotkeyEntry("focus", False),
                  keys.Binding(VK_INSERT, 0): HotkeyEntry("toggle", False),
                  keys.Binding(VK_RIGHT, keys.MOD_CTRL): HotkeyEntry("media_prev", True)})
    return hk, hits


def press(hk, vk, mods=0):
    b = hk.process_key(vk, True, mods)
    hk.process_key(vk, False, 0)
    return b


def test_editing_keys_belong_to_text_field():
    QApplication.instance() or QApplication([])
    hk, hits = _hk(caret=True)                # escribiendo en Discord / un chat
    press(hk, VK_RIGHT); press(hk, VK_DELETE)
    assert hits == []                         # no salta de canción ni activa el focus
    press(hk, VK_INSERT)                      # activar/pausar siempre funciona
    assert press(hk, VK_RIGHT, keys.MOD_CTRL) is True     # con Ctrl sigue siendo atajo
    assert hits == ["toggle", "media_prev"]


def test_editing_keys_after_typing_without_caret():
    QApplication.instance() or QApplication([])
    hk, hits = _hk(caret=False)
    for ch in "HOLA":
        press(hk, ord(ch))
    press(hk, VK_RIGHT)
    assert hits == []                         # acaba de escribir: la flecha es para el texto
    hk.typing = type(hk.typing)()             # sin escribir (jugando): la flecha es el atajo
    press(hk, VK_RIGHT)
    assert hits == ["media_next"]
    hk.typing_guard = False                   # opción desactivada
    hk.caret_fn = lambda: True
    press(hk, VK_DELETE)
    assert hits == ["media_next", "focus"]


def test_typing_guard_follows_setting(tmp_path):
    QApplication.instance() or QApplication([])
    s = Settings(tmp_path / "s.json", tmp_path / "n.json").load()
    hk = HotkeyService()
    c = Controller(s, AudioService(lambda: FakeAudioBackend()), hk, MediaService())
    c.rebuild_hotkeys()
    assert hk.typing_guard is True
    c.update("osd", "hide_while_typing", False)
    assert hk.typing_guard is False


def test_media_service_stops_cleanly():
    m = MediaService()
    m.start()
    m.watch(True, "spotify")
    time.sleep(0.1)
    m.stop()
    assert m._loop is None and m._thread is None
    m.stop()                                  # dos veces no falla


def test_new_logo_renders_all_sizes():
    QApplication.instance() or QApplication([])
    from echoz.ui.icons import logo_pixmap
    for size in (16, 24, 32, 64, 256):
        img = logo_pixmap(size, 1.0).toImage()
        assert img.pixelColor(size // 2, size // 2).alpha() > 0
        mono = logo_pixmap(size, 1.0, mono=QColor("#5B5B6B"), wave_alpha=0.75).toImage()
        corner = mono.pixelColor(size // 2, 1)
        assert corner.alpha() > 0


# -- 8.4.1: el estado de escritura se mantiene hasta parar ------------------------------------
def _type(t, text, start, gap=0.2):
    from echoz.core.typing_detect import TypingDetector
    assert isinstance(t, TypingDetector)
    started = 0
    for i, ch in enumerate(text):
        now = start + i * gap
        started += bool(t.key(ord(ch), True, 0, now))
        t.key(ord(ch), False, 0, now + 0.05)
    return start + (len(text) - 1) * gap, started


def test_typing_state_is_not_intermittent():
    from echoz.core.typing_detect import TypingDetector
    t = TypingDetector()
    end, started = _type(t, "HOLA", 100.0)
    assert started == 1
    # Sigue escribiendo despacio y con letras "de juego" por medio: ni un hueco
    now = end
    for ch in "TE ESPERO DESDE LAS SEIS EN CASA":
        now += 0.45
        assert t.is_typing(now), ch
        assert t.key(ord(ch), True, 0, now) is False
        t.key(ord(ch), False, 0, now + 0.05)
    assert t.is_typing(now + 0.5)
    assert not t.is_typing(now + 4)                    # ha parado
    # Vuelve a escribir tras una pausa: se detecta con dos teclas
    _type(t, "YO", now + 5)
    assert t.is_typing(now + 5.3)


def test_typing_ends_when_back_to_the_game():
    from echoz.core.typing_detect import TypingDetector
    t = TypingDetector()
    end, _ = _type(t, "HOLA", 100.0)
    end, _ = _type(t, "WASD" * 8, end + 0.3)   # más de 6 s moviéndose
    assert not t.is_typing(end)
    t2 = TypingDetector()
    end, _ = _type(t2, "HOLA", 100.0)
    t2.key(0x1B, True, 0, end + 0.1)                       # Escape cierra el chat
    assert not t2.is_typing(end + 0.2)


def _pump(sec):
    end = time.monotonic() + sec
    while time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.005)


def test_no_bar_at_all_while_typing(tmp_path):
    from echoz.ui.osd import OsdWindow
    QApplication.instance() or QApplication([])
    s = Settings(tmp_path / "s.json", tmp_path / "n.json").load()
    s.pin_app("spotify", "Spotify")["hotkey"] = "S"
    s.pin_app("discord", "Discord")["hotkey"] = "D"
    s.data["suppress_keys"] = False
    hk = HotkeyService()
    hk.caret_fn = lambda: False
    c = Controller(s, AudioService(lambda: FakeAudioBackend()), hk, MediaService())
    osd = OsdWindow(s)
    bars = []
    c.osd.connect(lambda d: bars.append(d) if d["kind"] == "volume" else None)
    c.osd.connect(osd.show_data)
    c.osd_hide_volume.connect(osd.hide_volume)
    c.start()
    c.set_enabled(True, notify=False)
    _pump(0.3)
    try:
        for ch in "SI DESDE LUEGO SI ESTAS DESPIERTO":     # empieza por S y está lleno de S y D
            press(hk, ord(ch))
            _pump(0.09)
        press(hk, keys.VK_VOLUME_UP)
        _pump(0.3)
        assert bars == []
        assert c.selected in ("spotify", "discord")        # las apps sí cambian
        # Barra ya visible al empezar a escribir: se quita
        _pump(2.8)
        press(hk, keys.VK_VOLUME_UP)
        _pump(0.2)
        assert len(bars) == 1 and osd.isVisible()
        for ch in "HOLI":
            press(hk, ord(ch))
        _pump(0.5)
        assert not osd.isVisible()
    finally:
        c.shutdown()


def test_switching_apps_quickly_is_not_a_word():
    from echoz.core.typing_detect import TypingDetector
    apps = {ord("O"), ord("S")}
    t = TypingDetector()
    t.key(ord("O"), True, 0, 100.0)
    t.key(ord("S"), True, 0, 100.3)
    assert not t.looks_like_word(100.31, apps)             # Opera y luego Spotify
    t = TypingDetector()
    for i, ch in enumerate("WAD"):                         # moviéndose
        t.key(ord(ch), True, 0, 100 + i * 0.1)
    assert not t.looks_like_word(100.15, apps)
    t = TypingDetector()
    t.key(ord("E"), True, 0, 100.0)
    t.key(ord("S"), True, 0, 100.1)
    assert t.looks_like_word(100.11, apps)                 # «es»
