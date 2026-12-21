"""Motor de ducking: baja el volumen de unas apps (música) cuando otras (voz) suenan.

Es lógica pura, sin Windows, para poder probarla. El servicio de audio le pasa el
pico de las apps de voz y los volúmenes actuales de las apps objetivo, y aplica lo
que devuelve.

Respeta los cambios manuales: si mientras está atenuado subes o bajas la música
a mano, ese nuevo valor pasa a ser el volumen "base" al que se recupera.
"""

from __future__ import annotations

from dataclasses import dataclass, field

MANUAL_CHANGE_EPS = 0.015   # diferencia que se considera cambio manual del usuario
APPLY_EPS = 0.002           # no reescribir el volumen por cambios menores


@dataclass
class DuckingParams:
    reduce_to: float = 0.3
    threshold: float = 0.05
    attack: float = 0.15
    release: float = 1.2
    hold: float = 0.6

    @classmethod
    def from_settings(cls, d: dict) -> "DuckingParams":
        return cls(
            reduce_to=float(d.get("reduce_to", 0.3)),
            threshold=float(d.get("threshold", 0.05)),
            attack=float(d.get("attack", 0.15)),
            release=float(d.get("release", 1.2)),
            hold=float(d.get("hold", 0.6)),
        )


@dataclass
class DuckingEngine:
    multiplier: float = 1.0
    ducking: bool = False                       # hay voz (o estamos en "hold")
    last_voice_at: float = float("-inf")
    base: dict[str, float] = field(default_factory=dict)
    applied: dict[str, float] = field(default_factory=dict)

    def update(self, now: float, dt: float, voice_peak: float, p: DuckingParams) -> float:
        """Actualiza el multiplicador suavizado y lo devuelve."""
        if voice_peak > p.threshold:
            self.last_voice_at = now
            self.ducking = True
        elif self.ducking and now - self.last_voice_at > p.hold:
            self.ducking = False

        target = max(0.0, min(1.0, p.reduce_to)) if self.ducking else 1.0
        if self.multiplier > target:
            step = dt / max(0.01, p.attack)
            self.multiplier = max(target, self.multiplier - step)
        elif self.multiplier < target:
            step = dt / max(0.01, p.release)
            self.multiplier = min(target, self.multiplier + step)
        return self.multiplier

    def compute(self, current: dict[str, float]) -> dict[str, float]:
        """Recibe {app: volumen actual} y devuelve {app: volumen nuevo} a aplicar."""
        out = {}
        m = self.multiplier
        for app, vol in current.items():
            last = self.applied.get(app)
            if app not in self.base or last is None:
                # Primera vez que la vemos: su volumen actual es el del usuario
                self.base[app] = vol
            elif abs(vol - last) > MANUAL_CHANGE_EPS:
                # El usuario cambió el volumen mientras lo controlábamos: nueva base
                self.base[app] = min(1.0, vol / m) if m > 0.01 else vol
            new = max(0.0, min(1.0, self.base[app] * m))
            if last is None or abs(new - last) > APPLY_EPS or abs(new - vol) > APPLY_EPS:
                out[app] = new
            self.applied[app] = new
        return out

    def restore(self) -> dict[str, float]:
        """Volúmenes originales para restaurar al desactivar o cerrar."""
        out = dict(self.base)
        self.reset()
        return out

    def forget(self, app: str) -> None:
        self.base.pop(app, None)
        self.applied.pop(app, None)

    def reset(self) -> None:
        self.multiplier = 1.0
        self.ducking = False
        self.last_voice_at = float("-inf")
        self.base.clear()
        self.applied.clear()
