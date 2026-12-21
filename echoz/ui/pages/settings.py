"""Página Ajustes."""

from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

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

        upd = Card()
        sw = ToggleSwitch(s["check_updates"])
        sw.toggled.connect(lambda on: controller.update("", "check_updates", on))
        upd.lay.addWidget(SettingRow(tr("set.check_updates"), "", sw))
        lay.addWidget(upd)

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
        checker = getattr(parent, "updates", None) if parent is not None else None
        latest = getattr(checker, "latest", None)
        if latest:
            dl = QPushButton(tr("update.available", v=latest[0]))
            dl.setObjectName("primary")
            dl.setIcon(icons.icon("download", size=16))
            dl.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(latest[1])))
            row.addWidget(dl)
        about.lay.addWidget(label(tr("set.about"), "h2"))
        about.lay.addLayout(row)
        lay.addWidget(about)
        lay.addStretch(1)
