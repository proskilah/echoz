"""Prueba real (CI, Windows) del reinicio tras actualizar con el Echoz.exe compilado.

Reproduce lo que pasa al auto-actualizar:
  1. Arranca dist/Echoz.exe y copia el entorno de su proceso Python (el que lanzaría el
     script de actualización), con las variables _PYI_* que apuntan a su carpeta _MEIxxxx.
  2. Cierra Echoz: PyInstaller borra esa carpeta temporal.
  3. Lanza un Echoz.exe nuevo con ese entorno tal cual  -> debería fallar ("Failed to load Python DLL").
  4. Lo lanza con updates.clean_env()                  -> tiene que arrancar.

Uso: python tools/check_frozen_restart.py dist/Echoz.exe
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from echoz.core.updates import clean_env  # noqa: E402

EXE = Path(sys.argv[1] if len(sys.argv) > 1 else "dist/Echoz.exe").resolve()


def started(data_dir: Path, timeout: float) -> bool:
    log = data_dir / "echoz.log"
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if log.exists() and "iniciando" in log.read_text(encoding="utf-8", errors="replace"):
            return True
        time.sleep(0.5)
    return False


def kill_all():
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() == "echoz.exe":
            try:
                p.kill()
            except psutil.Error:
                pass
    time.sleep(1.5)


def launch(env: dict) -> tuple[subprocess.Popen, Path]:
    data = Path(tempfile.mkdtemp(prefix="echoz-ci-"))
    env = dict(env, ECHOZ_DATA_DIR=str(data))
    return subprocess.Popen([str(EXE), "--minimized", "--demo"], env=env), data


def main() -> int:
    kill_all()
    boot, data = launch(dict(os.environ))
    assert started(data, 40), "El Echoz.exe compilado no arranca"
    child = next((c for c in psutil.Process(boot.pid).children(recursive=True)), None)
    assert child is not None, "No se encontró el proceso de Python de Echoz"
    inherited = child.environ()
    pyi = {k: v for k, v in inherited.items() if k.upper().startswith(("_PYI", "_MEI"))}
    print("Variables de PyInstaller en el proceso:", sorted(pyi))
    meipass = next((v for k, v in pyi.items() if "_MEI" in v.upper()), None)
    print("Carpeta temporal:", meipass)

    # Cerrar como al actualizar: termina Python y el cargador borra la carpeta _MEI
    child.kill()
    boot.wait(20)
    time.sleep(1.0)
    if meipass:
        print("¿Carpeta temporal borrada?", not Path(meipass).exists())

    p, data = launch(inherited)
    broken = not started(data, 15)
    print("Con el entorno heredado (antes del arreglo):", "FALLA (bug reproducido)" if broken else "arranca")
    kill_all()

    p, data = launch(clean_env(inherited, meipass))
    ok = started(data, 40)
    print("Con clean_env():", "ARRANCA" if ok else "FALLA")
    kill_all()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
