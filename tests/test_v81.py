import asyncio
import time

from PySide6.QtCore import QMimeData, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from echoz.config import Settings
from echoz.core import keys
from echoz.core.audio import AppAudio, FakeAudioBackend
from echoz.core.audio_service import AudioService
from echoz.core.controller import Controller
from echoz.core.history import AppHistory
from echoz.core.hotkeys import HotkeyService
from echoz.core.media import PAUSED, PLAYING, MediaService, session_app_id, session_matches
from echoz.core.updates import is_newer
from echoz.ui.app_icons import content_rect, normalize_icon


def app():
    return QApplication.instance() or QApplication([])


# -- historial ------------------------------------------------------------------
def test_history_observe_and_persist(tmp_path):
    h = AppHistory(tmp_path / "apps.json")
    new = h.observe([AppAudio("cs2", "Counter-Strike 2", r"C:\Steam\cs2.exe"),
                     AppAudio("system", "Sonidos"), AppAudio("pid42", "PID 42")], now=1000)
    assert new == ["cs2"]
    h2 = AppHistory(tmp_path / "apps.json").load()
    assert h2.name("cs2") == "Counter-Strike 2" and h2.exe("cs2").endswith("cs2.exe")
    assert "system" not in h2.apps and "pid42" not in h2.apps
    assert h2.observe([AppAudio("cs2", "Counter-Strike 2", r"D:\cs2.exe")], now=1001) == []
    assert h2.exe("cs2") == r"D:\cs2.exe"
    h2.forget("cs2")
    assert AppHistory(tmp_path / "apps.json").load().apps == {}


def test_history_corrupt_file(tmp_path):
    p = tmp_path / "apps.json"
    p.write_text("{oops", encoding="utf-8")
    assert AppHistory(p).load().apps == {}


def _controller(tmp_path):
    app()
    s = Settings(tmp_path / "s.json", tmp_path / "n.json").load()
    backend = FakeAudioBackend()
    c = Controller(s, AudioService(lambda: backend), HotkeyService(), MediaService())
    return c, backend


def test_closed_app_configurable_from_history(tmp_path):
    c, _ = _controller(tmp_path)
    c.history.observe([AppAudio("cs2", "Counter-Strike 2", r"C:\cs2.exe")])
    assert "cs2" in c.known_ids()
    assert c.app_name("cs2") == "Counter-Strike 2"
    assert c.app_exe("cs2") == r"C:\cs2.exe"
    c.set_app_hotkey("cs2", "C")            # asignar tecla sin que esté abierto lo fija
    assert c.settings.app("cs2")["hotkey"] == "C"
    assert c.app_name("cs2") == "Counter-Strike 2"


# -- doble play/pausa -------------------------------------------------------------
def test_media_key_bound_to_media_action_is_always_blocked(tmp_path):
    c, _ = _controller(tmp_path)
    c.settings.data["suppress_keys"] = False
    c.settings.data["hotkeys"]["media_play_pause"] = "MediaPlayPause"
    c.settings.data["hotkeys"]["media_next"] = "Right"
    c.set_enabled(True, notify=False)
    hk = c.hotkeys
    assert hk.process_key(keys.VK_MEDIA_PLAY_PAUSE, True, 0) is True    # no llega a Windows dos veces
    hk.process_key(keys.VK_MEDIA_PLAY_PAUSE, False, 0)
    assert hk.process_key(0x27, True, 0) is False                       # flecha: respeta "no bloquear"
    hk.process_key(0x27, False, 0)


# -- multimedia -------------------------------------------------------------------
def test_session_ids():
    assert session_app_id("Spotify.exe") == "spotify"
    assert session_app_id("SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify") == "spotify"
    assert session_matches("SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify", "spotify")
    assert not session_matches("chrome", "spotify")


def test_media_watch_emits_track_and_playback():
    app()
    m = MediaService()
    tracks, plays = [], []
    m.track.connect(tracks.append)
    m.playback.connect(plays.append)

    async def cover(_):
        return None
    m._cover = cover

    def snap(title, status, app="spotify"):
        return {"session": None, "props": None, "app": app, "status": status, "title": title, "artist": "A"}

    async def run():
        await m._compare(snap("Song 1", PLAYING))      # referencia: no avisa
        await m._compare(snap("Song 1", PLAYING))
        await m._compare(snap("Song 1", PAUSED))       # pausa
        await m._compare(snap("Song 1", 2))            # "cambiando": se ignora
        await m._compare(snap("Song 1", PLAYING))      # play
        await m._compare(snap("Song 2", PLAYING))      # canción nueva (sola o con atajo)
        await m._compare(snap("Other", PLAYING, app="chrome"))  # otra app: solo referencia
    asyncio.run(run())
    QApplication.processEvents()
    assert [p["playing"] for p in plays] == [False, True]
    assert [t["title"] for t in tracks] == ["Song 2"]


