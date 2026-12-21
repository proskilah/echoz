"""Página Ajustes."""

from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QMessageBox, QPushButton, QVBoxLayout, QWidget

from echoz import REPO_URL, __version__, paths
from echoz.i18n import tr
from echoz.ui import icons
from echoz.ui.widgets import Card, PageHeader, Segmented, SettingRow, ToggleSwitch, divider, label


class SettingsPage(QWidget):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.c = controller
        s = controller.settings
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        lay.addWidget(PageHeader(tr("set.title"), tr("set.sub")))

        if s.migrated:
            note = Card(obj="cardSelected")
            note.lay.addWidget(label(tr("set.migrated"), "h3"))
            lay.addWidget(note)

        start = Card()
        start.lay.addWidget(label(tr("set.startup"), "h2"))
        for i, key in enumerate(("start_with_windows", "start_minimized", "close_to_tray", "enabled_on_start")):
            if i:
                start.lay.addWidget(divider())
            sw = ToggleSwitch(s[key])
            sw.toggled.connect(lambda on, k=key: controller.update("", k, on))
            start.lay.addWidget(SettingRow(tr(f"set.{key}"), "", sw))
        lay.addWidget(start)

        look = Card()
        look.lay.addWidget(label(tr("set.look"), "h2"))
        lang = Segmented([("es", "Español"), ("en", "English")], s["language"])
        lang.changed.connect(lambda v: controller.update("", "language", v))
        look.lay.addWidget(SettingRow(tr("set.language"), "", lang))
        look.lay.addWidget(divider())
        th = Segmented([("dark", tr("set.theme.dark")), ("light", tr("set.theme.light"))], s["theme"])
        th.changed.connect(lambda v: controller.update("", "theme", v))
        look.lay.addWidget(SettingRow(tr("set.theme"), "", th))
        lay.addWidget(look)

        auto = Card()
        auto.lay.addWidget(label(tr("set.auto"), "h2"))
        ae = s["auto_enable"]
        self.auto_sw = ToggleSwitch(ae["enabled"])
        self.auto_sw.toggled.connect(lambda on: controller.set_auto_enable(enabled=on))
        auto.lay.addWidget(SettingRow(tr("set.auto.enable"), tr("set.auto.enable.d"), self.auto_sw))
        auto.lay.addWidget(divider())
        from echoz.ui.pages.ducking import AppChips
        self.auto_apps = AppChips(controller, ae["apps"])
        self.auto_apps.changed.connect(lambda apps: controller.set_auto_enable(apps=apps))
        auto.lay.addWidget(label(tr("set.auto.apps"), "h3"))
        auto.lay.addWidget(self.auto_apps)
        lay.addWidget(auto)
        controller.settings_changed.connect(self._auto_changed)

        self.updates_card = UpdatesCard(controller, parent)
        lay.addWidget(self.updates_card)

        backup = Card()
        brow = QHBoxLayout()
        bt = QVBoxLayout()
        bt.setSpacing(2)
        bt.addWidget(label(tr("set.backup"), "h2"))
        bt.addWidget(label(tr("set.backup.d"), "muted", wrap=True))
        brow.addLayout(bt, 1)
        exp = QPushButton(tr("set.export"))
        exp.setIcon(icons.icon("download", size=16))
        exp.setCursor(Qt.CursorShape.PointingHandCursor)
        exp.clicked.connect(self._export)
        imp = QPushButton(tr("set.import"))
        imp.setIcon(icons.icon("upload", size=16))
        imp.setCursor(Qt.CursorShape.PointingHandCursor)
        imp.clicked.connect(self._import)
        brow.addWidget(exp)
        brow.addWidget(imp)
        backup.lay.addLayout(brow)
        lay.addWidget(backup)

        about = Card()
        row = QHBoxLayout()
        logo = label("")
        logo.setPixmap(icons.logo_pixmap(44))
        row.addWidget(logo)
        txt = QVBoxLayout()
        txt.setSpacing(0)
        txt.addWidget(label("Echoz", "h2"))
        txt.addWidget(label(tr("set.version", v=__version__), "muted"))
        row.addLayout(txt, 1)
        gh = QPushButton(tr("set.github"))
        gh.setIcon(icons.icon("github", size=16))
        gh.setCursor(Qt.CursorShape.PointingHandCursor)
        gh.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(REPO_URL)))
        fold = QPushButton(tr("set.open_folder"))
        fold.setIcon(icons.icon("folder", size=16))
        fold.setCursor(Qt.CursorShape.PointingHandCursor)
        fold.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(paths.data_dir()))))
        row.addWidget(fold)
        row.addWidget(gh)

        about.lay.addWidget(label(tr("set.about"), "h2"))
        about.lay.addLayout(row)
        lay.addWidget(about)
        lay.addStretch(1)


    def _auto_changed(self, what):
        if what != "auto_enable":
            return
        ae = self.c.settings["auto_enable"]
        self.auto_sw.blockSignals(True)
        self.auto_sw.setChecked(ae["enabled"])
        self.auto_sw.blockSignals(False)
        if ae["apps"] != self.auto_apps.apps:
            self.auto_apps.set_apps(ae["apps"])

    def _export(self):
        import datetime
        default = str(paths.data_dir().parent / f"echoz-backup-{datetime.date.today():%Y-%m-%d}.json")
        path, _ = QFileDialog.getSaveFileName(self, tr("set.export").rstrip("…"), default, f"{tr('common.json')} (*.json)")
        if not path:
            return
        try:
            self.c.export_settings(path)
            self.window().toast(tr("set.export.done"))
        except OSError as e:
            self.window().toast(str(e))

    def _import(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("set.import").rstrip("…"), str(paths.data_dir().parent),
                                              f"{tr('common.json')} (*.json)")
        if not path:
            return
        if QMessageBox.question(self, tr("set.import").rstrip("…"), tr("set.import.confirm")) != QMessageBox.StandardButton.Yes:
            return
        try:
            self.c.import_settings(path)
        except ValueError:
            self.window().toast(tr("set.import.error"))
            return
        self.window().toast(tr("set.import.done"))


