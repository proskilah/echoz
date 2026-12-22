"""Acceso a las sesiones de audio por aplicación.

`WindowsAudioBackend` recorre las sesiones de TODAS las salidas activas, no solo la
predeterminada. Con SteelSeries Sonar (o VB-Cable, etc.) cada app suena por un
dispositivo virtual distinto ("Sonar - Gaming", "Sonar - Media"...), y por eso
controlar solo el dispositivo por defecto no encuentra a Spotify o Discord.

Todos los métodos deben llamarse desde el MISMO hilo (el del servicio de audio),
porque los objetos COM no se comparten entre hilos.
"""

from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass, field

from echoz.config import app_id_from_name
from echoz.core import win32

log = logging.getLogger(__name__)

SYSTEM_ID = "system"


_GENERIC_DESCRIPTIONS = ("operating system", "application", "launcher", "host process", "setup")


def nice_name(description: str | None, process_name: str) -> str:
    """Nombre legible: la descripción del .exe si es útil; si no, el nombre del proceso.

    Algunos .exe traen descripciones inútiles ("Microsoft® Windows® Operating System").
    """
    d = (description or "").replace("®", "").replace("™", "").replace("©", "").strip()
    d = " ".join(d.split())
    if d and len(d) <= 40 and not any(g in d.lower() for g in _GENERIC_DESCRIPTIONS):
        return d
    base = process_name[:-4] if process_name.lower().endswith(".exe") else process_name
    return base[:1].upper() + base[1:]


@dataclass
class AppAudio:
    id: str
    name: str
    exe: str | None = None
    volume: float = 1.0
    muted: bool = False
    active: bool = False             # alguna sesión está reproduciendo ahora
    devices: list[str] = field(default_factory=list)

    def signature(self):
        return (self.id, self.name, round(self.volume, 3), self.muted, self.active, tuple(self.devices))


class AudioBackend:
    """Interfaz común (Windows real / simulada)."""

    def refresh(self) -> list[AppAudio]:
        raise NotImplementedError

    def get_volume(self, app_id: str) -> tuple[float, bool] | None:
        raise NotImplementedError

    def set_volume(self, app_id: str, volume: float) -> bool:
        raise NotImplementedError

    def set_mute(self, app_id: str, muted: bool) -> bool:
        raise NotImplementedError

    def peaks(self, app_ids=None) -> dict[str, float]:
        raise NotImplementedError

    def app_ids(self) -> list[str]:
        raise NotImplementedError

    # Micrófono (dispositivo de grabación predeterminado). None = no hay micrófono.
    def get_mic_mute(self) -> bool | None:
        return None

    def set_mic_mute(self, muted: bool) -> bool:
        return False

    def close(self) -> None:
        pass


# ---------------------------------------------------------------------------
# Windows
# ---------------------------------------------------------------------------

class _Session:
    __slots__ = ("key", "app_id", "ctl2", "device", "active", "_vol", "_meter")

    def __init__(self, key, app_id, ctl2, device, active):
        self.key = key
        self.app_id = app_id
        self.ctl2 = ctl2
        self.device = device
        self.active = active
        self._vol = None
        self._meter = None

    @property
    def vol(self):
        if self._vol is None:
            from pycaw.pycaw import ISimpleAudioVolume
            self._vol = self.ctl2.QueryInterface(ISimpleAudioVolume)
        return self._vol

    @property
    def meter(self):
        if self._meter is None:
            from pycaw.pycaw import IAudioMeterInformation
            self._meter = self.ctl2.QueryInterface(IAudioMeterInformation)
        return self._meter