def test_track_and_playback_options(tmp_path):
    c, _ = _controller(tmp_path)
    shown = []
    c.osd.connect(shown.append)
    info = {"app": "spotify", "title": "X", "artist": "Y", "cover": None, "playing": True}
    c._on_track(info)
    c._on_playback(info)
    assert [d["kind"] for d in shown] == ["track", "playback"]
    c.update("osd", "show_track", False)
    c.update("osd", "show_playback", False)
    c._on_track(info)
    c._on_playback(info)
    assert len(shown) == 2
    assert c.media._watch is False          # sin avisos activados no se vigila nada


def test_updates_version_compare():
    assert is_newer("v8.1.0", "8.0.0")
    assert is_newer("v9", "8.9.9")
    assert not is_newer("v2.0", "8.0.0")
    assert not is_newer("8.1.0", "8.1.0")


# -- iconos ---------------------------------------------------------------------------
def _img_with_square(w, h, box):
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    x, y, bw, bh = box
    for yy in range(y, y + bh):
        for xx in range(x, x + bw):
            img.setPixelColor(xx, yy, QColor("red"))
    return img


def test_normalize_icon_crops_and_centers():
    app()
    img = _img_with_square(300, 120, (10, 10, 40, 40))   # logo pequeño en una esquina
    r = content_rect(img)
    assert 8 <= r.x() <= 10 and 38 <= r.width() <= 46
    out = normalize_icon(img)
    assert out.width() == out.height() == 256
    assert out.pixelColor(128, 128).alpha() == 255       # ahora ocupa el centro
    assert out.pixelColor(2, 2).alpha() == 0


def test_icon_picker_paste_saves_custom_png(tmp_path, monkeypatch):
    monkeypatch.setenv("ECHOZ_DATA_DIR", str(tmp_path))
    app()
    from echoz.ui import app_icons
    monkeypatch.setattr(app_icons, "_provider", app_icons.AppIconProvider(auto_download=False))
    from echoz.ui.icon_picker import IconPicker
    dlg = IconPicker("cs2", "Counter-Strike 2")
    md = QMimeData()
    md.setImageData(_img_with_square(64, 32, (0, 0, 64, 32)))
    dlg.use_mime(md)
    saved = QImage(str(app_icons.provider().custom_path("cs2")))
    assert saved.width() == 256 and saved.height() == 256
    assert app_icons.provider().has_real_icon("cs2")
    dlg.reset()
    assert not app_icons.provider().custom_path("cs2").exists()


