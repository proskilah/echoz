"""Comprueba si hay una versión nueva publicada en GitHub Releases."""

from __future__ import annotations

import json
import logging
import re

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from echoz import __version__

log = logging.getLogger(__name__)

API_URL = "https://api.github.com/repos/proskilah/echoz/releases/latest"


def parse_version(text: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", text or "")
    return tuple(int(n) for n in nums[:3]) if nums else (0,)


def is_newer(remote: str, local: str = __version__) -> bool:
    return parse_version(remote) > parse_version(local)


class UpdateChecker(QObject):
    available = Signal(str, str)   # versión, url de la release

    def __init__(self, parent=None):
        super().__init__(parent)
        self._net = QNetworkAccessManager(self)
        self.latest: tuple[str, str] | None = None

    def check(self):
        req = QNetworkRequest(QUrl(API_URL))
        req.setRawHeader(b"Accept", b"application/vnd.github+json")
        req.setRawHeader(b"User-Agent", f"Echoz/{__version__}".encode())
        req.setTransferTimeout(8000)
        reply = self._net.get(req)
        reply.finished.connect(lambda: self._done(reply))

    def _done(self, reply):
        try:
            if reply.error() != QNetworkReply.NetworkError.NoError:
                return
            data = json.loads(bytes(reply.readAll()).decode("utf-8", "replace"))
            tag = data.get("tag_name") or ""
            if data.get("draft") or data.get("prerelease") or not is_newer(tag):
                return
            self.latest = (tag.lstrip("v"), data.get("html_url") or "https://github.com/proskilah/echoz/releases")
            self.available.emit(*self.latest)
        except Exception:
            log.debug("Comprobación de actualizaciones fallida", exc_info=True)
        finally:
            reply.deleteLater()
