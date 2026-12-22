"""Control y seguimiento multimedia (play/pausa, siguiente, anterior, canción actual).

Control, por orden de preferencia:
1. API oficial de Windows (System Media Transport Controls) dirigida a la app
   elegida (p. ej. Spotify), aunque no sea la que tiene el foco.
2. Si no está disponible: tecla multimedia simulada con SendInput y la marca de
   tecla extendida (lo que faltaba en v7).

Seguimiento: un vigilante consulta cada segundo la sesión multimedia y avisa de:
- cambio de canción (al saltarla tú o cuando termina sola), con la portada,
- play / pausa.
Cada aviso es una opción independiente.
"""

from __future__ import annotations

import asyncio
import logging
import threading
import time

from PySide6.QtCore import QObject, Signal

from echoz.core import keys, win32

log = logging.getLogger(__name__)

ACTIONS = {
    "media_play_pause": ("try_toggle_play_pause_async", keys.VK_MEDIA_PLAY_PAUSE),
    "media_next": ("try_skip_next_async", keys.VK_MEDIA_NEXT),
    "media_prev": ("try_skip_previous_async", keys.VK_MEDIA_PREV),
}

PLAYING, PAUSED = 4, 5     # GlobalSystemMediaTransportControlsSessionPlaybackStatus
POLL_IDLE = 1.0
POLL_FAST = 0.25           # justo después de pulsar un atajo multimedia
FAST_WINDOW = 3.0
MAX_COVER = 2_000_000


def session_app_id(aumid: str | None) -> str:
    """'Spotify.exe' / 'SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify' -> 'spotify'."""
    a = (aumid or "").lower()
    if "!" in a:
        a = a.split("!")[-1]
    if a.endswith(".exe"):
        a = a[:-4]
    return a.split("\\")[-1].split(".")[0] if "\\" in a else a


def session_matches(aumid: str | None, target: str | None) -> bool:
    a = (aumid or "").lower().replace(".exe", "")
    return bool(target) and target.lower() in a