def test_osd_paints_all_kinds():
    app()
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QPainter
    from echoz.ui.osd import paint_osd
    cover = QImage(50, 50, QImage.Format.Format_ARGB32)
    cover.fill(QColor("blue"))
    from PySide6.QtCore import QBuffer, QIODevice
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    cover.save(buf, "PNG")
    kinds = [
        {"kind": "volume", "app": "spotify", "name": "Spotify", "volume": 0.5, "muted": False},
        {"kind": "track", "app": "spotify", "title": "T", "artist": "A", "cover": bytes(buf.data())},
        {"kind": "playback", "app": "spotify", "playing": True, "title": "T", "artist": "A"},
        {"kind": "playback", "app": "spotify", "playing": False, "title": "", "artist": ""},
        {"kind": "state", "on": False, "text": "x"},
        {"kind": "message", "text": "hola"},
    ]
    for d in kinds:
        img = QImage(320, 68, QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        paint_osd(p, QRectF(0, 0, 320, 68), d)
        p.end()
    assert kinds[1]["cover_img"] is not None


def test_ui_history_section(tmp_path, monkeypatch):
    monkeypatch.setenv("ECHOZ_DATA_DIR", str(tmp_path))
    qa = app()
    from echoz.ui.main_window import MainWindow, apply_theme
    from echoz.ui.osd import OsdWindow
    c, _ = _controller(tmp_path)
    apply_theme(qa, c.settings)
    c.history.observe([AppAudio("cs2", "Counter-Strike 2", None)])
    w = MainWindow(c, OsdWindow(c.settings), qa.quit)
    c.start()
    end = time.monotonic() + 2.4
    while time.monotonic() < end:
        qa.processEvents()
        time.sleep(0.01)
    mixer = w.pages["mixer"]
    assert "cs2" not in mixer.cards
    mixer.hist_toggle.setChecked(True)
    assert "cs2" in mixer.cards
    mixer.hist_search.setText("zzz")
    assert "cs2" not in mixer.cards
    c.shutdown()


# -- actualizador -------------------------------------------------------------------
def test_parse_release_and_script(tmp_path):
    from pathlib import Path
    from echoz.core.updates import Updater, build_swap_script
    rel = {"tag_name": "v99.0.0", "html_url": "https://x", "body": "notas",
           "assets": [{"name": "Echoz.exe", "browser_download_url": "https://x/Echoz.exe", "size": 1234}]}
    info = Updater.parse_release(rel)
    assert info["version"] == "99.0.0" and info["asset_url"].endswith("Echoz.exe") and info["size"] == 1234
    assert Updater.parse_release({"tag_name": "v1.0"}) is None              # versión antigua
    assert Updater.parse_release({**rel, "prerelease": True}) is None
    script = build_swap_script(4242, Path(r"C:\Apps\Echoz.update.exe"), Path(r"C:\Apps\Echoz.exe"), "--updated")
    assert 'PID eq 4242' in script and 'move /Y "C:\\Apps\\Echoz.update.exe" "C:\\Apps\\Echoz.exe"' in script
    assert 'start "" "C:\\Apps\\Echoz.exe" --updated' in script
    assert "timeout" not in script      # timeout falla sin consola; se usa ping


def test_updater_without_exe_falls_back_to_manual():
    app()
    from echoz.core.updates import Updater
    u = Updater()
    errs = []
    u.failed.connect(errs.append)
    u.latest = {"version": "99.0.0", "url": "https://x", "asset_url": "https://x/Echoz.exe", "size": 1, "notes": ""}
    u.download()                          # en desarrollo (no es el .exe compilado)
    assert errs == ["manual"]
    assert u.install_and_restart(lambda: None) is False


def test_settings_updates_card(tmp_path, monkeypatch):
    monkeypatch.setenv("ECHOZ_DATA_DIR", str(tmp_path))
    qa = app()
    from echoz.core.updates import Updater
    from echoz.ui.main_window import MainWindow, apply_theme
    from echoz.ui.osd import OsdWindow
    c, _ = _controller(tmp_path)
    apply_theme(qa, c.settings)
    w = MainWindow(c, OsdWindow(c.settings), qa.quit)
    w.updates = Updater(w)
    w.build()
    card = w.pages["settings"].updates_card
    assert card.install_btn.isHidden()
    w.updates.latest = {"version": "99.0.0", "url": "https://x", "asset_url": None, "size": 0, "notes": ""}
    w.updates.available.emit("99.0.0", "")
    assert not card.install_btn.isHidden() and "99.0.0" in card.install_btn.text()
    w.updates.up_to_date.emit()
    assert card.install_btn.isHidden()


def test_check_now_button_works_like_the_real_app(tmp_path, monkeypatch):
    """Como en app.py: el actualizador se pasa al crear la ventana, sin reconstruirla después."""
    monkeypatch.setenv("ECHOZ_DATA_DIR", str(tmp_path))
    qa = app()
    from echoz.core.updates import Updater
    from echoz.ui.main_window import MainWindow, apply_theme
    from echoz.ui.osd import OsdWindow
    c, _ = _controller(tmp_path)
    apply_theme(qa, c.settings)
    u = Updater()
    calls = []
    monkeypatch.setattr(u, "check", lambda: (calls.append(1), u.checking.emit()))
    w = MainWindow(c, OsdWindow(c.settings), qa.quit, updates=u)
    card = w.pages["settings"].updates_card
    assert card.check_btn.isEnabled()
    card.check_btn.click()
    assert calls == [1]
    u.up_to_date.emit()
    assert "8." in card.status.text()
    # Tras reconstruir la ventana (cambio de idioma) sigue funcionando
    c.update("", "language", "en")
    qa.processEvents()
    w.build()
    w.pages["settings"].updates_card.check_btn.click()
    assert calls == [1, 1]


def test_clean_env_for_new_exe():
    from echoz.core.updates import clean_env
    mei = r"C:\Users\x\AppData\Local\Temp\_MEI12345"
    env = {"PATH": mei + r";C:\Windows;" + mei + r"\PySide6", "_PYI_APPLICATION_HOME_DIR": mei,
           "_PYI_ARCHIVE_FILE": r"C:\Echoz.exe", "_PYI_PARENT_PROCESS_LEVEL": "1", "_MEIPASS2": mei,
           "QT_PLUGIN_PATH": mei + r"\PySide6\plugins", "USERPROFILE": r"C:\Users\x"}
    out = clean_env(env, mei)
    assert out["PATH"] == r"C:\Windows"
    assert out["USERPROFILE"] == r"C:\Users\x" and out["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
    assert not [k for k in out if k.startswith(("_PYI", "_MEI")) or k == "QT_PLUGIN_PATH"]