class WindowsAudioBackend(AudioBackend):
    def __init__(self):
        import comtypes
        from pycaw.pycaw import IMMDeviceEnumerator

        clsid = comtypes.GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}")  # CLSID_MMDeviceEnumerator
        self._comtypes = comtypes
        comtypes.CoInitialize()
        self._enum = comtypes.CoCreateInstance(clsid, IMMDeviceEnumerator, comtypes.CLSCTX_INPROC_SERVER)
        self._managers: dict[str, object] = {}     # id de dispositivo -> IAudioSessionManager2
        self._device_names: dict[str, str] = {}
        self._proc_cache: dict[int, tuple[float, str, str | None, str]] = {}
        self._sessions: dict[str, list[_Session]] = {}
        self._names: dict[str, str] = {}
        self._exes: dict[str, str | None] = {}

    # -- helpers ------------------------------------------------------------
    def _device_name(self, dev, dev_id: str) -> str:
        name = self._device_names.get(dev_id)
        if name is None:
            try:
                from pycaw.pycaw import AudioUtilities
                name = AudioUtilities.CreateDevice(dev).FriendlyName or ""
            except Exception:
                name = ""
            self._device_names[dev_id] = name
        return name

    def _manager(self, dev, dev_id: str):
        mgr = self._managers.get(dev_id)
        if mgr is None:
            from pycaw.pycaw import IAudioSessionManager2
            iface = dev.Activate(IAudioSessionManager2._iid_, self._comtypes.CLSCTX_ALL, None)
            mgr = iface.QueryInterface(IAudioSessionManager2)
            self._managers[dev_id] = mgr
        return mgr

    def _process_info(self, pid: int) -> tuple[str, str | None, str]:
        """(id, exe, nombre visible) de un proceso, con caché."""
        import psutil
        cached = self._proc_cache.get(pid)
        try:
            p = psutil.Process(pid)
            ctime = p.create_time()
            if cached and cached[0] == ctime:
                return cached[1], cached[2], cached[3]
            pname = p.name()
            try:
                exe = p.exe()
            except (psutil.AccessDenied, OSError):
                exe = None
        except Exception:
            return f"pid{pid}", None, f"PID {pid}"
        app_id = app_id_from_name(pname)
        nice = nice_name(win32.file_description(exe) if exe else None, pname)
        self._proc_cache[pid] = (ctime, app_id, exe, nice)
        return app_id, exe, nice

    # -- API ----------------------------------------------------------------
    def refresh(self) -> list[AppAudio]:
        from pycaw.constants import DEVICE_STATE, EDataFlow
        from pycaw.pycaw import IAudioSessionControl2

        sessions: dict[str, list[_Session]] = {}
        names: dict[str, str] = {}
        exes: dict[str, str | None] = {}
        live_devices = set()

        coll = self._enum.EnumAudioEndpoints(EDataFlow.eRender.value, DEVICE_STATE.ACTIVE.value)
        for i in range(coll.GetCount()):
            try:
                dev = coll.Item(i)
                dev_id = dev.GetId()
                live_devices.add(dev_id)
                dev_name = self._device_name(dev, dev_id)
                mgr = self._manager(dev, dev_id)
                se = mgr.GetSessionEnumerator()
                count = se.GetCount()
            except Exception:
                log.debug("No se pudo leer un dispositivo", exc_info=True)
                continue
            for j in range(count):
                try:
                    ctl = se.GetSession(j)
                    if ctl is None:
                        continue
                    ctl2 = ctl.QueryInterface(IAudioSessionControl2)
                    state = ctl2.GetState()
                    if state == 2:  # AudioSessionStateExpired
                        continue
                    pid = ctl2.GetProcessId()
                    if pid == 0:
                        app_id, exe, nice = SYSTEM_ID, None, "Sonidos del sistema"
                    else:
                        app_id, exe, nice = self._process_info(pid)
                    try:
                        key = ctl2.GetSessionInstanceIdentifier()
                    except Exception:
                        key = f"{dev_id}:{pid}:{j}"
                    sessions.setdefault(app_id, []).append(_Session(key, app_id, ctl2, dev_name, state == 1))
                    names.setdefault(app_id, nice)
                    if exe:
                        exes[app_id] = exe
                except Exception:
                    log.debug("Sesión ilegible", exc_info=True)
                    continue

        # Olvidar dispositivos desconectados
        for dev_id in list(self._managers):
            if dev_id not in live_devices:
                self._managers.pop(dev_id, None)

        self._sessions, self._names, self._exes = sessions, names, exes
        out = []
        for app_id, ss in sessions.items():
            st = self.get_volume(app_id) or (1.0, False)
            devices = sorted({s.device for s in ss if s.device})
            out.append(AppAudio(app_id, names.get(app_id, app_id), exes.get(app_id), st[0], st[1],
                                any(s.active for s in ss), devices))
        return out

    def app_ids(self) -> list[str]:
        return list(self._sessions)

    def get_volume(self, app_id: str):
        vols, mutes = [], []
        for s in self._sessions.get(app_id, []):
            try:
                vols.append(float(s.vol.GetMasterVolume()))
                mutes.append(bool(s.vol.GetMute()))
            except Exception:
                continue
        if not vols:
            return None
        return max(vols), all(mutes)

    def set_volume(self, app_id: str, volume: float) -> bool:
        volume = max(0.0, min(1.0, float(volume)))
        ok = False
        for s in self._sessions.get(app_id, []):
            try:
                s.vol.SetMasterVolume(volume, None)
                ok = True
            except Exception:
                continue
        return ok

    def set_mute(self, app_id: str, muted: bool) -> bool:
        ok = False
        for s in self._sessions.get(app_id, []):
            try:
                s.vol.SetMute(1 if muted else 0, None)
                ok = True
            except Exception:
                continue
        return ok

    def peaks(self, app_ids=None) -> dict[str, float]:
        out = {}
        for app_id in (app_ids if app_ids is not None else self._sessions):
            best = 0.0
            for s in self._sessions.get(app_id, []):
                try:
                    best = max(best, float(s.meter.GetPeakValue()))
                except Exception:
                    continue
            out[app_id] = best
        return out

    def _mic_endpoints(self) -> list:
        """Volumen de los micrófonos predeterminados (normal y de comunicaciones).

        Con Sonar / Discord / Teams pueden ser dispositivos distintos: se silencian ambos.
        """
        from pycaw.constants import EDataFlow, ERole
        from pycaw.pycaw import IAudioEndpointVolume

        out, seen = [], set()
        for role in (ERole.eConsole, ERole.eCommunications):
            try:
                dev = self._enum.GetDefaultAudioEndpoint(EDataFlow.eCapture.value, role.value)
                dev_id = dev.GetId()
            except Exception:
                continue          # no hay micrófono
            if dev_id in seen:
                continue
            seen.add(dev_id)
            try:
                iface = dev.Activate(IAudioEndpointVolume._iid_, self._comtypes.CLSCTX_ALL, None)
                out.append(iface.QueryInterface(IAudioEndpointVolume))
            except Exception:
                log.debug("No se pudo abrir el micrófono", exc_info=True)
        return out

    def get_mic_mute(self):
        states = []
        for ep in self._mic_endpoints():
            try:
                states.append(bool(ep.GetMute()))
            except Exception:
                continue
        return all(states) if states else None

    def set_mic_mute(self, muted: bool) -> bool:
        ok = False
        for ep in self._mic_endpoints():
            try:
                ep.SetMute(1 if muted else 0, None)
                ok = True
            except Exception:
                continue
        return ok

    def close(self) -> None:
        self._sessions.clear()
        self._managers.clear()
        self._enum = None
        try:
            self._comtypes.CoUninitialize()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Simulado (para tests y para previsualizar la interfaz fuera de Windows)
