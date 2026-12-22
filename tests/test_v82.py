"""Novedades de 8.2: escenas, micrófono, auto-activar, copia de seguridad e idioma."""
import json
import time

import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from echoz import config
from echoz.config import Settings, sanitize
from echoz.core import keys
from echoz.core.audio import FakeAudioBackend
from echoz.core.audio_service import AudioService
from echoz.core.controller import Controller
from echoz.core.hotkeys import HotkeyService
from echoz.core.media import MediaService

VK_F9, VK_F10, VK_M = 0x78, 0x79, 0x4D


@pytest.fixture()
def ctx(tmp_path):
    app = QApplication.instance() or QApplication([])
    s = Settings(tmp_path / "s.json", tmp_path / "none.json").load()
    backend = FakeAudioBackend()
    hk = HotkeyService()
    c = Controller(s, AudioService(lambda: backend), hk, MediaService())
    osd = []
    c.osd.connect(osd.append)
    c.start()

    def pump(sec=0.3):
        end = time.monotonic() + sec
        while time.monotonic() < end:
            app.processEvents()
            time.sleep(0.01)

    pump(0.4)
    yield c, hk, backend, osd, pump
    c.shutdown()


def press(hk, vk, mods=0):
    blocked = hk.process_key(vk, True, mods)
    hk.process_key(vk, False, 0)
    return blocked


# -- configuración ----------------------------------------------------------------
def test_scenes_sanitize():
    d = sanitize({
        "hotkeys": {"toggle": "Insert"},
        "scenes": [
            {"name": "Partida", "hotkey": "F9", "volumes": {"Spotify.exe": {"volume": 1.7}, "": {}}},
            {"name": "Partida", "hotkey": "Insert", "volumes": {}},   # tecla ya usada por toggle
            {"name": "   "},                                          # sin nombre: fuera
            "basura",
        ],
        "auto_enable": {"enabled": 1, "apps": ["CS2.exe", "cs2", ""]},
    })
    a, b = d["scenes"]
    assert a["id"] == "partida" and b["id"] == "partida-2"
    assert a["volumes"] == {"spotify": {"volume": 1.0, "muted": False}}
    assert a["hotkey"] == "F9" and b["hotkey"] is None
    assert d["auto_enable"] == {"enabled": True, "apps": ["cs2"]}


def test_first_run_language_follows_windows(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "system_language", lambda: "en")
    assert Settings(tmp_path / "a.json", tmp_path / "x.json").load()["language"] == "en"
    monkeypatch.setattr(config, "system_language", lambda: "es")
    assert Settings(tmp_path / "b.json", tmp_path / "x.json").load()["language"] == "es"
    # Una configuración existente no se toca
    (tmp_path / "c.json").write_text(json.dumps({"language": "es"}), encoding="utf-8")
    monkeypatch.setattr(config, "system_language", lambda: "en")
    assert Settings(tmp_path / "c.json", tmp_path / "x.json").load()["language"] == "es"


# -- escenas ------------------------------------------------------------------------
def test_save_and_apply_scene(ctx):
    c, hk, backend, osd, pump = ctx
    sc = c.save_scene("Partida")
    assert sc["volumes"]["spotify"]["volume"] == pytest.approx(0.45)
    backend.set_volume("spotify", 0.9)
    backend.set_mute("discord", True)
    c.apply_scene(sc["id"])
    pump()
    assert backend.get_volume("spotify")[0] == pytest.approx(0.45)
    assert backend.get_volume("discord")[1] is False
    assert osd[-1]["kind"] == "scene" and osd[-1]["text"] == "Partida"
    assert c.active_scene == sc["id"]


def test_scene_hotkey_and_steal(ctx):
    c, hk, backend, osd, pump = ctx
    sc = c.save_scene("Música")
    c.set_scene_hotkey(sc["id"], "F9")
    backend.set_volume("spotify", 0.1)
    assert press(hk, VK_F9) is False            # en pausa no hace nada
    c.set_enabled(True, notify=False)
    assert press(hk, VK_F9) is True
    pump()
    assert backend.get_volume("spotify")[0] == pytest.approx(0.45)
    # Otra acción que usa F9 se la quita a la escena
    moved = c.set_hotkey("focus", "F9")
    assert moved == "Música" and c.settings.scene(sc["id"])["hotkey"] is None