class MediaService(QObject):
    track = Signal(dict)       # {"app", "title", "artist", "cover": bytes | None}
    playback = Signal(dict)    # {"app", "playing", "title", "artist", "cover"}
    done = Signal(str, bool)   # acción, ok

    def __init__(self, parent=None):
        super().__init__(parent)
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._smtc_ok = None
        self._mgr = None
        self._watch = False
        self._target: str | None = None
        self._fast_until = 0.0
        self._last: dict | None = None   # último estado visto
        self._watch_task = None

    # -- ciclo de vida ---------------------------------------------------------
    def start(self):
        if self._thread:
            return
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, name="echoz-media", daemon=True)
        self._thread.start()

    def stop(self):
        """Para el vigilante y el bucle sin dejar tareas a medias (antes salía
        "Task was destroyed but it is pending!" en el registro al cerrar)."""
        self._watch = False
        loop = self._loop
        if loop is None:
            return

        async def _shutdown():
            task = self._watch_task
            if task is not None and not task.done():
                task.cancel()
                try:
                    await task
                except BaseException:
                    pass

        try:
            asyncio.run_coroutine_threadsafe(_shutdown(), loop).result(timeout=1.5)
        except Exception:
            pass
        loop.call_soon_threadsafe(loop.stop)
        if self._thread:
            self._thread.join(1.5)
        self._thread = None
        self._loop = None

    def _submit(self, coro):
        if self._loop is None:
            self.start()
        return asyncio.run_coroutine_threadsafe(coro, self._loop)

    # -- API pública -------------------------------------------------------------
    def run(self, action: str, target: str | None, fallback_target: str | None = None) -> None:
        """target: id de app ("spotify") o None para la sesión actual de Windows."""
        if action not in ACTIONS:
            return
        self._fast_until = time.monotonic() + FAST_WINDOW
        self._submit(self._run(action, target, fallback_target))

    def watch(self, enabled: bool, target: str | None = None) -> None:
        """Activa/desactiva el vigilante de canción y play/pausa."""
        self._target = target
        if enabled == self._watch:
            return
        self._watch = enabled
        if enabled and win32.IS_WINDOWS:
            self._last = None
            self._submit(self._start_watch())

    # -- implementación -------------------------------------------------------------
    async def _manager(self):
        if self._mgr is not None:
            return self._mgr
        if self._smtc_ok is False or not win32.IS_WINDOWS:
            return None
        try:
            from winrt.windows.media.control import (
                GlobalSystemMediaTransportControlsSessionManager as Manager,
            )
            self._mgr = await Manager.request_async()
            self._smtc_ok = True
            return self._mgr
        except Exception:
            log.warning("Control multimedia de Windows no disponible; se usarán teclas simuladas", exc_info=True)
            self._smtc_ok = False
            return None

    def _pick_session(self, mgr, *targets):
        try:
            sessions = list(mgr.get_sessions())
        except Exception:
            sessions = []
        for t in targets:
            if t:
                s = next((s for s in sessions if session_matches(s.source_app_user_model_id, t)), None)
                if s is not None:
                    return s
        try:
            return mgr.get_current_session()
        except Exception:
            return None

    async def _run(self, action, target, fallback_target):
        method, vk = ACTIONS[action]
        ok = False
        mgr = await self._manager()
        if mgr is not None:
            try:
                session = self._pick_session(mgr, target, fallback_target)
                if session is not None:
                    ok = bool(await getattr(session, method)())
            except Exception:
                log.debug("SMTC falló", exc_info=True)
                ok = False
        if not ok:
            ok = win32.send_key(vk)
        self.done.emit(action, ok)

    async def _start_watch(self):
        if self._watch_task is not None and not self._watch_task.done():
            return
        self._watch_task = asyncio.ensure_future(self._watch_loop())

    async def _snapshot(self, mgr):
        session = self._pick_session(mgr, self._target)
        if session is None:
            return None
        try:
            info = session.get_playback_info()
            status = int(info.playback_status) if info is not None else 0
        except Exception:
            status = 0
        title = artist = ""
        props = None
        try:
            props = await session.try_get_media_properties_async()
            if props is not None:
                title, artist = props.title or "", props.artist or ""
        except Exception:
            pass
        return {"session": session, "props": props, "app": session_app_id(session.source_app_user_model_id),
                "status": status, "title": title, "artist": artist}

    async def _cover(self, props) -> bytes | None:
        """Portada del álbum en bytes (PNG/JPEG), o None."""
        try:
            ref = props.thumbnail if props is not None else None
            if ref is None:
                return None
            from winrt.windows.storage.streams import DataReader, InputStreamOptions
            stream = await ref.open_read_async()
            size = int(stream.size)
            if size <= 0 or size > MAX_COVER:
                return None
            reader = DataReader(stream.get_input_stream_at(0))
            reader.input_stream_options = InputStreamOptions.READ_AHEAD
            await reader.load_async(size)
            buf = bytearray(size)
            reader.read_bytes(buf)
            return bytes(buf)
        except Exception:
            log.debug("Sin portada", exc_info=True)
            return None

    async def _watch_loop(self):
        while self._watch:
            try:
                mgr = await self._manager()
                if mgr is None:
                    return
                snap = await self._snapshot(mgr)
                if snap is not None:
                    await self._compare(snap)
            except Exception:
                log.debug("Vigilante multimedia", exc_info=True)
            fast = time.monotonic() < self._fast_until
            await asyncio.sleep(POLL_FAST if fast else POLL_IDLE)

    async def _compare(self, snap):
        last = self._last
        stable = snap["status"] if snap["status"] in (PLAYING, PAUSED) else (last or {}).get("status")
        cur = {"app": snap["app"], "title": snap["title"], "artist": snap["artist"], "status": stable}
        self._last = cur
        if last is None or last["app"] != cur["app"]:
            return   # primera vez o cambió de app: solo tomar referencia
        if cur["title"] and (cur["title"], cur["artist"]) != (last["title"], last["artist"]):
            cover = await self._cover(snap["props"])
            self.track.emit({"app": cur["app"], "title": cur["title"], "artist": cur["artist"], "cover": cover})
        elif stable in (PLAYING, PAUSED) and last.get("status") in (PLAYING, PAUSED) and stable != last["status"]:
            cover = await self._cover(snap["props"])
            self.playback.emit({"app": cur["app"], "playing": stable == PLAYING, "title": cur["title"],
                                "artist": cur["artist"], "cover": cover})