# ---------------------------------------------------------------------------

class FakeAudioBackend(AudioBackend):
    def __init__(self, apps=None):
        apps = apps or [
            ("spotify", "Spotify", 0.45, ["SteelSeries Sonar - Media"]),
            ("discord", "Discord", 0.80, ["SteelSeries Sonar - Chat"]),
            ("valorant", "VALORANT", 0.70, ["SteelSeries Sonar - Gaming"]),
            ("chrome", "Google Chrome", 0.35, ["Speakers (Realtek)"]),
            (SYSTEM_ID, "Sonidos del sistema", 0.60, ["Speakers (Realtek)"]),
        ]
        self._apps = {a[0]: AppAudio(a[0], a[1], None, a[2], False, True, list(a[3])) for a in apps}
        self._t0 = time.monotonic()
        self.calls: list[tuple] = []
        self.mic_muted: bool | None = False   # None = sin micrófono

    def refresh(self):
        return [AppAudio(**vars(a)) for a in self._apps.values()]

    def app_ids(self):
        return list(self._apps)

    def get_volume(self, app_id):
        a = self._apps.get(app_id)
        return (a.volume, a.muted) if a else None

    def set_volume(self, app_id, volume):
        self.calls.append(("set_volume", app_id, round(volume, 4)))
        a = self._apps.get(app_id)
        if a:
            a.volume = max(0.0, min(1.0, volume))
        return a is not None

    def set_mute(self, app_id, muted):
        self.calls.append(("set_mute", app_id, muted))
        a = self._apps.get(app_id)
        if a:
            a.muted = muted
        return a is not None

    def get_mic_mute(self):
        return self.mic_muted

    def set_mic_mute(self, muted):
        self.calls.append(("set_mic_mute", muted))
        if self.mic_muted is None:
            return False
        self.mic_muted = bool(muted)
        return True

    def add_app(self, app_id, name, volume=1.0):
        """Simula que se abre una app (tests)."""
        self._apps[app_id] = AppAudio(app_id, name, None, volume, False, True, ["Speakers (Realtek)"])

    def remove_app(self, app_id):
        self._apps.pop(app_id, None)

    def peaks(self, app_ids=None):
        t = time.monotonic() - self._t0
        out = {}
        for i, app_id in enumerate(app_ids if app_ids is not None else self._apps):
            a = self._apps.get(app_id)
            if not a or a.muted:
                out[app_id] = 0.0
                continue
            v = abs(math.sin(t * (1.3 + i * 0.7))) * 0.6 * a.volume
            if app_id == "discord":
                v = 0.5 if (t % 6) < 2.5 else 0.01
            out[app_id] = v
        return out