def test_scene_waits_for_closed_apps(ctx):
    c, hk, backend, osd, pump = ctx
    c.settings.data["scenes"] = [{"id": "x", "name": "X", "hotkey": None,
                                  "volumes": {"obs64": {"volume": 0.3, "muted": False}}}]
    c.apply_scene("x")
    assert osd[-1]["detail"]                      # "se aplicará al abrir las apps"
    backend.add_app("obs64", "OBS", volume=1.0)
    c.audio.refresh()
    pump(0.6)
    assert backend.get_volume("obs64")[0] == pytest.approx(0.3)


def test_scene_edit_helpers(ctx):
    c, *_ = ctx
    a = c.save_scene("A")
    b = c.save_scene("B")
    c.move_scene(b["id"], -1)
    assert [x["id"] for x in c.settings["scenes"]] == [b["id"], a["id"]]
    c.rename_scene(a["id"], "Noche")
    c.set_scene_volume(a["id"], "spotify", None)
    assert c.settings.scene(a["id"])["name"] == "Noche"
    assert "spotify" not in c.settings.scene(a["id"])["volumes"]
    c.delete_scene(b["id"])
    assert [x["id"] for x in c.settings["scenes"]] == [a["id"]]


# -- micrófono ------------------------------------------------------------------------
def test_mic_hotkey_works_while_paused(ctx):
    c, hk, backend, osd, pump = ctx
    pump(2.2)                                     # sondeo inicial del micro (sin aviso)
    assert c.mic_muted is False and not any(o["kind"] == "mic" for o in osd)
    c.set_hotkey("mic_mute", "Ctrl+M")
    assert not c.enabled
    assert press(hk, VK_M, keys.MOD_CTRL) is True
    pump()
    assert backend.mic_muted is True and c.mic_muted is True
    assert osd[-1]["kind"] == "mic" and osd[-1]["muted"] is True
    # Cambio desde fuera (botón del auricular): también se avisa
    backend.mic_muted = False
    pump(2.2)
    assert c.mic_muted is False and osd[-1]["kind"] == "mic" and osd[-1]["muted"] is False


def test_no_microphone(ctx):
    c, hk, backend, osd, pump = ctx
    backend.mic_muted = None
    c.toggle_mic()
    pump()
    assert c.mic_muted is None and osd[-1]["kind"] == "message"


# -- auto-activar -------------------------------------------------------------------
def test_auto_enable_with_game(ctx):
    c, hk, backend, osd, pump = ctx
    c.set_auto_enable_app("cs2", True)
    assert c.auto_enable_has("cs2") and not c.enabled
    backend.add_app("cs2", "Counter-Strike 2")
    c.audio.refresh()
    pump(0.5)
    assert c.enabled
    assert osd[-1]["kind"] == "state" and "Counter-Strike 2" in osd[-1]["detail"]
    backend.remove_app("cs2")
    c.audio.refresh()
    pump(0.5)
    assert not c.enabled


def test_auto_enable_respects_manual_choice(ctx):
    c, hk, backend, osd, pump = ctx
    c.set_auto_enable_app("cs2", True)
    backend.add_app("cs2", "Counter-Strike 2")
    c.audio.refresh()
    pump(0.5)
    c.set_enabled(False)              # el usuario lo pausa a mano en mitad de la partida
    c.set_enabled(True)               # ... y lo vuelve a activar
    backend.remove_app("cs2")
    c.audio.refresh()
    pump(0.5)
    assert c.enabled                  # cerrar el juego no lo apaga: lo encendió el usuario


# -- copia de seguridad ---------------------------------------------------------------
def test_export_import_roundtrip(ctx, tmp_path):
    c, hk, backend, osd, pump = ctx
    c.save_scene("Stream")
    c.set_hotkey("mic_mute", "F10")
    path = tmp_path / "backup.json"
    c.export_settings(path)
    c.delete_scene("stream")
    c.set_hotkey("mic_mute", None)
    seen = []
    c.settings_changed.connect(seen.append)
    c.import_settings(path)
    assert c.settings.scene("stream") and c.settings["hotkeys"]["mic_mute"] == "F10"
    assert "all" in seen
    assert press(hk, VK_F10) is True              # los atajos se reconstruyen al importar
    bad = tmp_path / "bad.json"
    bad.write_text('{"foo": 1}', encoding="utf-8")
    with pytest.raises(ValueError):
        c.import_settings(bad)
    bad.write_text("no es json", encoding="utf-8")
    with pytest.raises(ValueError):
        c.import_settings(bad)


