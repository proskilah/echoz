"""Configuración persistente (settings.json) con valores por defecto y migración desde v7.

Los cambios se guardan automáticamente; ya no existe el botón "Guardar cambios".
"""

from __future__ import annotations

import copy
import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Any

from echoz import paths
from echoz.core import keys

log = logging.getLogger(__name__)

SCHEMA_VERSION = 1

DEFAULT_ACCENT = "#A78BFA"

HOTKEY_ACTIONS = (
    "toggle", "focus", "mute", "volume_up", "volume_down",
    "next_app", "prev_app", "media_play_pause", "media_next", "media_prev", "mic_mute",
)

MAX_SCENES = 12

DEFAULTS: dict[str, Any] = {
    "version": SCHEMA_VERSION,
    "language": "es",
    "theme": "dark",                 # dark | light
    "accent": DEFAULT_ACCENT,
    "sync_accent": False,            # usar el color de acento de Windows
    "start_with_windows": False,
    "start_minimized": False,
    "close_to_tray": True,
    "enabled_on_start": False,       # activar el control al abrir Echoz
    "suppress_keys": True,           # bloquear la función original de los atajos
    "volume_step": 5,                # % por pulsación (por debajo de 10 % se usa 2 %)
    "last_app": None,                # última app seleccionada
    "check_updates": True,           # buscar versiones nuevas en GitHub
    "auto_update": True,             # descargarlas e instalarlas solas
    "hotkeys": {
        "toggle": "Insert",
        "focus": None,
        "mute": None,
        "volume_up": "VolumeUp",
        "volume_down": "VolumeDown",
        "next_app": None,
        "prev_app": None,
        "media_play_pause": None,
        "media_next": None,
        "media_prev": None,
        "mic_mute": None,            # silenciar el micrófono (funciona aunque Echoz esté en pausa)
    },
    # Escenas: volúmenes guardados que se aplican de golpe (con tecla, bandeja o la app)
    # [{"id": "gaming", "name": "Gaming", "hotkey": "F9", "volumes": {"spotify": {"volume": 0.2, "muted": False}}}]
    "scenes": [],
    # Activar el control solo al abrir ciertas apps (p. ej. juegos) y pausarlo al cerrarlas
    "auto_enable": {
        "enabled": False,
        "apps": [],
    },
    # Apps fijadas en el mezclador. id = nombre del ejecutable sin .exe, en minúsculas
    "apps": [],
    "media": {
        "target": "auto",            # "auto" o id de app (p. ej. "spotify")
    },
    "osd": {
        "enabled": True,
        "position": "bottom",        # top | center | bottom
        "size": "normal",            # small | normal | large
        "opacity": 0.96,
        "duration": 1.8,
        "show_track": True,          # avisar al cambiar de canción (también cuando cambia sola)
        "show_playback": True,       # avisar de play / pausa
        "screen": "active",          # active (pantalla del juego) | primary
        "show_state": True,          # avisar al activar/pausar el control
        "show_mic": True,            # avisar al silenciar / activar el micrófono
        "hide_while_typing": True,   # no mostrar la barra al elegir app con una tecla mientras se escribe
    },
    "ducking": {
        "enabled": False,
        "voice_apps": ["discord"],
        "target_apps": ["spotify"],
        "reduce_to": 0.30,           # volumen relativo mientras alguien habla
        "threshold": 0.05,           # nivel de voz que activa el ducking
        "attack": 0.15,              # segundos para bajar
        "release": 1.2,              # segundos para recuperar
        "hold": 0.6,                 # espera tras la última voz antes de recuperar
    },
}


def app_id_from_name(name: str | None) -> str:
    if not name:
        return ""
    n = str(name).strip().strip('"').strip("'").lower()
    if n.endswith(".exe"):
        n = n[:-4]
    return n.strip()


def system_language() -> str:
    """Idioma de Windows: español si el sistema está en español; inglés en cualquier otro caso."""
    try:
        import sys
        if sys.platform == "win32":
            import ctypes
            langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            return "es" if (langid & 0x3FF) == 0x0A else "en"
        import locale
        loc = (locale.getlocale()[0] or os.environ.get("LANG") or "").lower()
        return "es" if loc.startswith("es") else "en"
    except Exception:
        return "en"


def scene_id(name: str, taken=()) -> str:
    base = "".join(ch if ch.isalnum() else "-" for ch in (name or "").strip().lower()).strip("-")
    base = "-".join(x for x in base.split("-") if x) or "scene"
    sid, n = base, 2
    while sid in taken:
        sid = f"{base}-{n}"
        n += 1
    return sid