class UpdatesCard(Card):
    """Buscar e instalar actualizaciones desde la app."""

    def __init__(self, controller, window):
        super().__init__()
        self.c = controller
        self.window_ = window
        s = controller.settings
        top = QHBoxLayout()
        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addWidget(label(tr("update.section"), "h2"))
        self.status = label("", "muted", wrap=True)
        texts.addWidget(self.status)
        top.addLayout(texts, 1)
        self.check_btn = QPushButton(tr("update.check"))
        self.check_btn.setIcon(icons.icon("reset", size=16))
        self.check_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.check_btn.clicked.connect(self._check)
        self.install_btn = QPushButton()
        self.install_btn.setObjectName("primary")
        self.install_btn.setIcon(icons.icon("download", theme_text(), 16))
        self.install_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.install_btn.clicked.connect(self._install)
        top.addWidget(self.check_btn)
        top.addWidget(self.install_btn)
        self.lay.addLayout(top)
        self.lay.addWidget(divider())
        sw = ToggleSwitch(s["check_updates"])
        sw.toggled.connect(lambda on: controller.update("", "check_updates", on))
        self.lay.addWidget(SettingRow(tr("set.check_updates"), "", sw))
        aw = ToggleSwitch(s["auto_update"])
        aw.toggled.connect(lambda on: controller.update("", "auto_update", on))
        self.lay.addWidget(SettingRow(tr("set.auto_update"), tr("set.auto_update.d"), aw))

        self.updater = getattr(window, "updates", None)
        if self.updater is not None:
            self.updater.checking.connect(self._on_checking)
            self.updater.available.connect(self._on_available)
            self.updater.up_to_date.connect(self._on_up_to_date)
            self.updater.progress.connect(self._on_progress)
            self.updater.ready.connect(self._on_ready)
            self.updater.failed.connect(self._on_failed)
        self.refresh()

    def refresh(self):
        u = self.updater
        latest = getattr(u, "latest", None) if u else None
        if latest:
            self.status.setText(tr("update.available", v=latest["version"]))
            self.install_btn.setText(tr("update.install", v=latest["version"]))
            self.install_btn.show()
        else:
            self.status.setText(tr("set.version", v=__version__))
            self.install_btn.hide()
        self.check_btn.setEnabled(u is not None)

    def _check(self):
        if self.updater is None:
            return
        self.status.setText(tr("update.checking"))
        fn = getattr(self.window_, "check_updates_now", None)
        (fn or self.updater.check)()

    def _install(self):
        from echoz.core.updates import can_self_update
        u = self.updater
        if u is None or not u.latest:
            return
        if not can_self_update() or not u.latest.get("asset_url"):
            QDesktopServices.openUrl(QUrl(u.latest["url"]))
            return
        self._manual = True
        self.install_btn.setEnabled(False)
        if u.downloaded and u.downloaded.exists():
            self._on_ready(u.latest["version"])
        else:
            u.download()

    def _on_checking(self):
        self.status.setText(tr("update.checking"))

    def _on_available(self, version, _notes):
        self.refresh()

    def _on_up_to_date(self):
        self.status.setText(tr("update.uptodate", v=__version__))
        self.install_btn.hide()

    def _on_progress(self, pct):
        self.status.setText(tr("update.downloading", p=pct))

    def _on_ready(self, version):
        self.status.setText(tr("update.installing", v=version))
        if getattr(self, "_manual", False):
            quit_app = getattr(self.window_, "_quit_app", None)
            if quit_app:
                self.updater.install_and_restart(quit_app, minimized=False)

    def _on_failed(self, msg):
        self.install_btn.setEnabled(True)
        if msg == "manual" and self.updater and self.updater.latest:
            QDesktopServices.openUrl(QUrl(self.updater.latest["url"]))
            return
        self.status.setText(tr("update.error", e=msg))


def theme_text():
    from echoz.ui import theme
    return theme.current().accent_text