# -- interfaz ----------------------------------------------------------------------------
def test_osd_and_tray_render_new_kinds():
    QApplication.instance() or QApplication([])
    from echoz.ui.osd import BASE_H, BASE_W, paint_osd
    from echoz.ui.tray import render_tray_pixmap
    for data in ({"kind": "mic", "muted": True, "text": "Micrófono silenciado"},
                 {"kind": "mic", "muted": False, "text": "Micrófono activado"},
                 {"kind": "scene", "text": "Partida", "detail": "3 apps ajustadas"}):
        img = QImage(BASE_W, BASE_H, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        paint_osd(p, QRectF(0, 0, BASE_W, BASE_H), data)
        p.end()
    for size in (16, 32, 64):
        px = render_tray_pixmap(size, enabled=True, app=None, mic_muted=True)
        assert not px.isNull()


def test_scenes_page_builds(ctx):
    c, *_ = ctx
    from echoz.ui.common import CaptureManager
    from echoz.ui.pages.scenes import ScenesPage
    page = ScenesPage(c, CaptureManager(c))
    assert page.list_box.count() == 1             # estado vacío
    sc = c.save_scene("Partida")
    c.save_scene("Música")
    assert page.list_box.count() == 2
    c.apply_scene(sc["id"], notify=False)
    QApplication.processEvents()
    assert page.list_box.itemAt(0).widget().objectName() == "cardSelected"


# -- escribir sin que salga la barra ----------------------------------------------------------
def test_typing_detector_heuristics():
    from echoz.core.typing_detect import TypingDetector
    t = TypingDetector()
    now = 100.0
    for i, ch in enumerate("hola"):
        t.key(ord(ch.upper()), True, 0, now + i * 0.1)
        t.key(ord(ch.upper()), False, 0, now + i * 0.1 + 0.05)
    assert t.is_typing(now + 0.5)
    assert not t.is_typing(now + 3.0)                   # dejó de escribir

    g = TypingDetector()                                # moverse en un juego no es escribir
    for i, ch in enumerate("WASDWDSAWD"):
        g.key(ord(ch), True, 0, now + i * 0.08)
        g.key(ord(ch), False, 0, now + i * 0.08 + 0.04)
    assert not g.is_typing(now + 0.9)

    h = TypingDetector()                                # mantener una tecla (autorrepetición) tampoco
    for i in range(20):
        h.key(ord("K"), True, 0, now + i * 0.03)
    assert not h.is_typing(now + 0.7)

    c = TypingDetector()                                # atajos con Ctrl no cuentan
    for i, ch in enumerate("HOLA"):
        c.key(ord(ch), True, keys.MOD_CTRL, now + i * 0.1)
    assert not c.is_typing(now + 0.5)

    k = TypingDetector()                                # con cursor de texto basta con menos
    k.key(ord("O"), True, 0, now)
    k.key(ord("S"), True, 0, now + 0.1)
    assert not k.is_typing(now + 0.2) and k.is_typing(now + 0.2, caret=True)


def test_app_key_while_typing_selects_without_bar(ctx):
    c, hk, backend, osd, pump = ctx
    c.settings.pin_app("spotify", "Spotify")["hotkey"] = "S"
    c.settings.pin_app("discord", "Discord")["hotkey"] = "D"
    c.rebuild_hotkeys()
    c.set_enabled(True, notify=False)
    osd.clear()
    for ch in "HOLA ":                               # escribiendo en un chat...
        press(hk, ord(ch))
    press(hk, ord("S"))                              # ... y una palabra con S
    pump()
    assert c.selected == "spotify"                   # cambia de app igual
    assert not [o for o in osd if o["kind"] == "volume"]
    time.sleep(2.7)                                  # ya no escribe: la tecla sola sí avisa
    press(hk, ord("D"))
    pump()
    assert c.selected == "discord" and osd[-1]["kind"] == "volume"
    # Con la opción desactivada siempre se muestra
    c.update("osd", "hide_while_typing", False)
    for ch in "HOLA ":
        press(hk, ord(ch))
    press(hk, ord("S"))
    pump()
    assert osd[-1]["kind"] == "volume" and osd[-1]["app"] == "spotify"
