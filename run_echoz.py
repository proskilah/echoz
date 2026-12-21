"""Lanzador (lo usa PyInstaller para generar Echoz.exe)."""

from echoz.app import main

if __name__ == "__main__":
    raise SystemExit(main())