def _sanitize_scenes(raw) -> list[dict]:
    out, ids = [], set()
    for sc in raw or []:
        if not isinstance(sc, dict):
            continue
        name = str(sc.get("name") or "").strip()[:40]
        if not name:
            continue
        sid = str(sc.get("id") or "")
        if not sid or sid in ids:
            sid = scene_id(name, ids)
        ids.add(sid)
        vols = {}
        for app_id, v in (sc.get("volumes") or {}).items():
            aid = app_id_from_name(app_id)
            if not aid or not isinstance(v, dict):
                continue
            vols[aid] = {"volume": _clamp(v.get("volume"), 0.0, 1.0, 1.0), "muted": bool(v.get("muted", False))}
        out.append({"id": sid, "name": name, "hotkey": keys.normalize(sc.get("hotkey")), "volumes": vols})
        if len(out) >= MAX_SCENES:
            break
    return out


def _deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _clamp(v, lo, hi, default):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, f))


def sanitize(data: dict) -> dict:
    """Corrige valores fuera de rango o con formato inválido."""
    d = _deep_merge(DEFAULTS, data)
    d["version"] = SCHEMA_VERSION
    if d["language"] not in ("es", "en"):
        d["language"] = "es"
    if d["theme"] not in ("dark", "light"):
        d["theme"] = "dark"
    if not isinstance(d["accent"], str) or not d["accent"].startswith("#") or len(d["accent"]) not in (4, 7):
        d["accent"] = DEFAULT_ACCENT
    d["volume_step"] = int(_clamp(d["volume_step"], 1, 20, 5))

    hk = {}
    for action in HOTKEY_ACTIONS:
        hk[action] = keys.normalize(d["hotkeys"].get(action))
    d["hotkeys"] = hk

    apps, seen = [], set()
    for a in d.get("apps") or []:
        if not isinstance(a, dict):
            continue
        aid = app_id_from_name(a.get("id") or a.get("name"))
        if not aid or aid in seen:
            continue
        seen.add(aid)
        apps.append({
            "id": aid,
            "name": a.get("name") or aid,
            "hotkey": keys.normalize(a.get("hotkey")),
        })
    d["apps"] = apps

    o = d["osd"]
    if o["position"] not in ("top", "center", "bottom"):
        o["position"] = "bottom"
    if o["size"] not in ("small", "normal", "large"):
        o["size"] = "normal"
    o["opacity"] = _clamp(o["opacity"], 0.3, 1.0, 0.96)
    o["duration"] = _clamp(o["duration"], 0.6, 6.0, 1.8)
    if o.get("screen") not in ("active", "primary"):
        o["screen"] = "active"

    dk = d["ducking"]
    dk["voice_apps"] = [app_id_from_name(x) for x in dk.get("voice_apps") or [] if app_id_from_name(x)]
    dk["target_apps"] = [app_id_from_name(x) for x in dk.get("target_apps") or [] if app_id_from_name(x)]
    dk["reduce_to"] = _clamp(dk["reduce_to"], 0.0, 1.0, 0.3)
    dk["threshold"] = _clamp(dk["threshold"], 0.001, 0.8, 0.05)
    dk["attack"] = _clamp(dk["attack"], 0.02, 2.0, 0.15)
    dk["release"] = _clamp(dk["release"], 0.1, 6.0, 1.2)
    dk["hold"] = _clamp(dk["hold"], 0.0, 5.0, 0.6)

    if d.get("last_app") is not None and not isinstance(d["last_app"], str):
        d["last_app"] = None

    m = d["media"]
    if not isinstance(m.get("target"), str) or not m["target"]:
        m["target"] = "auto"

    d["scenes"] = _sanitize_scenes(d.get("scenes"))
    # Una tecla solo puede tener un dueño: si una escena repite una ya usada, se quita
    used = {v for v in d["hotkeys"].values() if v} | {a["hotkey"] for a in d["apps"] if a.get("hotkey")}
    for sc in d["scenes"]:
        if sc["hotkey"] in used:
            sc["hotkey"] = None
        elif sc["hotkey"]:
            used.add(sc["hotkey"])

    ae = d["auto_enable"]
    ae["enabled"] = bool(ae.get("enabled"))
    seen_ae = []
    for x in ae.get("apps") or []:
        aid = app_id_from_name(x)
        if aid and aid not in seen_ae:
            seen_ae.append(aid)
    ae["apps"] = seen_ae
    return d


