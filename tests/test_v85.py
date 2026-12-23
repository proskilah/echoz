"""8.5: tu volumen es sagrado. Lo que Echoz baja o silencia un rato siempre se devuelve,
aunque se apague el PC, se cierre la app a medias o Echoz se cierre a la fuerza."""
import json
import time

import pytest
from PySide6.QtWidgets import QApplication

from echoz.config import Settings
from echoz.core.audio import AppAudio, FakeAudioBackend
from echoz.core.audio_service import AudioService
from echoz.core.controller import Controller
from echoz.core.hotkeys import HotkeyService
from echoz.core.media import MediaService
from echoz.core.recovery import RecoveryStore

DUCK = {"enabled": True, "voice_apps": ["discord"], "target_apps": ["spotify"], "reduce_to": 0.3,
        "threshold": 0.05, "attack": 0.05, "release": 0.05, "hold": 0.1}


class Backend(FakeAudioBackend):
    """Como Windows: recuerda volumen y silencio de una app aunque se cierre."""

    def __init__(self):
        super().__init__([("spotify", "Spotify", 0.5, ["A"]), ("discord", "Discord", 0.8, ["A"]),
                          ("chrome", "Chrome", 0.4, ["A"])])
        self.voice = 0.0
        self.closed = {}

    def peaks(self, app_ids=None):
        ids = app_ids if app_ids is not None else self._apps
        return {a: (self.voice if a == "discord" else 0.0) for a in ids}

    def close_app(self, app_id):
        self.closed[app_id] = self._apps.pop(app_id)

    def open_app(self, app_id):
        a = self.closed.pop(app_id)
        self._apps[app_id] = AppAudio(**vars(a))

    def vol(self, app_id):
        return self._apps[app_id].volume


class Run:
    def __init__(self, backend, path):
        QApplication.instance() or QApplication([])
        self.b = backend
        self.events = []
        self.s = AudioService(lambda: backend, RecoveryStore(path))
        self.s.volume_changed.connect(lambda *a: self.events.append(a))
        self.s.start()
        self.wait()

    def wait(self, sec=0.3):
        end = time.monotonic() + sec
        while time.monotonic() < end:
            QApplication.processEvents()
            time.sleep(0.01)

    def refresh(self):
        self.s.refresh()
        self.wait()

    def power_off(self):
        """Apagón: el hilo muere sin restaurar nada."""
        self.s._restore_all = lambda *_: None
        self.s.stop()


@pytest.fixture()
def path(tmp_path):
    return tmp_path / "recovery.json"


def test_power_off_while_ducked(path):
    b = Backend()
    r = Run(b, path)
    r.s.set_ducking(DUCK)
    b.voice = 0.5
    r.wait()
    assert b.vol("spotify") == pytest.approx(0.15, abs=0.01)
    r.power_off()
    b.voice = 0.0
    r = Run(b, path)                       # siguiente arranque
    assert b.vol("spotify") == pytest.approx(0.5)
    r.s.stop()


def test_app_closed_while_ducked(path):
    b = Backend()
    r = Run(b, path)
    r.s.set_ducking(DUCK)
    b.voice = 0.5
    r.wait()
    b.close_app("spotify")
    r.refresh()
    b.voice = 0.0
    r.wait()
    b.open_app("spotify")
    r.refresh()
    assert b.vol("spotify") == pytest.approx(0.5)
    r.s.stop()


def test_app_closed_while_ducked_then_echoz_restarted(path):
    b = Backend()
    r = Run(b, path)
    r.s.set_ducking(DUCK)
    b.voice = 0.5
    r.wait()
    b.close_app("spotify")
    r.refresh()
    r.s.stop()                             # cierre normal, con Spotify aún cerrado
    b.open_app("spotify")
    r = Run(b, path)
    assert b.vol("spotify") == pytest.approx(0.5)
    r.s.stop()
    assert json.loads(path.read_text())["volumes"] == {}


def test_power_off_in_focus_mode(path):
    b = Backend()
    b.set_mute("chrome", True)             # la silenciaste tú: no se toca
    r = Run(b, path)
    r.s.set_focus("discord")
    r.wait()
    assert b.get_volume("spotify")[1]
    r.power_off()
    r = Run(b, path)
    assert not b.get_volume("spotify")[1]
    assert b.get_volume("chrome")[1]
    r.s.stop()


@pytest.mark.parametrize("focus_off_while_closed", [True, False])
def test_app_closed_in_focus_mode(path, focus_off_while_closed):
    b = Backend()
    r = Run(b, path)
    r.s.set_focus("discord")
    r.wait()
    b.close_app("spotify")
    r.refresh()
    if focus_off_while_closed:
        r.s.set_focus(None)
        r.wait()
    b.open_app("spotify")
    r.refresh()
    assert b.get_volume("spotify")[1] is (not focus_off_while_closed)
    r.s.set_focus(None)
    r.wait()
    assert not b.get_volume("spotify")[1]
    r.s.stop()


def test_volume_changed_with_echoz_closed_is_respected(path):
    path.write_text(json.dumps({"volumes": {"spotify": [0.5, 0.3]}, "muted": []}))
    b = Backend()
    b.set_volume("spotify", 0.9)           # lo subiste a mano entre medias
    r = Run(b, path)
    assert b.vol("spotify") == pytest.approx(0.9)
    r.s.stop()


@pytest.mark.parametrize("text", ["", "{", "[]", '{"volumes": {"spotify": "x"}, "muted": 3}'])
def test_broken_recovery_file(path, text):
    path.write_text(text)
    b = Backend()
    r = Run(b, path)
    assert b.vol("spotify") == pytest.approx(0.5)
    r.s.stop()


def test_volume_keys_while_ducked_use_your_volume(path):
    b = Backend()
    r = Run(b, path)
    r.s.set_ducking(DUCK)
    b.voice = 0.5
    r.wait()
    r.s.query("spotify")
    r.wait(0.1)
    assert r.events[-1][1] == pytest.approx(0.5)       # se enseña el tuyo, no el 15 %
    r.s.adjust("spotify", True, 5)
    r.wait()
    assert r.events[-1][1] == pytest.approx(0.55)      # un paso de 5, no un salto
    assert b.vol("spotify") == pytest.approx(0.165, abs=0.01)   # y sigue bajada
    b.voice = 0.0
    r.wait(0.5)
    assert b.vol("spotify") == pytest.approx(0.55, abs=0.01)
    r.s.stop()


def test_known_game_name_beats_process_name(tmp_path):
    QApplication.instance() or QApplication([])
    s = Settings(tmp_path / "s.json", tmp_path / "n.json").load()
    s.pin_app("cs2", "cs2")
    c = Controller(s, AudioService(lambda: Backend()), HotkeyService(), MediaService())
    c.apps = {"cs2": AppAudio("cs2", "Cs2", None, 1.0, False, True, [])}
    assert c.app_name("cs2") == "Counter-Strike 2"
    c.apps = {"opera": AppAudio("opera", "Opera GX Internet Browser", None, 1.0, False, True, [])}
    assert c.app_name("opera") == "Opera GX Internet Browser"
