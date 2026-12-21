"""Selector de icono de una app.

Fuentes: icono del propio .exe, logos encontrados en internet, Google Imágenes
(copiar o arrastrar la imagen), portapapeles, archivo local. Cualquier imagen se
ajusta sola a PNG cuadrado de 256×256 con fondo transparente.
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication, QIcon, QImage, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from echoz.i18n import tr
from echoz.ui import icons, theme
from echoz.ui.app_icons import MIN_WEB_ICON, google_images_url, icon_urls, normalize_icon, provider
from echoz.ui.widgets import label

THUMB = 64


class DropZone(QFrame):
    def __init__(self, dialog):
        super().__init__()
        self.dialog = dialog
        self.setAcceptDrops(True)
        self.setObjectName("card")
        self.setStyleSheet(f"#card {{ border: 2px dashed {theme.current().surface3}; border-radius: 14px; "
                           f"background: {theme.current().surface}; }}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        ic = QLabel()
        ic.setPixmap(icons.pixmap("image", theme.current().text3, 28))
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(ic)
        t = label(tr("icon.drop"), "muted", wrap=True)
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(t)

    def dragEnterEvent(self, e):
        md = e.mimeData()
        if md.hasImage() or md.hasUrls() or md.hasText():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.dialog.use_mime(e.mimeData())
        e.acceptProposedAction()


class IconPicker(QDialog):
    def __init__(self, app_id: str, name: str, parent=None):
        super().__init__(parent)
        self.app_id = app_id
        self.name = name
        self.setWindowTitle(tr("icon.title", app=name))
        self.setMinimumWidth(560)
        self.setStyleSheet(f"QDialog {{ background: {theme.current().bg}; }}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(14)
        self.preview = QLabel()
        self.preview.setFixedSize(72, 72)
        head.addWidget(self.preview)
        ht = QVBoxLayout()
        ht.setSpacing(2)
        ht.addWidget(label(tr("icon.title", app=name), "h2"))
        self.status = label(tr("icon.sub"), "faint", wrap=True)
        ht.addWidget(self.status)
        head.addLayout(ht, 1)
        lay.addLayout(head)

        lay.addWidget(label(tr("icon.found"), "h3"))
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(8)
        self.grid_host.hide()
        lay.addWidget(self.grid_host)
        self.searching = label(tr("icon.searching"), "faint")
        lay.addWidget(self.searching)

        lay.addWidget(DropZone(self))
        btns = QHBoxLayout()
        g = QPushButton(tr("icon.google"))
        g.setObjectName("primary")
        g.setIcon(icons.icon("sparkles", theme.current().accent_text, 16))
        g.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(google_images_url(name))))
        paste = QPushButton(tr("icon.paste"))
        paste.clicked.connect(self.paste)
        f = QPushButton(tr("icon.file"))
        f.setIcon(icons.icon("folder", size=16))
        f.clicked.connect(self.from_file)
        for b in (g, paste, f):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            btns.addWidget(b)
        btns.addStretch(1)
        lay.addLayout(btns)
        lay.addWidget(label(tr("icon.google.help"), "faint", wrap=True))

        bottom = QHBoxLayout()
        reset = QPushButton(tr("mixer.reset_icon"))
        reset.setIcon(icons.icon("reset", size=16))
        reset.clicked.connect(self.reset)
        bottom.addWidget(reset)
        bottom.addStretch(1)
        close = QPushButton(tr("icon.close"))
        close.clicked.connect(self.reject)
        bottom.addWidget(close)
        lay.addLayout(bottom)

        QShortcut(QKeySequence.StandardKey.Paste, self, activated=self.paste)
        self._candidates: list[QImage] = []
        self._update_preview()
        self._load_candidates()

    # -- candidatos ---------------------------------------------------------------
    def _update_preview(self):
        provider()._invalidate(self.app_id)
        self.preview.setPixmap(provider().pixmap(self.app_id, 72, self.name))

    def _add_candidate(self, img: QImage, tooltip: str):
        norm = normalize_icon(img)
        for c in self._candidates:   # descartar duplicados
            if c.scaled(16, 16) == norm.scaled(16, 16):
                return
        self._candidates.append(norm)
        self.grid_host.show()
        i = len(self._candidates) - 1
        b = QPushButton()
        b.setObjectName("ghost")
        b.setFixedSize(THUMB + 20, THUMB + 20)
        b.setIconSize(QSize(THUMB, THUMB))
        b.setIcon(QIcon(QPixmap.fromImage(norm)))
        b.setToolTip(tooltip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(lambda: self.apply(norm))
        self.grid.addWidget(b, i // 6, i % 6)

    def _load_candidates(self):
        exe = provider().exe_image(self.app_id)
        if exe is not None:
            self._add_candidate(exe, tr("icon.from_exe"))
        urls = icon_urls(self.app_id)
        self._pending = len(urls)
        for url in urls:
            provider().fetch(url, lambda img, u=url: self._got(img, u))
        if not urls:
            self.searching.hide()

    def _got(self, img, url):
        self._pending -= 1
        if img is not None and min(img.width(), img.height()) >= MIN_WEB_ICON:
            self._add_candidate(img, url)
        if self._pending <= 0:
            self.searching.setVisible(not self._candidates)
            self.searching.setText(tr("icon.none_found"))

    # -- entradas del usuario ---------------------------------------------------------
    def use_mime(self, md):
        if md.hasImage():
            img = QImage(md.imageData())
            if not img.isNull():
                return self.apply(img)
        urls = list(md.urls()) if md.hasUrls() else []
        if not urls and md.hasText():
            urls = [QUrl(md.text().strip())]
        for u in urls:
            if u.isLocalFile():
                img = QImage(u.toLocalFile())
                if not img.isNull():
                    return self.apply(img)
            elif u.scheme() in ("http", "https"):
                self.status.setText(tr("icon.downloading"))
                provider().fetch(u.toString(), self._got_user_url, timeout_ms=10000)
                return None
        self.status.setText(tr("icon.invalid"))
        return None

    def _got_user_url(self, img):
        if img is None or img.isNull():
            self.status.setText(tr("icon.invalid"))
        else:
            self.apply(img)

    def paste(self):
        self.use_mime(QGuiApplication.clipboard().mimeData())

    def from_file(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("common.icon.choose"), "",
                                              f"{tr('common.images')} (*.png *.jpg *.jpeg *.ico *.bmp *.webp *.gif)")
        if path:
            img = QImage(path)
            if img.isNull():
                self.status.setText(tr("icon.invalid"))
            else:
                self.apply(img)

    def apply(self, img: QImage):
        if provider().save_icon(self.app_id, img, custom=True):
            self._update_preview()
            self.accept()
        else:
            self.status.setText(tr("icon.invalid"))

    def reset(self):
        provider().reset_custom(self.app_id)
        self._update_preview()
        self.status.setText(tr("icon.reset_done"))
