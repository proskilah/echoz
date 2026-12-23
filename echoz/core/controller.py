"""Controlador central: estado (activo, app seleccionada, focus) y acciones.

Une los servicios (atajos, audio, multimedia) y la configuración. La interfaz solo
habla con este objeto.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from echoz.config import MAX_SCENES, Settings, sanitize, scene_id
from echoz.core import autostart, keys
from echoz.core.audio import SYSTEM_ID, AppAudio
from echoz.core.audio_service import AudioService
from echoz.core.history import AppHistory
from echoz.core.hotkeys import HotkeyEntry, HotkeyService
from echoz.core.media import MediaService
from echoz.i18n import tr

log = logging.getLogger(__name__)

# Nombres bonitos para apps conocidas cuando nunca se han visto sonar (fijadas por nombre)
KNOWN_NAMES = {
    "cs2": "Counter-Strike 2", "valorant": "VALORANT", "valorant-win64-shipping": "VALORANT",
    "r5apex": "Apex Legends", "fortniteclient-win64-shipping": "Fortnite", "leagueclient": "League of Legends",
    "league of legends": "League of Legends", "overwatch": "Overwatch 2", "rocketleague": "Rocket League",
    "gta5": "GTA V", "dota2": "Dota 2", "minecraft": "Minecraft", "javaw": "Minecraft",
    "discord": "Discord", "spotify": "Spotify", "opera": "Opera GX", "chrome": "Google Chrome",
    "msedge": "Microsoft Edge", "firefox": "Firefox", "obs64": "OBS Studio", "steam": "Steam",
}


SELECT_BAR_DELAY_MS = 180


class Controller(QObject):
    state_changed = Signal()          # activo / app / focus
    apps_changed = Signal()           # lista de apps de audio
    volume_changed = Signal(str, float, bool)
    levels = Signal(dict)
    ducking_state = Signal(float, bool, float)
    osd = Signal(dict)                # petición para el OSD
    osd_hide_volume = Signal()        # quitar la barra de volumen si está en pantalla
    settings_changed = Signal(str)    # sección cambiada
    hook_health = Signal(bool)
    capture_done = Signal(str)
    mic_state = Signal(object)        # True silenciado / False activo / None sin micrófono

    def __init__(self, settings: Settings, audio: AudioService, hotkeys: HotkeyService,
                 media: MediaService, parent=None, history: AppHistory | None = None):
        super().__init__(parent)
        self.settings = settings
        self.history = history or AppHistory(settings.path.parent / "apps.json").load()
        self.audio = audio
        self.hotkeys = hotkeys
        self.media = media

        self.enabled = False
        self.focus = False
        self.selected: str | None = settings.get("last_app")
        self.apps: dict[str, AppAudio] = {}
        self.hook_ok = True
        self.mic_muted: bool | None = None
        self.active_scene: str | None = None
        self._pending_scene: dict[str, dict] = {}     # apps de la escena que aún no estaban abiertas
        self._pending_until = 0.0
        self._auto_on = False                          # el control lo activó "auto-activar"
        self._auto_running = False

        audio.apps_changed.connect(self._on_apps)
        audio.volume_changed.connect(self._on_volume)
        audio.app_missing.connect(self._on_missing)
        audio.levels.connect(self.levels)
        audio.ducking_state.connect(self.ducking_state)
        hotkeys.triggered.connect(self._on_hotkey)
        hotkeys.captured.connect(self._on_captured)
        hotkeys.health.connect(self._on_health)
        hotkeys.typing_started.connect(self._on_typing_started)
        media.track.connect(self._on_track)
        media.playback.connect(self._on_playback)
        media.done.connect(self._on_media_done)
        audio.mic_changed.connect(self._on_mic)

        self._capture_timer = QTimer(self)
        self._capture_timer.setSingleShot(True)
        self._capture_timer.timeout.connect(self.cancel_capture)

        # Barra al elegir app con una tecla: espera un instante por si es el inicio de una palabra
        self._bar_pending: dict | None = None
        self._bar_since = 0.0
        self._bar_timer = QTimer(self)
        self._bar_timer.setSingleShot(True)
        self._bar_timer.setInterval(SELECT_BAR_DELAY_MS)
        self._bar_timer.timeout.connect(self._show_pending_bar)

    # -- Ciclo de vida -------------------------------------------------------
    def start(self):
        self.audio.start()
        self.hotkeys.start()
        self.media.start()
        self.audio.set_ducking(self.settings["ducking"])
        self._update_media_watch()
        autostart.sync(self.settings["start_with_windows"])
        if self.settings["enabled_on_start"]:
            self.set_enabled(True, notify=False)
        self.rebuild_hotkeys()

    def shutdown(self):
        self.hotkeys.stop()
        self.media.stop()
        self.audio.stop()

    # -- Consultas -----------------------------------------------------------
    def app_name(self, app_id: str | None) -> str:
        if not app_id:
            return ""
        if app_id == SYSTEM_ID:
            return tr("app.system")
        a = self.apps.get(app_id)
        if a and a.name.lower() != app_id:
            return a.name
        cfg = self.settings.app(app_id)
        if cfg and cfg.get("name") and cfg["name"] != app_id:
            return cfg["name"]
        hist = self.history.name(app_id)
        if hist and hist.lower() != app_id:
            return hist
        if app_id in KNOWN_NAMES:
            return KNOWN_NAMES[app_id]
        if a or hist:
            return a.name if a else hist
        if cfg:
            return cfg["name"]
        return app_id[:1].upper() + app_id[1:]

    def app_exe(self, app_id: str | None) -> str | None:
        a = self.apps.get(app_id) if app_id else None
        return (a.exe if a and a.exe else None) or (self.history.exe(app_id) if app_id else None)

    def known_ids(self) -> list[str]:
        """Fijadas + sonando + detectadas antes (sin duplicados)."""
        out = [a["id"] for a in self.settings["apps"]]
        for x in list(self.apps) + self.history.ids_by_recency():
            if x not in out and x != SYSTEM_ID:
                out.append(x)
        return out

    def forget_app(self, app_id: str):
        self.history.forget(app_id)
        self.apps_changed.emit()

    def toggle_key_text(self) -> str:
        return keys.display(self.settings["hotkeys"].get("toggle"))

    def cycle_list(self) -> list[str]:
        pinned = [a["id"] for a in self.settings["apps"]]
        running_pinned = [a for a in pinned if a in self.apps]
        if running_pinned:
            return running_pinned
        if pinned:
            return pinned
        return sorted((a for a in self.apps if a != SYSTEM_ID), key=lambda x: self.app_name(x).lower())

    # -- Acciones ------------------------------------------------------------
    def set_enabled(self, on: bool, notify: bool = True, auto: bool = False, reason: str = ""):
        if not auto:
            self._auto_on = False          # el usuario manda: no apagarlo solo después
        if on == self.enabled:
            return
        self.enabled = on
        if not on and self.focus:
            self.set_focus(False, notify=False)
        self.rebuild_hotkeys()
        self.state_changed.emit()
        if notify and self.settings["osd"]["show_state"]:
            name = self.app_name(self.selected) if on and self.selected else ""
            if reason:
                name = reason
            self.osd.emit({"kind": "state", "on": on, "text": tr("osd.enabled" if on else "osd.disabled"),
                           "app": self.selected if on else None, "detail": name})

    def toggle(self):
        self.set_enabled(not self.enabled)

    def select_app(self, app_id: str | None, notify=True):
        if app_id == self.selected:
            if notify and app_id:
                self.audio.query(app_id, "select")
            return
        self.selected = app_id
        self.settings.data["last_app"] = app_id
        self.settings.save()
        self._update_media_watch()
        if self.focus and app_id:
            self.audio.set_focus(app_id)
        self.rebuild_hotkeys()
        self.state_changed.emit()
        if notify and app_id:
            self.audio.query(app_id, "select")

    def cycle_app(self, direction: int):
        lst = self.cycle_list()
        if not lst:
            return
        if self.selected in lst:
            i = (lst.index(self.selected) + direction) % len(lst)
        else:
            i = 0 if direction > 0 else len(lst) - 1
        self.select_app(lst[i])

    def change_volume(self, up: bool):
        if not self.selected:
            self.osd.emit({"kind": "message", "text": tr("osd.no_app")})
            return
        self.audio.adjust(self.selected, up, self.settings["volume_step"])

    def set_app_volume(self, app_id: str, volume: float):
        self.audio.set_volume(app_id, volume, "ui")

    def toggle_mute(self, app_id: str | None = None, origin="hotkey"):
        app_id = app_id or self.selected
        if not app_id:
            self.osd.emit({"kind": "message", "text": tr("osd.no_app")})
            return
        self.audio.set_mute(app_id, None, origin)

    def set_focus(self, on: bool, notify=True):
        if on and not self.selected:
            self.osd.emit({"kind": "message", "text": tr("osd.no_app")})
            return
        if on == self.focus:
            return
        self.focus = on
        self.audio.set_focus(self.selected if on else None)
        self.state_changed.emit()
        if notify:
            self.osd.emit({"kind": "state", "on": on, "focus": True,
                           "text": tr("osd.focus_on" if on else "osd.focus_off"),
                           "app": self.selected if on else None,
                           "detail": self.app_name(self.selected) if on else ""})

    def media_action(self, action: str):
        target = self.settings["media"]["target"]
        if target == "auto":
            self.media.run(action, self.selected, None)
        else:
            self.media.run(action, target, self.selected)

    # -- Atajos ----------------------------------------------------------------
    def rebuild_hotkeys(self):
        hk = self.settings["hotkeys"]
        sup = bool(self.settings["suppress_keys"])
        table: dict[keys.Binding, HotkeyEntry] = {}

        def add(text, entry):
            b = keys.Binding.parse(text)
            if b and b not in table:
                table[b] = entry

        add(hk.get("toggle"), HotkeyEntry("toggle", sup))
        # El micrófono se puede silenciar siempre, también con Echoz en pausa
        mic = keys.Binding.parse(hk.get("mic_mute"))
        add(hk.get("mic_mute"), HotkeyEntry("mic_mute", sup or bool(mic and mic.is_media_key)))
        if self.enabled:
            if self.selected:
                # Las teclas de volumen se bloquean siempre: si no, Windows cambiaría
                # también el volumen general (lo que justamente queremos evitar).
                add(hk.get("volume_up"), HotkeyEntry("volume_up", True, repeat=True))
                add(hk.get("volume_down"), HotkeyEntry("volume_down", True, repeat=True))
                mb = keys.Binding.parse(hk.get("mute"))
                add(hk.get("mute"), HotkeyEntry("mute", sup or bool(mb and mb.is_media_key)))
                add(hk.get("focus"), HotkeyEntry("focus", sup))
            for action in ("next_app", "prev_app"):
                add(hk.get(action), HotkeyEntry(action, sup))
            for action in ("media_play_pause", "media_next", "media_prev"):
                b = keys.Binding.parse(hk.get(action))
                # Si la tecla asignada ya es una tecla multimedia, hay que bloquearla siempre:
                # si no, Windows la recibe Y Echoz manda otra orden (play+pausa = nada).
                add(hk.get(action), HotkeyEntry(action, sup or bool(b and b.is_media_key)))
            for a in self.settings["apps"]:
                if a.get("hotkey"):
                    add(a["hotkey"], HotkeyEntry("app:" + a["id"], sup))
            for sc in self.settings["scenes"]:
                if sc.get("hotkey"):
                    add(sc["hotkey"], HotkeyEntry("scene:" + sc["id"], sup))
        self.hotkeys.typing_guard = bool(self.settings["osd"].get("hide_while_typing", True))
        self.hotkeys.set_table(table)

    def _on_hotkey(self, action: str, repeat: bool):
        if action == "toggle":
            self.toggle()
        elif action == "volume_up":
            self.change_volume(True)
        elif action == "volume_down":
            self.change_volume(False)
        elif action == "mute":
            self.toggle_mute()
        elif action == "focus":
            self.set_focus(not self.focus)
        elif action == "next_app":
            self.cycle_app(+1)
        elif action == "prev_app":
            self.cycle_app(-1)
        elif action.startswith("media_"):
            self.media_action(action)
        elif action.startswith("app:"):
            self.select_app(action[4:])
        elif action == "mic_mute":
            self.toggle_mic()
        elif action.startswith("scene:"):
            self.apply_scene(action[6:])

    def start_capture(self):
        # Mientras se captura no debe dispararse ningún atajo
        self.hotkeys.set_table({})
        self.hotkeys.start_capture()
        self._capture_timer.start(10_000)

    def cancel_capture(self):
        self._capture_timer.stop()
        self.hotkeys.cancel_capture()

    def _on_captured(self, text: str):
        self._capture_timer.stop()
        self.rebuild_hotkeys()
        self.capture_done.emit(text)

    # -- Configuración ---------------------------------------------------------
    def set_hotkey(self, action: str, text: str | None) -> str | None:
        """Asigna una tecla a una acción. Devuelve quién la usaba antes (si se movió)."""
        norm = keys.normalize(text)
        moved = self._steal(norm, f"hotkey:{action}")
        self.settings.data["hotkeys"][action] = norm
        self._commit("hotkeys")
        return moved

    def set_app_hotkey(self, app_id: str, text: str | None) -> str | None:
        norm = keys.normalize(text)
        moved = self._steal(norm, f"app:{app_id}")
        a = self.settings.pin_app(app_id, self.app_name(app_id))
        a["hotkey"] = norm
        self._commit("apps")
        return moved

    def _steal(self, norm: str | None, owner: str) -> str | None:
        if not norm:
            return None
        prev = self.settings.binding_owner(norm)
        if not prev or prev == owner:
            return None
        kind, ident = prev.split(":", 1)
        if kind == "hotkey":
            self.settings.data["hotkeys"][ident] = None
            return tr(f"hk.{ident}")
        if kind == "scene":
            sc = self.settings.scene(ident)
            if sc:
                sc["hotkey"] = None
                return sc["name"]
            return None
        a = self.settings.app(ident)
        if a:
            a["hotkey"] = None
        return self.app_name(ident)

    def pin_app(self, app_id: str):
        self.settings.pin_app(app_id, self.app_name(app_id))
        self._commit("apps")

    def unpin_app(self, app_id: str):
        self.settings.unpin_app(app_id)
        self._commit("apps")

    def update(self, section: str, key: str | None, value):
        """Cambia un ajuste. section puede ser "" para claves de primer nivel."""
        if section:
            self.settings.data[section][key] = value
        else:
            self.settings.data[key] = value
        self._commit(section or key)

    def _commit(self, what: str):
        self.settings.save()
        if what in ("hotkeys", "apps", "suppress_keys", "scenes", "osd"):
            self.rebuild_hotkeys()
        if what == "ducking":
            self.audio.set_ducking(self.settings["ducking"])
        if what == "start_with_windows":
            autostart.set_enabled(self.settings["start_with_windows"])
        if what in ("osd", "media"):
            self._update_media_watch()
        if what == "auto_enable":
            if self.settings["auto_enable"]["enabled"]:
                self._check_auto_enable()
            else:
                self._auto_running = self._auto_on = False
        self.settings_changed.emit(what)

    # -- Micrófono --------------------------------------------------------------
    def toggle_mic(self, origin="hotkey"):
        self.audio.set_mic_mute(None, origin)

    def set_mic(self, muted: bool, origin="ui"):
        self.audio.set_mic_mute(bool(muted), origin)

    def _on_mic(self, muted, origin: str):
        previous = self.mic_muted
        self.mic_muted = muted
        self.mic_state.emit(muted)
        self.state_changed.emit()
        if not self.settings["osd"].get("show_mic", True):
            return
        if muted is None:
            if origin != "poll":
                self.osd.emit({"kind": "message", "text": tr("osd.no_mic")})
            return
        # Cambios hechos fuera de Echoz (botón del auricular…) también se avisan,
        # pero no el estado inicial al arrancar.
        if origin == "poll" and previous is None:
            return
        self.osd.emit({"kind": "mic", "muted": bool(muted),
                       "text": tr("osd.mic_off" if muted else "osd.mic_on")})

    # -- Escenas -------------------------------------------------------------------
    def scene_snapshot(self) -> dict[str, dict]:
        """Volúmenes actuales de las apps abiertas (sin la bajada del ducking)."""
        out = {}
        for app_id, a in self.apps.items():
            if app_id.startswith("pid"):
                continue
            vol = self.audio.user_volume(app_id, a.volume)
            out[app_id] = {"volume": round(float(vol), 3), "muted": bool(a.muted)}
        return out

    def save_scene(self, name: str, sid: str | None = None) -> dict | None:
        """Crea una escena con los volúmenes actuales, o la actualiza si se pasa sid."""
        scenes = self.settings.data["scenes"]
        vols = self.scene_snapshot()
        if sid:
            sc = self.settings.scene(sid)
            if sc is None:
                return None
            sc["volumes"] = vols
            if name:
                sc["name"] = name.strip()[:40]
        else:
            name = (name or "").strip()[:40]
            if not name or len(scenes) >= MAX_SCENES:
                return None
            sc = {"id": scene_id(name, {x["id"] for x in scenes}), "name": name, "hotkey": None, "volumes": vols}
            scenes.append(sc)
        self._commit("scenes")
        return self.settings.scene(sc["id"])

    def rename_scene(self, sid: str, name: str):
        sc = self.settings.scene(sid)
        if sc and name.strip():
            sc["name"] = name.strip()[:40]
            self._commit("scenes")

    def delete_scene(self, sid: str):
        self.settings.data["scenes"] = [x for x in self.settings.data["scenes"] if x["id"] != sid]
        if self.active_scene == sid:
            self.active_scene = None
            self._pending_scene = {}
        self._commit("scenes")

    def move_scene(self, sid: str, delta: int):
        lst = self.settings.data["scenes"]
        i = next((k for k, x in enumerate(lst) if x["id"] == sid), None)
        if i is None:
            return
        j = max(0, min(len(lst) - 1, i + delta))
        if i != j:
            lst.insert(j, lst.pop(i))
            self._commit("scenes")

    def set_scene_volume(self, sid: str, app_id: str, volume: float | None):
        """Cambia (o quita con None) el volumen de una app dentro de una escena."""
        sc = self.settings.scene(sid)
        if not sc:
            return
        if volume is None:
            sc["volumes"].pop(app_id, None)
        else:
            cur = sc["volumes"].get(app_id, {"muted": False})
            sc["volumes"][app_id] = {"volume": max(0.0, min(1.0, float(volume))), "muted": cur.get("muted", False)}
        self._commit("scenes")

    def set_scene_hotkey(self, sid: str, text: str | None) -> str | None:
        norm = keys.normalize(text)
        moved = self._steal(norm, f"scene:{sid}")
        sc = self.settings.scene(sid)
        if sc:
            sc["hotkey"] = norm
        self._commit("scenes")
        return moved

    def apply_scene(self, sid: str, notify: bool = True):
        sc = self.settings.scene(sid)
        if not sc:
            return
        now_open = {k: v for k, v in sc["volumes"].items() if k in self.apps}
        self._pending_scene = {k: v for k, v in sc["volumes"].items() if k not in self.apps}
        # Las apps que se abran en los próximos 30 min también reciben su volumen
        self._pending_until = time.monotonic() + 30 * 60
        self.active_scene = sid
        if now_open:
            self.audio.apply_volumes(now_open)
        self.state_changed.emit()
        if notify:
            self.osd.emit({"kind": "scene", "text": sc["name"],
                           "detail": tr("osd.scene_detail", n=len(now_open)) if now_open else tr("osd.scene_later")})

    def _apply_pending_scene(self):
        if not self._pending_scene:
            return
        if time.monotonic() > self._pending_until:
            self._pending_scene = {}
            return
        ready = {k: v for k, v in self._pending_scene.items() if k in self.apps}
        if ready:
            for k in ready:
                self._pending_scene.pop(k, None)
            self.audio.apply_volumes(ready)

    # -- Auto-activar con juegos --------------------------------------------------
    def auto_enable_has(self, app_id: str) -> bool:
        ae = self.settings["auto_enable"]
        return ae["enabled"] and app_id in ae["apps"]

    def set_auto_enable_app(self, app_id: str, on: bool):
        """Atajo del menú de cada app: la añade (y activa la función) o la quita."""
        ae = self.settings.data["auto_enable"]
        apps = [a for a in ae["apps"] if a != app_id]
        if on:
            apps.append(app_id)
            ae["enabled"] = True
        ae["apps"] = apps
        self._commit("auto_enable")

    def set_auto_enable(self, enabled: bool | None = None, apps: list | None = None):
        ae = self.settings.data["auto_enable"]
        if enabled is not None:
            ae["enabled"] = bool(enabled)
        if apps is not None:
            ae["apps"] = list(apps)
        self._commit("auto_enable")

    def _check_auto_enable(self):
        ae = self.settings["auto_enable"]
        running = [a for a in ae["apps"] if a in self.apps] if ae["enabled"] else []
        was = self._auto_running
        self._auto_running = bool(running)
        if running and not was and not self.enabled:
            self._auto_on = True
            self.set_enabled(True, auto=True, reason=tr("osd.auto_reason", app=self.app_name(running[0])))
        elif was and not running and self._auto_on and self.enabled:
            self._auto_on = False
            self.set_enabled(False, auto=True)

    # -- Copia de seguridad -------------------------------------------------------
    def export_settings(self, path) -> None:
        data = {"echoz_backup": 1, "settings": self.settings.data}
        Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def import_settings(self, path) -> None:
        """Carga una copia. Lanza ValueError si el archivo no es válido."""
        try:
            raw = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception as e:
            raise ValueError(str(e)) from e
        if isinstance(raw, dict) and "settings" in raw and isinstance(raw["settings"], dict):
            raw = raw["settings"]
        if not isinstance(raw, dict) or not ({"hotkeys", "apps", "osd"} & set(raw)):
            raise ValueError("not an Echoz settings file")
        last = self.settings.data.get("last_app")
        self.settings.data = sanitize(raw)
        self.settings.data["last_app"] = last
        self.settings.save()
        self.audio.set_ducking(self.settings["ducking"])
        autostart.set_enabled(self.settings["start_with_windows"])
        self._update_media_watch()
        self.rebuild_hotkeys()
        self.settings_changed.emit("all")

    # -- Señales de los servicios ----------------------------------------------
    def _on_apps(self, apps: list):
        self.apps = {a.id: a for a in apps}
        self.history.observe(apps)
        self._apply_pending_scene()
        self._check_auto_enable()
        self.apps_changed.emit()

    def is_typing(self) -> bool:
        if not self.settings["osd"].get("hide_while_typing", True):
            return False
        t = self.hotkeys.typing
        now = time.monotonic()
        if t.is_typing(now):
            return True
        # Primero el cursor y luego el detector: un resultado positivo deja el estado fijado
        try:
            caret = bool(self.hotkeys.caret_fn())
        except Exception:
            caret = False
        return caret and t.is_typing(now, caret=True)

    def _on_volume(self, app_id: str, vol: float, muted: bool, origin: str):
        a = self.apps.get(app_id)
        if a:
            a.volume, a.muted = vol, muted
        self.volume_changed.emit(app_id, vol, muted)
        if origin in ("hotkey", "select"):
            self._volume_bar({"kind": "volume", "app": app_id, "name": self.app_name(app_id),
                              "volume": vol, "muted": muted}, origin)

    def _on_missing(self, app_id: str, origin: str):
        if origin in ("hotkey", "select"):
            self._volume_bar({"kind": "volume", "app": app_id, "name": self.app_name(app_id),
                              "volume": None, "muted": False, "detail": tr("osd.missing")}, origin)

    def _volume_bar(self, data: dict, origin: str):
        """Muestra la barra de volumen, salvo mientras se escribe."""
        self._bar_timer.stop()
        self._bar_pending = None
        if self.is_typing():
            return
        if origin == "select" and self.settings["osd"].get("hide_while_typing", True):
            self._bar_pending, self._bar_since = data, time.monotonic()
            self._bar_timer.start()
            return
        self.osd.emit(data)

    def _show_pending_bar(self):
        data, self._bar_pending = self._bar_pending, None
        if data is None or self.is_typing():
            return
        binds = [keys.Binding.parse(a.get("hotkey")) for a in self.settings["apps"]]
        app_keys = {b.vk for b in binds if b and not b.mods}
        if self.hotkeys.typing.looks_like_word(self._bar_since, app_keys):
            return
        self.osd.emit(data)

    def _on_typing_started(self):
        if self.settings["osd"].get("hide_while_typing", True):
            self._bar_timer.stop()
            self._bar_pending = None
            self.osd_hide_volume.emit()

    def _media_target(self) -> str | None:
        t = self.settings["media"]["target"]
        return self.selected if t == "auto" else t

    def _update_media_watch(self):
        o = self.settings["osd"]
        self.media.watch(bool(o.get("show_track") or o.get("show_playback")), self._media_target())

    def _on_track(self, info: dict):
        if self.settings["osd"]["show_track"]:
            self.osd.emit({"kind": "track", "app": info.get("app"), "name": self.app_name(info.get("app")),
                           "title": info.get("title", ""), "artist": info.get("artist", ""),
                           "cover": info.get("cover")})

    def _on_playback(self, info: dict):
        if self.settings["osd"].get("show_playback"):
            self.osd.emit({"kind": "playback", "app": info.get("app"), "name": self.app_name(info.get("app")),
                           "playing": bool(info.get("playing")), "title": info.get("title", ""),
                           "artist": info.get("artist", ""), "cover": info.get("cover")})

    def _on_media_done(self, action: str, ok: bool):
        if not ok:
            self.osd.emit({"kind": "message", "text": tr("osd.nothing")})

    def _on_health(self, ok: bool):
        self.hook_ok = ok
        self.hook_health.emit(ok)
        self.state_changed.emit()