def migrate_legacy(old: dict) -> dict:
    """Convierte el config.json de Echoz v7 al formato nuevo."""
    new: dict[str, Any] = {}
    lang = old.get("language", "es")
    new["language"] = lang if lang in ("es", "en") else ("es" if lang == "es" else "en")
    new["theme"] = old.get("theme", "dark")
    for k in ("start_with_windows", "start_minimized", "suppress_keys"):
        if k in old:
            new[k] = bool(old[k])
    if "minimize_on_close" in old:
        new["close_to_tray"] = bool(old["minimize_on_close"])
    if old.get("osd_fg_color"):
        new["accent"] = old["osd_fg_color"]
    new["sync_accent"] = bool(old.get("sync_windows_color", False))

    k = old.get("keys") or {}
    mapping = {
        "toggle_script": "toggle", "focus_mode": "focus", "volume_up": "volume_up",
        "volume_down": "volume_down", "next_track": "media_next", "prev_track": "media_prev",
        "play_pause": "media_play_pause",
    }
    new["hotkeys"] = {newk: k.get(oldk) for oldk, newk in mapping.items() if oldk in k}

    apps = []
    for p in old.get("processes") or []:
        name = (p or {}).get("name")
        if name:
            apps.append({"id": app_id_from_name(name), "name": name.replace(".exe", ""), "hotkey": p.get("key")})
    new["apps"] = apps

    new["osd"] = {
        "enabled": bool(old.get("show_osd", True)),
        "position": str(old.get("osd_position", "Bottom")).lower(),
        "opacity": old.get("osd_opacity", 0.96),
        "duration": old.get("osd_timeout", 1.8),
    }
    dk = {"enabled": bool(old.get("ducking_enabled", False))}
    if old.get("duck_priority_app"):
        dk["voice_apps"] = [old["duck_priority_app"]]
    if old.get("duck_target_app"):
        dk["target_apps"] = [old["duck_target_app"]]
    if "duck_dim_level" in old:
        dk["reduce_to"] = 1.0 - float(old["duck_dim_level"])
    for a, b in (("duck_threshold", "threshold"), ("duck_attack", "attack"), ("duck_release", "release")):
        if a in old:
            dk[b] = old[a]
    new["ducking"] = dk
    return sanitize(new)


class Settings:
    """Envoltorio del diccionario de ajustes con guardado atómico."""

    def __init__(self, path: Path | None = None, legacy_path: Path | None = None):
        self.path = path or paths.settings_file()
        self.legacy_path = legacy_path or paths.legacy_config_file()
        self.data: dict[str, Any] = copy.deepcopy(DEFAULTS)
        self.migrated = False

    def load(self) -> "Settings":
        if self.path.exists():
            try:
                self.data = sanitize(json.loads(self.path.read_text(encoding="utf-8")))
                return self
            except Exception:
                log.exception("settings.json dañado; se usan valores por defecto")
                try:
                    self.path.replace(self.path.with_suffix(".broken.json"))
                except OSError:
                    pass
        if self.legacy_path.exists():
            try:
                self.data = migrate_legacy(json.loads(self.legacy_path.read_text(encoding="utf-8")))
                self.migrated = True
                log.info("Configuración de v7 migrada")
            except Exception:
                log.exception("No se pudo migrar config.json de v7")
                self.data = sanitize({})
        else:
            self.data = sanitize({"language": system_language()})
        self.save()
        return self

    def save(self) -> None:
        self.data = sanitize(self.data)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".settings-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
            os.replace(tmp, self.path)
        except Exception:
            log.exception("No se pudo guardar la configuración")
            try:
                os.unlink(tmp)
            except OSError:
                pass

    # Accesos cómodos -------------------------------------------------
    def __getitem__(self, key):
        return self.data[key]

    def get(self, key, default=None):
        return self.data.get(key, default)

    def app(self, app_id: str) -> dict | None:
        return next((a for a in self.data["apps"] if a["id"] == app_id), None)

    def pin_app(self, app_id: str, name: str) -> dict:
        a = self.app(app_id)
        if a is None:
            a = {"id": app_id, "name": name or app_id, "hotkey": None}
            self.data["apps"].append(a)
        return a

    def unpin_app(self, app_id: str) -> None:
        self.data["apps"] = [a for a in self.data["apps"] if a["id"] != app_id]

    def binding_owner(self, text: str | None) -> str | None:
        """Devuelve quién usa ya esa tecla ('hotkey:<acción>' o 'app:<id>')."""
        norm = keys.normalize(text)
        if not norm:
            return None
        for action, v in self.data["hotkeys"].items():
            if v == norm:
                return f"hotkey:{action}"
        for a in self.data["apps"]:
            if a.get("hotkey") == norm:
                return f"app:{a['id']}"
        for sc in self.data["scenes"]:
            if sc.get("hotkey") == norm:
                return f"scene:{sc['id']}"
        return None

    def scene(self, sid: str) -> dict | None:
        return next((x for x in self.data["scenes"] if x["id"] == sid), None)
