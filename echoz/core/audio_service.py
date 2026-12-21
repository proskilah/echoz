"""Hilo dedicado de audio.

Todo el acceso COM ocurre aquí. La interfaz y el controlador envían comandos a una
cola y reciben resultados por señales de Qt. Incluye:
- refresco periódico de sesiones (apps nuevas, cerradas, cambios de dispositivo),
- reinicio automático del backend si Windows deja de responder (p. ej. tras arrancar
  el PC o volver de suspensión),
- modo focus y ducking.
"""

from __future__ import annotations

import logging
import queue
import threading
import time

from PySide6.QtCore import QObject, Signal

from echoz.core.audio import SYSTEM_ID, AppAudio, AudioBackend
from echoz.core.ducking import DuckingEngine, DuckingParams

log = logging.getLogger(__name__)

REFRESH_INTERVAL = 2.0
METER_INTERVAL = 0.05
DUCK_TICK = 0.02


def step_volume(current: float, up: bool, step_pct: int) -> float:
    """Nuevo volumen tras una pulsación. Pasos finos (2 %) por debajo del 10 %."""
    step = step_pct / 100.0
    if (up and current < 0.0999) or (not up and current <= 0.1001):
        step = min(step, 0.02)
    new = current + step if up else current - step
    # No saltarse la zona fina: de 12 % bajando se pasa a 10 %, no a 5 %
    if not up and current > 0.1001 and new < 0.1:
        return 0.10
    if up and current < 0.0999 and new > 0.1:
        return 0.10
    # Ajustar a la rejilla del paso para que no queden valores como 47 %
    grid = round(step * 100)
    new_pct = round(new * 100 / grid) * grid if grid > 0 else round(new * 100)
    return max(0.0, min(1.0, new_pct / 100.0))


_UNKNOWN = object()


