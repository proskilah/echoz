"""Control multimedia (play/pausa, siguiente, anterior).

Orden de preferencia:
1. API oficial de Windows (System Media Transport Controls) dirigida a la app
   elegida (p. ej. Spotify), aunque no sea la que tiene el foco. Además devuelve el
   título de la canción para mostrarlo en el OSD.
2. Si no está disponible: pulsación simulada de la tecla multimedia con SendInput y
   la marca de tecla extendida (lo que faltaba en v7).
"""

from __future__ import annotations

import asyncio
import logging
import threading

from PySide6.QtCore import QObject, Signal

from echoz.core import keys, win32

log = logging.getLogger(__name__)

ACTIONS = {
    "media_play_pause": ("try_toggle_play_pause_async", keys.VK_MEDIA_PLAY_PAUSE),
    "media_next": ("try_skip_next_async", keys.VK_MEDIA_NEXT),
    "media_prev": ("try_skip_previous_async", keys.VK_MEDIA_PREV),
}


def _session_matches(app_user_model_id: str, target: str) -> bool:
    aumid = (app_user_model_id or "").lower()
    return bool(target) and target in aumid.replace(".exe", "")


class MediaService(QObject):
    track = Signal(str, str, str)    # app, título, artista
    done = Signal(str, bool)         # acción, ok

    def __init__(self, parent=None):
        super().__init__(parent)
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._smtc_ok = None

    def start(self):
        if self._thread:
            return
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, name="echoz-media", daemon=True)
        self._thread.start()

    def stop(self):
        if self._loop:
            self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread = None

    def run(self, action: str, target: str | None, fallback_target: str | None = None) -> None:
        """target: id de app ("spotify") o None para la sesión actual de Windows."""
        if action not in ACTIONS:
            return
        if self._loop is None:
            self.start()
        asyncio.run_coroutine_threadsafe(self._run(action, target, fallback_target), self._loop)

    async def _manager(self):
        if self._smtc_ok is False or not win32.IS_WINDOWS:
            return None
        try:
            from winrt.windows.media.control import (
                GlobalSystemMediaTransportControlsSessionManager as Manager,
            )
            mgr = await Manager.request_async()
            self._smtc_ok = True
            return mgr
        except Exception:
            log.warning("Control multimedia de Windows no disponible; se usarán teclas simuladas", exc_info=True)
            self._smtc_ok = False
            return None

    async def _run(self, action, target, fallback_target):
        method, vk = ACTIONS[action]
        ok = False
        session = None
        mgr = await self._manager()
        if mgr is not None:
            try:
                sessions = list(mgr.get_sessions())
                for t in (target, fallback_target):
                    if t and session is None:
                        session = next((s for s in sessions if _session_matches(s.source_app_user_model_id, t)), None)
                if session is None:
                    session = mgr.get_current_session()
                if session is not None:
                    ok = bool(await getattr(session, method)())
            except Exception:
                log.debug("SMTC falló", exc_info=True)
                ok = False
        if not ok:
            ok = win32.send_key(vk)
        self.done.emit(action, ok)

        if ok and session is not None and action != "media_play_pause":
            await asyncio.sleep(0.7)  # dar tiempo a que cambie la canción
            try:
                props = await session.try_get_media_properties_async()
                if props and props.title:
                    app = (session.source_app_user_model_id or "").replace(".exe", "")
                    self.track.emit(app, props.title, props.artist or "")
            except Exception:
                log.debug("No se pudo leer la canción", exc_info=True)
