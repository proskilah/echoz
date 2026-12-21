"""Iconos de las aplicaciones.

Orden de preferencia:
  1. Icono personalizado del usuario  (~/.echoz/icons/custom/<id>.png)
  2. Icono real del .exe, en alta resolución (hasta 256 px)
  3. Icono descargado automáticamente (~/.echoz/icons/auto/<id>.png) — para apps
     cuyo .exe no se puede leer (p. ej. juegos protegidos por antitrampas)
  4. Icono descargado por Echoz v7 (~/.echoz/icons/<id>.png)
  5. Avatar con la inicial (mientras se descarga, o si no hay nada)

Todos los iconos guardados se normalizan a PNG cuadrado de 256×256 con fondo
transparente, recortando los bordes vacíos.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from urllib.parse import quote

from PySide6.QtCore import QFileInfo, QObject, QRect, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QFileIconProvider

from echoz import paths
from echoz.core import win32
from echoz.core.audio import SYSTEM_ID
from echoz.ui import icons, theme

log = logging.getLogger(__name__)

AVATAR_COLORS = ["#8B5CF6", "#EC4899", "#3B82F6", "#10B981", "#F59E0B", "#EF4444", "#06B6D4", "#6366F1"]
ICON_SIZE = 256
MIN_WEB_ICON = 48     # los favicons genéricos (globo de 16 px) se descartan

# Dominio oficial de apps habituales (para descargar su logo)
APP_DOMAINS = {
    "spotify": "spotify.com", "discord": "discord.com", "discordptb": "discord.com", "discordcanary": "discord.com",
    "chrome": "google.com/chrome", "msedge": "microsoft.com/edge", "firefox": "mozilla.org", "brave": "brave.com",
    "opera": "opera.com", "vivaldi": "vivaldi.com", "steam": "steampowered.com", "steamwebhelper": "steampowered.com",
    "valorant": "playvalorant.com", "valorant-win64-shipping": "playvalorant.com",
    "riotclientservices": "riotgames.com", "riotclientux": "riotgames.com", "leagueclient": "leagueoflegends.com",
    "league of legends": "leagueoflegends.com", "cs2": "counter-strike.net", "csgo": "counter-strike.net",
    "fortniteclient-win64-shipping": "fortnite.com", "r5apex": "ea.com", "r5apex_dx12": "ea.com",
    "overwatch": "overwatch.blizzard.com", "battle.net": "battle.net", "epicgameslauncher": "epicgames.com",
    "eadesktop": "ea.com", "obs64": "obsproject.com", "vlc": "videolan.org", "teamspeak": "teamspeak.com",
    "ts3client_win64": "teamspeak.com", "ms-teams": "teams.microsoft.com", "teams": "teams.microsoft.com",
    "zoom": "zoom.us", "slack": "slack.com", "whatsapp": "whatsapp.com", "telegram": "telegram.org",
    "deezer": "deezer.com", "tidal": "tidal.com", "amazon music": "music.amazon.com", "applemusic": "music.apple.com",
    "youtube music": "music.youtube.com", "medal": "medal.tv", "steelseriesgg": "steelseries.com",
    "steelseriessonar": "steelseries.com", "nvidia app": "nvidia.com", "code": "code.visualstudio.com",
    "minecraft": "minecraft.net", "javaw": "minecraft.net",
    "robloxplayerbeta": "roblox.com", "gta5": "rockstargames.com", "rdr2": "rockstargames.com",
}


def app_domains(app_id: str) -> list[str]:
    out = []
    if app_id in APP_DOMAINS:
        out.append(APP_DOMAINS[app_id])
    for key, dom in APP_DOMAINS.items():
        if len(key) >= 4 and key in app_id and dom not in out:
            out.append(dom)
    guess = app_id.replace(" ", "").split("-")[0].split("_")[0]
    if guess and f"{guess}.com" not in out:
        out.append(f"{guess}.com")
    return out


def icon_urls(app_id: str) -> list[str]:
    urls = []
    for d in app_domains(app_id)[:3]:
        host = d.split("/")[0]
        urls.append(f"https://www.google.com/s2/favicons?domain={quote(d, safe='/.')}&sz=256")
        urls.append(f"https://icon.horse/icon/{host}")
        urls.append(f"https://icons.duckduckgo.com/ip3/{host}.ico")
    return urls


def google_images_url(name: str) -> str:
    """Google Imágenes filtrado: fondo transparente y formato cuadrado."""
    return f"https://www.google.com/search?tbm=isch&tbs=ic:trans,iar:s&q={quote(name + ' logo png')}"


def content_rect(img: QImage) -> QRect:
    """Rectángulo con píxeles no transparentes (alfa > 8)."""
    if not img.hasAlphaChannel():
        return img.rect()
    w, h = img.width(), img.height()
    step = max(1, min(w, h) // 128)
    x0, y0, x1, y1 = w, h, -1, -1
    for y in range(0, h, step):
        for x in range(0, w, step):
            if img.pixelColor(x, y).alpha() > 8:
                if x < x0:
                    x0 = x
                if x > x1:
                    x1 = x
                if y < y0:
                    y0 = y
                if y > y1:
                    y1 = y
    if x1 < 0:
        return QRect()
    x0, y0 = max(0, x0 - step), max(0, y0 - step)
    x1, y1 = min(w - 1, x1 + step), min(h - 1, y1 + step)
    return QRect(x0, y0, x1 - x0 + 1, y1 - y0 + 1)


def normalize_icon(img: QImage, size: int = ICON_SIZE, margin: float = 0.04) -> QImage:
    """Recorta bordes transparentes, centra en un cuadrado y escala a `size` (PNG listo)."""
    if img.isNull():
        return img
    img = img.convertToFormat(QImage.Format.Format_ARGB32)
    box = content_rect(img)
    if box.isValid() and box.width() > 0 and box.height() > 0:
        img = img.copy(box)
    inner = int(round(size * (1 - 2 * margin)))
    scaled = img.scaled(inner, inner, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    out = QImage(size, size, QImage.Format.Format_ARGB32)
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawImage((size - scaled.width()) // 2, (size - scaled.height()) // 2, scaled)
    p.end()
    return out


class AppIconProvider(QObject):
    changed = Signal(str)     # app_id cuyo icono cambió

    def __init__(self, auto_download=True):
        super().__init__()
        self._exe_icons: dict[str, QPixmap | None] = {}
        self._cache: dict[tuple, QPixmap] = {}
        self._exes: dict[str, str] = {}
        self._names: dict[str, str] = {}
        self._fip = None
        self._net: QNetworkAccessManager | None = None
        self._tried: set[str] = set()
        self.auto_download = auto_download

    # -- rutas ---------------------------------------------------------------
    def custom_path(self, app_id: str) -> Path:
        return paths.custom_icons_dir() / f"{app_id}.png"

    def auto_path(self, app_id: str) -> Path:
        d = paths.data_dir() / "icons" / "auto"
        d.mkdir(parents=True, exist_ok=True)
        return d / f"{app_id}.png"

    # -- datos -----------------------------------------------------------------
    def remember_exe(self, app_id: str, exe: str | None, name: str = ""):
        if name:
            self._names[app_id] = name
        if exe and self._exes.get(app_id) != exe:
            self._exes[app_id] = exe
            self._invalidate(app_id)
            self.changed.emit(app_id)

    def exe_of(self, app_id: str) -> str | None:
        return self._exes.get(app_id)

    def _invalidate(self, app_id: str):
        for k in [k for k in self._cache if k[0] == app_id]:
            self._cache.pop(k, None)
        self._exe_icons.pop(app_id, None)

    def invalidate_all(self):
        self._cache.clear()
        self._exe_icons.clear()

    def save_icon(self, app_id: str, img: QImage, custom=True) -> bool:
        img = normalize_icon(img)
        if img.isNull():
            return False
        ok = img.save(str(self.custom_path(app_id) if custom else self.auto_path(app_id)), "PNG")
        self._invalidate(app_id)
        self.changed.emit(app_id)
        return ok

    def set_custom(self, app_id: str, source: str) -> bool:
        img = QImage(source)
        return not img.isNull() and self.save_icon(app_id, img)

    def reset_custom(self, app_id: str):
        for p in (self.custom_path(app_id), self.auto_path(app_id)):
            try:
                p.unlink(missing_ok=True)
            except OSError:
                pass
        self._tried.discard(app_id)
        self._invalidate(app_id)
        self.changed.emit(app_id)

    # -- fuentes -----------------------------------------------------------------
    def exe_image(self, app_id: str) -> QImage | None:
        px = self._exe_pixmap(app_id)
        return px.toImage() if px is not None else None

    def _exe_pixmap(self, app_id: str) -> QPixmap | None:
        if app_id in self._exe_icons:
            return self._exe_icons[app_id]
        px = None
        exe = self._exes.get(app_id)
        if exe:
            # 1) Icono de 256 px directo del .exe (Windows)
            try:
                raw = win32.exe_icon_rgba(exe, ICON_SIZE)
                if raw:
                    w, h, data = raw
                    img = QImage(data, w, h, w * 4, QImage.Format.Format_ARGB32).copy()
                    if not content_rect(img).isEmpty():
                        px = QPixmap.fromImage(normalize_icon(img))
            except Exception:
                log.debug("PrivateExtractIcons falló para %s", exe, exc_info=True)
        if exe and px is None:
            # 2) Respaldo: icono del sistema vía Qt
            try:
                if self._fip is None:
                    self._fip = QFileIconProvider()
                ic = self._fip.icon(QFileInfo(exe))
                if not ic.isNull():
                    # Pedir el icono "jumbo" (256). Algunos .exe solo traen 32/48 px y Windows
                    # los devuelve pegados en una esquina de un lienzo de 256: se recorta y,
                    # si el contenido real es pequeño, se usa el tamaño nativo.
                    big = ic.pixmap(QSize(256, 256))
                    img = big.toImage()
                    box = content_rect(img)
                    if box.isValid() and min(box.width(), box.height()) >= 64:
                        px = QPixmap.fromImage(normalize_icon(img))
                    else:
                        small = ic.pixmap(QSize(48, 48))
                        if not small.isNull():
                            px = QPixmap.fromImage(normalize_icon(small.toImage(), 96))
            except Exception:
                log.debug("Sin icono para %s", exe, exc_info=True)
        self._exe_icons[app_id] = px
        return px

    @staticmethod
    def _file_pixmap(path: Path) -> QPixmap | None:
        if path.exists():
            px = QPixmap(str(path))
            if not px.isNull():
                return px
        return None

    def source_pixmap(self, app_id: str) -> QPixmap | None:
        if app_id == SYSTEM_ID:
            return None
        return (self._file_pixmap(self.custom_path(app_id))
                or self._exe_pixmap(app_id)
                or self._file_pixmap(self.auto_path(app_id))
                or self._file_pixmap(paths.legacy_icons_dir() / f"{app_id}.png"))

    def pixmap(self, app_id: str, size: int, name: str = "", dpr: float = 2.0) -> QPixmap:
        key = (app_id, size, dpr)
        if key in self._cache:
            return self._cache[key]
        src = self.source_pixmap(app_id)
        if src is not None:
            out = src.scaled(int(size * dpr), int(size * dpr), Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
            out.setDevicePixelRatio(dpr)
        else:
            out = self.avatar(app_id, size, name or self._names.get(app_id, ""), dpr)
            self._maybe_download(app_id)
        self._cache[key] = out
        return out

    def has_real_icon(self, app_id: str) -> bool:
        return self.source_pixmap(app_id) is not None

    # -- descarga automática -------------------------------------------------------
    def _network(self) -> QNetworkAccessManager:
        if self._net is None:
            self._net = QNetworkAccessManager(self)
        return self._net

    def fetch(self, url: str, callback, timeout_ms=6000):
        """Descarga una imagen y llama a callback(QImage | None)."""
        req = QNetworkRequest(QUrl(url))
        req.setRawHeader(b"User-Agent", b"Mozilla/5.0 (Windows NT 10.0; Win64; x64) Echoz")
        req.setTransferTimeout(timeout_ms)
        reply = self._network().get(req)

        def done():
            img = None
            if reply.error() == QNetworkReply.NetworkError.NoError:
                cand = QImage()
                if cand.loadFromData(bytes(reply.readAll())):
                    img = cand
            reply.deleteLater()
            callback(img)
        reply.finished.connect(done)

    def _maybe_download(self, app_id: str):
        # Solo si no hay icono del .exe (p. ej. juegos con antitrampas que no dejan leerlo)
        if (not self.auto_download or app_id in self._tried or app_id == SYSTEM_ID
                or app_id.startswith("pid") or self._exe_pixmap(app_id) is not None):
            return
        self._tried.add(app_id)
        # Esperar un poco: al arrancar, la ruta del .exe llega unos segundos después
        QTimer.singleShot(5000, lambda: self._download(app_id))

    def _download(self, app_id: str):
        if self._exe_pixmap(app_id) is not None or self.source_pixmap(app_id) is not None:
            return
        urls = icon_urls(app_id)

        def attempt(i=0):
            if i >= len(urls):
                return

            def got(img):
                if img is not None and min(img.width(), img.height()) >= MIN_WEB_ICON:
                    log.info("Icono descargado para %s", app_id)
                    self.save_icon(app_id, img, custom=False)
                else:
                    attempt(i + 1)
            self.fetch(urls[i], got)
        attempt()

    # -- avatar ----------------------------------------------------------------
    @staticmethod
    def avatar(app_id: str, size: int, name: str = "", dpr: float = 2.0) -> QPixmap:
        px = QPixmap(int(size * dpr), int(size * dpr))
        px.fill(Qt.GlobalColor.transparent)
        px.setDevicePixelRatio(dpr)
        p = QPainter(px)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if app_id == SYSTEM_ID:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(theme.current().surface3))
            p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.28, size * 0.28)
            ic = icons.pixmap("speaker", theme.current().text2, int(size * 0.62), 1.8)
            off = size * 0.19
            p.drawPixmap(QRectF(off, off, size * 0.62, size * 0.62).toRect(), ic)
        else:
            h = int(hashlib.md5(app_id.encode()).hexdigest()[:6], 16)
            col = QColor(AVATAR_COLORS[h % len(AVATAR_COLORS)])
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.28, size * 0.28)
            letter = (name or app_id or "?").strip()[:1].upper()
            f = theme.ui_font(max(6.0, size * 0.33), QFont.Weight.Bold)
            p.setFont(f)
            p.setPen(QColor("white"))
            p.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, letter)
        p.end()
        return px


_provider: AppIconProvider | None = None


def provider() -> AppIconProvider:
    global _provider
    if _provider is None:
        _provider = AppIconProvider()
    return _provider