class AudioService(QObject):
    apps_changed = Signal(list)                  # list[AppAudio]
    volume_changed = Signal(str, float, bool, str)  # app_id, volumen, muted, origen
    app_missing = Signal(str, str)               # app_id, origen
    levels = Signal(dict)                        # {app_id: pico}
    ducking_state = Signal(float, bool, float)   # nivel de voz, atenuando, multiplicador
    status = Signal(str)                         # "ok" | "error"
    mic_changed = Signal(object, str)            # muted (None = sin micrófono), origen

    def __init__(self, backend_factory, parent=None):
        super().__init__(parent)
        self._factory = backend_factory
        self._q: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None
        self._running = False
        self._meters_wanted = False
        self._duck_settings: dict = {"enabled": False}
        self._focus_keep: str | None = None
        self._focus_muted: set[str] = set()
        self._engine = DuckingEngine()
        self._apps: dict[str, AppAudio] = {}
        self._mic: bool | None | object = _UNKNOWN

    # -- API pública (cualquier hilo) --------------------------------------
    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, name="echoz-audio", daemon=True)
        self._thread.start()

    def stop(self, timeout=2.0):
        if not self._thread:
            return
        self._q.put(("stop",))
        self._thread.join(timeout)
        self._thread = None

    def adjust(self, app_id: str, up: bool, step_pct: int, origin="hotkey"):
        self._q.put(("adjust", app_id, up, step_pct, origin))

    def set_volume(self, app_id: str, volume: float, origin="ui"):
        self._q.put(("set", app_id, volume, origin))

    def set_mute(self, app_id: str, muted: bool | None, origin="ui"):
        """muted=None alterna."""
        self._q.put(("mute", app_id, muted, origin))

    def query(self, app_id: str, origin="select"):
        self._q.put(("query", app_id, origin))

    def set_focus(self, keep_app: str | None):
        """keep_app=None desactiva el modo focus."""
        self._q.put(("focus", keep_app))

    def set_ducking(self, settings: dict):
        self._q.put(("ducking", dict(settings)))

    def set_meters(self, wanted: bool):
        self._q.put(("meters", bool(wanted)))

    def refresh(self):
        self._q.put(("refresh",))

    def set_mic_mute(self, muted: bool | None, origin="hotkey"):
        """muted=None alterna."""
        self._q.put(("mic", muted, origin))

    def user_volume(self, app_id: str, current: float) -> float:
        """Volumen elegido por el usuario (sin la bajada temporal del ducking)."""
        return self._engine.base.get(app_id, current)

    def apply_volumes(self, volumes: dict, origin="scene"):
        """{app_id: {"volume": v, "muted": m}} de una vez (escenas)."""
        self._q.put(("apply", dict(volumes), origin))

    # -- Hilo ----------------------------------------------------------------
    def _make_backend(self) -> AudioBackend | None:
        try:
            return self._factory()
        except Exception:
            log.exception("No se pudo iniciar el audio de Windows")
            return None

    def _run(self):
        backend = self._make_backend()
        failures = 0
        last_refresh = 0.0
        last_meter = 0.0
        last_tick = time.monotonic()
        while self._running:
            duck_on = bool(self._duck_settings.get("enabled"))
            timeout = DUCK_TICK if (duck_on or self._meters_wanted) else 0.25
            try:
                cmd = self._q.get(timeout=timeout)
            except queue.Empty:
                cmd = None

            if backend is None:
                if cmd and cmd[0] == "stop":
                    break
                time.sleep(1.0)
                backend = self._make_backend()
                last_refresh = 0.0
                continue

            try:
                while cmd is not None:
                    if cmd[0] == "stop":
                        self._running = False
                        break
                    self._handle(backend, cmd)
                    try:
                        cmd = self._q.get_nowait()
                    except queue.Empty:
                        cmd = None
                if not self._running:
                    break

                now = time.monotonic()
                if now - last_refresh >= REFRESH_INTERVAL:
                    self._do_refresh(backend)
                    last_refresh = now
                    failures = 0
                    self.status.emit("ok")

                dt = min(0.2, now - last_tick)
                last_tick = now
                # Releer: un comando de esta vuelta pudo desactivar el ducking
                if self._duck_settings.get("enabled"):
                    self._duck_tick(backend, now, dt)
                if self._meters_wanted and now - last_meter >= METER_INTERVAL:
                    last_meter = now
                    self.levels.emit(backend.peaks())
            except Exception:
                failures += 1
                log.exception("Error en el hilo de audio (%d)", failures)
                self.status.emit("error")
                if failures >= 3:
                    # Reiniciar COM y el enumerador: soluciona el "se queda muerto"
                    log.warning("Reiniciando el backend de audio")
                    try:
                        backend.close()
                    except Exception:
                        pass
                    backend = self._make_backend()
                    failures = 0
                    last_refresh = 0.0
                time.sleep(0.2)

        # Al salir: dejar todo como estaba
        if backend is not None:
            try:
                self._restore_all(backend)
            finally:
                backend.close()

    def _do_refresh(self, backend: AudioBackend, emit=True):
        apps = backend.refresh()
        old = {a.id: a.signature() for a in self._apps.values()}
        self._apps = {a.id: a for a in apps}
        if self._focus_keep is not None:
            self._apply_focus(backend)
        for gone in set(old) - set(self._apps):
            self._engine.forget(gone)
            self._focus_muted.discard(gone)
        if emit and old != {a.id: a.signature() for a in apps}:
            self.apps_changed.emit(apps)
        if emit:
            self._poll_mic(backend)

    def _poll_mic(self, backend, origin="poll"):
        try:
            st = backend.get_mic_mute()
        except Exception:
            st = None
        if st is not self._mic and st != self._mic:
            self._mic = st
            self.mic_changed.emit(st, origin)

    def _ensure_app(self, backend, app_id) -> bool:
        if app_id in self._apps:
            return True
        self._do_refresh(backend)
        return app_id in self._apps

    def _handle(self, backend: AudioBackend, cmd):
        kind = cmd[0]
        if kind == "adjust":
            _, app_id, up, step_pct, origin = cmd
            if not self._ensure_app(backend, app_id):
                self.app_missing.emit(app_id, origin)
                return
            st = backend.get_volume(app_id)
            if st is None:
                self._do_refresh(backend)
                st = backend.get_volume(app_id)
                if st is None:
                    self.app_missing.emit(app_id, origin)
                    return
            new = step_volume(st[0], up, step_pct)
            backend.set_volume(app_id, new)
            muted = st[1]
            if up and muted:
                backend.set_mute(app_id, False)  # subir volumen quita el silencio
                muted = False
            self._update_cached(app_id, new, muted)
            self.volume_changed.emit(app_id, new, muted, origin)
        elif kind == "set":
            _, app_id, vol, origin = cmd
            if self._ensure_app(backend, app_id) and backend.set_volume(app_id, vol):
                st = backend.get_volume(app_id) or (vol, False)
                self._update_cached(app_id, st[0], st[1])
                self.volume_changed.emit(app_id, st[0], st[1], origin)
        elif kind == "mute":
            _, app_id, muted, origin = cmd
            if not self._ensure_app(backend, app_id):
                self.app_missing.emit(app_id, origin)
                return
            st = backend.get_volume(app_id) or (1.0, False)
            target = (not st[1]) if muted is None else muted
            backend.set_mute(app_id, target)
            self._focus_muted.discard(app_id)
            self._update_cached(app_id, st[0], target)
            self.volume_changed.emit(app_id, st[0], target, origin)
        elif kind == "query":
            _, app_id, origin = cmd
            if not self._ensure_app(backend, app_id):
                self.app_missing.emit(app_id, origin)
                return
            st = backend.get_volume(app_id)
            if st is None:
                self.app_missing.emit(app_id, origin)
            else:
                self.volume_changed.emit(app_id, st[0], st[1], origin)
        elif kind == "focus":
            keep = cmd[1]
            if keep is None:
                for app_id in list(self._focus_muted):
                    backend.set_mute(app_id, False)
                self._focus_muted.clear()
                self._focus_keep = None
            else:
                self._focus_keep = keep
                self._do_refresh(backend, emit=False)
                self._apply_focus(backend)
            self._do_refresh(backend)
        elif kind == "ducking":
            was = bool(self._duck_settings.get("enabled"))
            self._duck_settings = cmd[1]
            now_on = bool(self._duck_settings.get("enabled"))
            targets = set(self._duck_settings.get("target_apps") or [])
            if was and (not now_on):
                self._restore_ducking(backend)
            else:
                # Si cambian las apps objetivo, devolver su volumen a las que salen
                for app_id in list(self._engine.base):
                    if app_id not in targets:
                        base = self._engine.base.get(app_id)
                        if base is not None:
                            backend.set_volume(app_id, base)
                        self._engine.forget(app_id)
        elif kind == "mic":
            _, muted, origin = cmd
            cur = backend.get_mic_mute()
            if cur is None:
                self._mic = None
                self.mic_changed.emit(None, origin)
                return
            target = (not cur) if muted is None else bool(muted)
            backend.set_mic_mute(target)
            self._mic = backend.get_mic_mute()
            self.mic_changed.emit(self._mic, origin)
        elif kind == "apply":
            _, volumes, origin = cmd
            self._do_refresh(backend, emit=False)
            for app_id, v in volumes.items():
                if app_id not in self._apps:
                    continue
                vol = max(0.0, min(1.0, float(v.get("volume", 1.0))))
                muted = bool(v.get("muted", False))
                # Si el ducking está bajando esta app, su volumen "real" es el de base
                if app_id in self._engine.base:
                    applied = max(0.0, min(1.0, vol * self._engine.multiplier))
                    self._engine.base[app_id] = vol
                    self._engine.applied[app_id] = applied
                    backend.set_volume(app_id, applied)
                else:
                    backend.set_volume(app_id, vol)
                backend.set_mute(app_id, muted)
                self._focus_muted.discard(app_id)
                self._update_cached(app_id, vol, muted)
                self.volume_changed.emit(app_id, vol, muted, origin)
        elif kind == "meters":
            self._meters_wanted = cmd[1]
        elif kind == "refresh":
            self._do_refresh(backend)

    def _update_cached(self, app_id, vol, muted):
        a = self._apps.get(app_id)
        if a:
            a.volume, a.muted = vol, muted

    def _apply_focus(self, backend):
        keep = self._focus_keep
        # Si la app conservada estaba silenciada por nosotros, devolverle el sonido
        if keep in self._focus_muted:
            backend.set_mute(keep, False)
            self._focus_muted.discard(keep)
        for app_id, a in self._apps.items():
            if app_id == keep or app_id == SYSTEM_ID or app_id in self._focus_muted:
                continue
            if not a.muted:
                backend.set_mute(app_id, True)
                a.muted = True
                self._focus_muted.add(app_id)

    def _duck_tick(self, backend, now, dt):
        s = self._duck_settings
        voice = [a for a in s.get("voice_apps") or [] if a in self._apps]
        targets = [a for a in s.get("target_apps") or [] if a in self._apps and a not in voice]
        params = DuckingParams.from_settings(s)
        peaks = backend.peaks(voice) if voice else {}
        voice_peak = max(peaks.values(), default=0.0)
        mult = self._engine.update(now, dt, voice_peak, params)
        if targets:
            current = {}
            for app_id in targets:
                st = backend.get_volume(app_id)
                if st is not None:
                    current[app_id] = st[0]
            for app_id, vol in self._engine.compute(current).items():
                backend.set_volume(app_id, vol)
        state = (self._engine.ducking, round(mult, 2))
        if self._meters_wanted or state != getattr(self, "_last_duck_state", None):
            self._last_duck_state = state
            self.ducking_state.emit(voice_peak, self._engine.ducking, mult)

    def _restore_ducking(self, backend):
        for app_id, vol in self._engine.restore().items():
            try:
                backend.set_volume(app_id, vol)
            except Exception:
                pass
        self.ducking_state.emit(0.0, False, 1.0)

    def _restore_all(self, backend):
        try:
            self._restore_ducking(backend)
        except Exception:
            pass
        for app_id in list(self._focus_muted):
            try:
                backend.set_mute(app_id, False)
            except Exception:
                pass
        self._focus_muted.clear()
