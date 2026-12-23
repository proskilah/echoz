"""Punto de entrada de Echoz."""

from __future__ import annotations

import argparse
import getpass
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import Qt
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from echoz import APP_NAME, __version__, paths
from echoz.config import Settings
from echoz.core import win32
from echoz.i18n import set_language

log = logging.getLogger("echoz")

IDLE_BEFORE_UPDATE = 60.0   # segundos sin pulsar teclas antes de instalar una actualización automática


def setup_logging(debug=False):
    handler = RotatingFileHandler(paths.log_file(), maxBytes=512_000, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if debug else logging.INFO)
    root.addHandler(handler)
    if debug or not getattr(sys, "frozen", False):
        root.addHandler(logging.StreamHandler())

    def excepthook(exc_type, exc, tb):
        logging.getLogger("echoz").critical("Error no controlado", exc_info=(exc_type, exc, tb))
    sys.excepthook = excepthook


def _server_name() -> str:
    try:
        user = getpass.getuser()
    except Exception:
        user = "user"
    return f"echoz-single-instance-{user}"


def notify_existing_instance() -> bool:
    sock = QLocalSocket()
    sock.connectToServer(_server_name())
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return True
    return False


def make_backend_factory(fake: bool):
    if fake or not win32.IS_WINDOWS:
        from echoz.core.audio import FakeAudioBackend
        return FakeAudioBackend
    from echoz.core.audio import WindowsAudioBackend
    return WindowsAudioBackend


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="echoz")
    parser.add_argument("--minimized", action="store_true", help="arrancar en la bandeja")
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--demo", action="store_true", help="audio simulado (para probar la interfaz)")
    parser.add_argument("--updated", action="store_true", help="recién actualizado")
    args, _ = parser.parse_known_args(argv)

    setup_logging(args.debug)
    log.info("Echoz %s iniciando", __version__)
    win32.set_app_user_model_id("proskilah.echoz")
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)

    if notify_existing_instance():
        log.info("Ya hay una instancia abierta; se muestra esa")
        return 0
    QLocalServer.removeServer(_server_name())
    server = QLocalServer()
    server.listen(_server_name())

    # Importar la interfaz después de crear QApplication
    from echoz.core.audio_service import AudioService
    from echoz.core.controller import Controller
    from echoz.core.hotkeys import create_hotkey_service
    from echoz.core.media import MediaService
    from echoz.ui import icons
    from echoz.ui.main_window import MainWindow, apply_theme
    from echoz.ui.osd import OsdWindow
    from echoz.ui.tray import Tray

    settings = Settings().load()
    set_language(settings["language"])
    apply_theme(app, settings)
    app.setWindowIcon(icons.logo_icon())

    fake = args.demo or os.environ.get("ECHOZ_FAKE") == "1"
    from echoz.core.recovery import RecoveryStore
    audio = AudioService(make_backend_factory(fake),
                         RecoveryStore(None if fake else paths.data_dir() / "recovery.json"))
    hotkeys = create_hotkey_service()
    media = MediaService()
    controller = Controller(settings, audio, hotkeys, media)

    osd = OsdWindow(settings)
    controller.osd.connect(osd.show_data)
    controller.osd_hide_volume.connect(osd.hide_volume)

    # Iconos: pasar la ruta del .exe de cada app (sonando ahora o vista antes)
    from echoz.ui.app_icons import provider

    def feed_icons():
        for app_id, entry in controller.history.apps.items():
            provider().remember_exe(app_id, entry.get("exe"), entry.get("name", ""))
        for a in controller.apps.values():
            provider().remember_exe(a.id, a.exe, a.name)
    feed_icons()
    controller.apps_changed.connect(feed_icons)

    def quit_app():
        tray.hide()
        app.quit()

    from PySide6.QtCore import QTimer
    from echoz.core.updates import Updater, can_self_update
    from echoz.i18n import tr
    updater = Updater(app)

    window = MainWindow(controller, osd, quit_app, updates=updater)
    tray = Tray(controller, window.bring_to_front, quit_app)
    window.tray = tray
    tray.show()
    provider().changed.connect(lambda _id: (tray.force_refresh(), controller.state_changed.emit()))

    # Actualizaciones automáticas desde GitHub
    state = {"auto": False}

    def check_now(auto=False):
        state["auto"] = auto
        updater.check()

    def on_available(version, _notes):
        window.refresh_updates()
        if state["auto"] and settings["auto_update"] and can_self_update():
            updater.download()          # se instala solo al terminar
        else:
            tray.showMessage(tr("update.title"), tr("update.available", v=version), icons.logo_icon(), 8000)

    def on_ready(version):
        if state["auto"] and settings["auto_update"]:
            install_when_idle(version)

    def install_when_idle(version):
        # No reiniciar Echoz en mitad de una partida: esperar a 1 min sin tocar el teclado
        import time as _time
        idle = _time.monotonic() - (hotkeys.last_event or 0.0)
        if hotkeys.last_event and idle < IDLE_BEFORE_UPDATE:
            QTimer.singleShot(30_000, lambda: install_when_idle(version))
            return
        tray.showMessage(tr("update.title"), tr("update.installing", v=version), icons.logo_icon(), 3000)
        QTimer.singleShot(3000, lambda: updater.install_and_restart(quit_app, minimized=not window.isVisible()))

    updater.available.connect(on_available)
    updater.ready.connect(on_ready)
    window.check_updates_now = lambda: check_now(False)

    periodic = QTimer(app)
    periodic.setInterval(6 * 3600 * 1000)
    periodic.timeout.connect(lambda: check_now(True) if settings["check_updates"] else None)
    periodic.start()
    if settings["check_updates"]:
        QTimer.singleShot(15_000, lambda: check_now(True))
    if args.updated:
        QTimer.singleShot(1500, lambda: tray.showMessage(tr("update.title"), tr("update.done", v=__version__),
                                                         icons.logo_icon(), 5000))

    def on_new_connection():
        conn = server.nextPendingConnection()
        if conn:
            conn.readyRead.connect(lambda: (conn.readAll(), window.bring_to_front()))
    server.newConnection.connect(on_new_connection)

    app.aboutToQuit.connect(controller.shutdown)
    controller.start()

    if not (args.minimized or settings["start_minimized"]):
        window.show()

    code = app.exec()
    log.info("Echoz cerrado (%s)", code)
    return code
