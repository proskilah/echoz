"""Página Escenas: volúmenes guardados que se aplican de golpe con una tecla."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QInputDialog, QLineEdit, QMenu, QMessageBox, QPushButton, QSizePolicy, QVBoxLayout,
    QWidget,
)

from echoz.config import MAX_SCENES
from echoz.i18n import tr
from echoz.ui import icons, theme
from echoz.ui.app_icons import provider
from echoz.ui.widgets import Card, KeyChip, PageHeader, icon_button, label


class FlowRow(QWidget):
    """Fila de chips que salta de línea cuando no caben (sin depender de un FlowLayout)."""

    def __init__(self, widgets: list[QWidget], per_row: int = 4, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        for i in range(0, len(widgets), per_row):
            h = QHBoxLayout()
            h.setSpacing(6)
            for w in widgets[i:i + per_row]:
                h.addWidget(w)
            h.addStretch(1)
            v.addLayout(h)


class SceneCard(QFrame):
    def __init__(self, page, scene: dict):
        super().__init__()
        self.page = page
        self.c = page.c
        self.sid = scene["id"]
        active = self.c.active_scene == self.sid
        self.setObjectName("cardSelected" if active else "card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        pal = theme.current()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 14, 14)
        lay.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(12)
        ic = label("")
        ic.setFixedSize(40, 40)
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic.setPixmap(icons.pixmap("layers", pal.accent, 22, 2.0))
        ic.setStyleSheet(f"background: {theme.alpha(pal.accent, 0.16)}; border-radius: 20px;")
        top.addWidget(ic)

        texts = QVBoxLayout()
        texts.setSpacing(1)
        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        name_row.addWidget(label(scene["name"], "h3"))
        if active:
            name_row.addWidget(label(tr("sc.active"), "pillAccent"))
        name_row.addStretch(1)
        texts.addLayout(name_row)
        texts.addWidget(label(tr("sc.apps", n=len(scene["volumes"])), "faint"))
        top.addLayout(texts, 1)

        self.key = KeyChip(scene.get("hotkey"), empty_text=tr("sc.key"))
        self.key.setToolTip(tr("sc.key.tip"))
        self.key.requested.connect(lambda: page.capture.begin(self.key, lambda t: page.set_key(self.sid, t)))
        self.key.cleared.connect(lambda: page.set_key(self.sid, None))
        top.addWidget(self.key)

        apply_btn = QPushButton(tr("sc.apply"))
        apply_btn.setObjectName("primary")
        apply_btn.setIcon(icons.icon("bolt", pal.accent_text, 15))
        apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_btn.clicked.connect(lambda: self.c.apply_scene(self.sid))
        top.addWidget(apply_btn)

        more = icon_button("more", "", 18)
        more.clicked.connect(lambda: self._menu(more))
        top.addWidget(more)
        lay.addLayout(top)

        chips = []
        for app_id, v in sorted(scene["volumes"].items(), key=lambda kv: self.c.app_name(kv[0]).lower()):
            chips.append(self._chip(app_id, v))
        if chips:
            lay.addWidget(FlowRow(chips, per_row=4))

    def _chip(self, app_id: str, v: dict) -> QWidget:
        pal = theme.current()
        chip = QPushButton()
        chip.setObjectName("sceneChip")
        chip.setCursor(Qt.CursorShape.PointingHandCursor)
        chip.setStyleSheet(
            f"QPushButton#sceneChip {{ background: {pal.surface2}; border: 1px solid {pal.border}; border-radius: 15px;"
            f" padding: 4px 12px 4px 6px; text-align: left; }}"
            f"QPushButton#sceneChip:hover {{ border-color: {pal.accent}; }}")
        name = self.c.app_name(app_id)
        pct = tr("osd.muted") if v.get("muted") else f"{round(v['volume'] * 100)}%"
        chip.setText(f"  {name}  ·  {pct}")
        chip.setIcon(QIcon(provider().pixmap(app_id, 20, name)))
        chip.setIconSize(QSize(20, 20))
        chip.setToolTip(tr("sc.remove_app"))
        chip.clicked.connect(lambda _=False, a=app_id, w=chip: self._chip_menu(a, w))
        return chip

    def _chip_menu(self, app_id, anchor):
        m = QMenu(self)
        m.addAction(icons.icon("x", size=15), tr("sc.remove_app"), lambda: self.c.set_scene_volume(self.sid, app_id, None))
        m.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))

    def _menu(self, anchor):
        sc = self.c.settings.scene(self.sid)
        if not sc:
            return
        m = QMenu(self)
        m.addAction(icons.icon("reset", size=15), tr("sc.update"), self._update)
        m.addAction(icons.icon("edit", size=15), tr("sc.rename"), self._rename)
        m.addSeparator()
        m.addAction(icons.icon("arrow_up", size=15), tr("sc.up"), lambda: self.c.move_scene(self.sid, -1))
        m.addAction(icons.icon("arrow_down", size=15), tr("sc.down"), lambda: self.c.move_scene(self.sid, +1))
        m.addSeparator()
        m.addAction(icons.icon("trash", size=15), tr("sc.delete"), self._delete)
        m.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))

    def _update(self):
        if not self.c.scene_snapshot():
            self.window().toast(tr("sc.nothing"))
            return
        sc = self.c.save_scene("", sid=self.sid)
        if sc:
            self.window().toast(tr("sc.updated", name=sc["name"]))

    def _rename(self):
        sc = self.c.settings.scene(self.sid)
        text, ok = QInputDialog.getText(self, tr("sc.rename").rstrip("…"), tr("sc.new.prompt"),
                                        QLineEdit.EchoMode.Normal, sc["name"] if sc else "")
        if ok and text.strip():
            self.c.rename_scene(self.sid, text)

    def _delete(self):
        sc = self.c.settings.scene(self.sid)
        if not sc:
            return
        r = QMessageBox.question(self, tr("sc.delete"), tr("sc.delete.confirm", name=sc["name"]))
        if r == QMessageBox.StandardButton.Yes:
            self.c.delete_scene(self.sid)


class ScenesPage(QWidget):
    def __init__(self, controller, capture, parent=None):
        super().__init__(parent)
        self.c = controller
        self.capture = capture
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        lay.addWidget(PageHeader(tr("sc.title"), tr("sc.sub")))

        bar = Card()
        row = QHBoxLayout()
        row.setSpacing(14)
        self.new_btn = QPushButton(tr("sc.new"))
        self.new_btn.setObjectName("primary")
        self.new_btn.setIcon(icons.icon("plus", theme.current().accent_text, 16))
        self.new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_btn.clicked.connect(self._new)
        row.addWidget(self.new_btn)
        row.addWidget(label(tr("sc.hint"), "faint", wrap=True), 1)
        bar.lay.addLayout(row)
        lay.addWidget(bar)

        self.list_box = QVBoxLayout()
        self.list_box.setSpacing(10)
        lay.addLayout(self.list_box)
        lay.addStretch(1)
        self._key = None
        self.rebuild()

        controller.settings_changed.connect(lambda what: self.rebuild() if what in ("scenes", "all", "apps") else None)
        controller.state_changed.connect(self._maybe_rebuild)

    def _maybe_rebuild(self):
        key = (self.c.active_scene, len(self.c.settings["scenes"]))
        if key != self._key:
            self.rebuild()

    def rebuild(self):
        self._key = (self.c.active_scene, len(self.c.settings["scenes"]))
        while self.list_box.count():
            it = self.list_box.takeAt(0)
            w = it.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        scenes = self.c.settings["scenes"]
        self.new_btn.setEnabled(len(scenes) < MAX_SCENES)
        if not scenes:
            empty = Card()
            empty.lay.setSpacing(6)
            ic = label("")
            ic.setPixmap(icons.pixmap("layers", theme.current().text3, 34, 1.6))
            empty.lay.addWidget(ic)
            empty.lay.addWidget(label(tr("sc.empty"), "h2"))
            empty.lay.addWidget(label(tr("sc.empty.d"), "muted", wrap=True))
            self.list_box.addWidget(empty)
            return
        for sc in scenes:
            self.list_box.addWidget(SceneCard(self, sc))

    def set_key(self, sid, text):
        moved = self.c.set_scene_hotkey(sid, text)
        if moved:
            self.window().toast(tr("hk.inuse", who=moved))

    def _new(self):
        if len(self.c.settings["scenes"]) >= MAX_SCENES:
            self.window().toast(tr("sc.limit", n=MAX_SCENES))
            return
        if not self.c.scene_snapshot():
            self.window().toast(tr("sc.nothing"))
            return
        text, ok = QInputDialog.getText(self, tr("sc.new.title"), tr("sc.new.prompt"))
        if ok and text.strip():
            sc = self.c.save_scene(text)
            if sc:
                self.window().toast(tr("sc.saved", name=sc["name"]))
