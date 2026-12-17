"""
T-Engine - a privacy-focused browser built on PyQt6 + Chromium (QtWebEngine),
with a self-hosted SearXNG search engine running on localhost.
"""
import base64
import json
import os
import socket
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import quote_plus

from PyQt6.QtCore import QBuffer, QByteArray, QDateTime, QIODevice, QPoint, QPointF, QRectF, QSize, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import (QAction, QBrush, QColor, QGuiApplication, QIcon, QImage, QKeySequence,
                         QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QShortcut)
from PyQt6.QtNetwork import QNetworkCookie
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWebEngineCore import (QWebEnginePage, QWebEngineProfile, QWebEngineScript, QWebEngineSettings,
                                   QWebEngineUrlRequestInterceptor, QWebEngineUrlScheme,
                                   QWebEngineUrlSchemeHandler)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                             QMainWindow, QPushButton, QStackedWidget, QTabBar, QToolBar, QToolButton, QToolTip,
                             QVBoxLayout, QWidget)

APP = "T-Engine"
BASE_DIR = Path(__file__).parent
HOME = "http://localhost:8080"
SEARCH = HOME + "/search?q="
NEWTAB = "tengine://newtab"
LOCAL_HOSTS = {"localhost", "127.0.0.1"}
HTTPS_ONLY = True  # upgrade http:// to https:// (set False if a site you need has no HTTPS)
GENERIC_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
CONF_DIR = Path(os.environ.get("APPDATA") or (Path.home() / ".config")) / APP
CONF_FILE = CONF_DIR / "settings.json"
WALL_FILE = CONF_DIR / "wallpaper.jpg"
DEFAULTS = {"accent": "#8B7CF6", "mode": "dark", "wallpaper": False, "searx_prefs": ""}

ICONS = {
    "back": '<path d="M15 6l-6 6 6 6"/>',
    "fwd": '<path d="M9 6l6 6-6 6"/>',
    "reload": '<path d="M20 12a8 8 0 1 1-2.4-5.7"/><path d="M20 4v5h-5"/>',
    "home": '<path d="M4 11l8-7 8 7"/><path d="M6 10v9h12v-9"/>',
    "lock": '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    "unlock": '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 7.5-2"/>',
    "copy": '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h8"/>',
    "palette": ('<path d="M12 3a9 9 0 1 0 0 18c1.3 0 2-.8 2-1.8 0-.5-.2-.9-.5-1.2-.3-.3-.5-.7-.5-1.2 0-1 .8-1.8 '
                '1.8-1.8H17a4 4 0 0 0 4-4c0-4.4-4-8-9-8z"/><circle cx="7.5" cy="11" r="1"/>'
                '<circle cx="10.5" cy="7.5" r="1"/><circle cx="15" cy="8" r="1"/>'),
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "close": '<path d="M7 7l10 10M17 7L7 17"/>',
    "upload": '<path d="M12 16V5M7 10l5-5 5 5"/><path d="M5 19h14"/>',
    "search": '<circle cx="11" cy="11" r="6"/><path d="M16 16l4 4"/>',
    "info": '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
    "gear": ('<path d="M12.2 2h-.4a2 2 0 0 0-2 2v.2a2 2 0 0 1-1 1.7l-.4.3a2 2 0 0 1-2 0l-.2-.1a2 2 0 0 0-2.7.7l-.2.4a2 '
             '2 0 0 0 .7 2.7l.2.1a2 2 0 0 1 1 1.7v.5a2 2 0 0 1-1 1.7l-.2.1a2 2 0 0 0-.7 2.7l.2.4a2 2 0 0 0 2.7.7l.2-.1a2 '
             '2 0 0 1 2 0l.4.3a2 2 0 0 1 1 1.7V20a2 2 0 0 0 2 2h.4a2 2 0 0 0 2-2v-.2a2 2 0 0 1 1-1.7l.4-.3a2 2 0 0 1 2 '
             '0l.2.1a2 2 0 0 0 2.7-.7l.2-.4a2 2 0 0 0-.7-2.7l-.2-.1a2 2 0 0 1-1-1.7v-.5a2 2 0 0 1 1-1.7l.2-.1a2 2 0 0 0 '
             '.7-2.7l-.2-.4a2 2 0 0 0-2.7-.7l-.2.1a2 2 0 0 1-2 0l-.4-.3a2 2 0 0 1-1-1.7V4a2 2 0 0 0-2-2z"/>'
             '<circle cx="12" cy="12" r="3"/>'),
}


# ------------------------------------------------------------------ settings
def load_cfg():
    cfg = dict(DEFAULTS)
    try:
        cfg.update(json.loads(CONF_FILE.read_text(encoding="utf-8")))
    except Exception:
        pass
    return cfg


def save_cfg(cfg):
    try:
        CONF_DIR.mkdir(parents=True, exist_ok=True)
        CONF_FILE.write_text(json.dumps(cfg), encoding="utf-8")
    except OSError:
        pass


# ------------------------------------------------------------------ theme
def mix(a, b, t):
    return QColor(int(a.red() * (1 - t) + b.red() * t), int(a.green() * (1 - t) + b.green() * t),
                  int(a.blue() * (1 - t) + b.blue() * t))


def make_palette(accent, dark):
    a = QColor(accent)
    if not a.isValid():
        a = QColor(DEFAULTS["accent"])
    if dark:
        p = dict(bg="#14151A", surface="#1D1F26", surface2="#2B2E39", strip="#0E0F13", text="#E8E9EE",
                 muted="#9A9EAC", border="#2E313C", icon="#C9CCD6")
        acl = mix(a, QColor("white"), 0.38)
    else:
        p = dict(bg="#FFFFFF", surface="#F1F2F6", surface2="#E3E5EB", strip="#E6E8EE", text="#1B1D22",
                 muted="#5E6270", border="#D2D6DF", icon="#3A3E4B")
        acl = mix(a, QColor("black"), 0.25)
    p["ac"] = a.name()
    p["acl"] = acl.name()
    lum = 0.299 * a.red() + 0.587 * a.green() + 0.114 * a.blue()
    p["onac"] = "#14151A" if lum > 140 else "#FFFFFF"
    p["dark"] = dark
    return p


def fill(template, p, **extra):
    for k, v in {**{k: str(v) for k, v in p.items()}, **extra}.items():
        template = template.replace("@" + k + "@", v)
    return template


def svg_html(name, size=20, extra=""):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" {extra}>{ICONS[name]}</svg>')


def logo_svg(fill_color, cut, size):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 32 32" xmlns="http://www.w3.org/2000/svg">'
            f'<path d="M16 3l11 4v8c0 7-4.6 12-11 14C9.6 27 5 22 5 15V7z" fill="{fill_color}"/>'
            f'<circle cx="15" cy="14" r="4.5" fill="none" stroke="{cut}" stroke-width="2.2"/>'
            f'<path d="M18.5 17.5L22 21" stroke="{cut}" stroke-width="2.2" stroke-linecap="round"/></svg>')


def svg_icon(svg, size):
    r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    r.render(painter)
    painter.end()
    pm.setDevicePixelRatio(2)
    return QIcon(pm)


def icon(name, color, size=20):
    return svg_icon(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
                    f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>', size)


QSS = """
QMainWindow, QWidget#central {background:@bg@;}
QToolBar {background:@surface@;border:0;spacing:6px;padding:6px 10px;}
QToolButton {background:transparent;border:0;border-radius:18px;padding:0;}
QToolButton:hover {background:@surface2@;}
QLineEdit#url {background:@bg@;color:@text@;border:1px solid @border@;border-radius:19px;padding:7px 8px;
  font-size:14px;selection-background-color:@ac@;selection-color:@onac@;}
QTabWidget::pane {border:0;}
QTabBar {background:transparent;}
QWidget#strip {background:@strip@;}
QTabBar::tab {background:@strip@;color:@muted@;padding:9px 12px;min-width:150px;max-width:210px;
  border-top-left-radius:10px;border-top-right-radius:10px;margin-right:4px;}
QTabBar::tab:selected {background:@surface@;color:@text@;}
QStatusBar {background:@strip@;color:@muted@;} QStatusBar QLabel {color:@muted@;font-size:12px;}
QToolTip {background:@surface2@;color:@text@;border:1px solid @border@;padding:4px 8px;}
QFrame#box {background:@surface@;border:1px solid @border@;border-radius:14px;}
QLabel#ptitle {color:@text@;font-size:16px;font-weight:600;}
QLabel#psub {color:@muted@;font-size:13px;} QLabel#pnote {color:@muted@;font-size:11px;}
QPushButton#pbtn {background:@surface2@;color:@text@;border:0;border-radius:10px;font-size:14px;font-weight:500;}
QPushButton#pbtn:hover {background:@border@;}
QPushButton#plink {background:transparent;color:@acl@;border:0;font-size:12px;text-align:left;}
QPushButton#mode {background:@surface2@;color:@text@;border:0;border-radius:10px;font-size:12px;}
QPushButton#mode:checked {background:@ac@;color:@onac@;font-weight:600;}
QLineEdit#hex {background:@bg@;color:@text@;border:1px solid @border@;border-radius:8px;padding:6px 10px;font-size:14px;}
"""

NEWTAB_HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>New Tab</title>
<style>
*{box-sizing:border-box}html,body{height:100%;margin:0}
body{background-color:@bg@;background:@bgcss@;color:@text@;font-family:"Segoe UI",Inter,system-ui,sans-serif;
display:flex;flex-direction:column;align-items:center;justify-content:center;gap:26px;padding-bottom:30px}
nav{position:absolute;top:14px;right:26px;display:flex;gap:18px;font-size:15px}
nav a{display:flex;gap:7px;align-items:center;color:@text@;text-decoration:none}
#clk{font-size:15px;color:@muted@;font-weight:500}
.brand{display:flex;align-items:center;gap:16px}.brand h1{margin:0;font-size:52px;font-weight:700;letter-spacing:-1px}
.sbar{width:640px;max-width:90vw;height:56px;border-radius:14px;background:@surface2@;display:flex;align-items:center;
gap:10px;padding:0 14px 0 20px}
.sbar input{flex:1;background:none;border:0;outline:0;color:@text@;font-size:17px;font-family:inherit}
.sbar input::placeholder{color:@muted@}
.sbar button{background:none;border:0;color:@text@;cursor:pointer;display:flex;padding:6px;border-radius:8px}
.sbar button:hover{background:@border@}
.sbar:focus-within{box-shadow:0 0 0 2px @ac@}
.tag,#stat{margin:0;font-size:12px;color:@muted@}#stat{color:@acl@}
</style></head><body>
<nav><a href="@home@/about">@info@About</a><a href="@home@/preferences">@gear@Preferences</a></nav>
<div id="clk"></div>
<div class="brand">@logo@<h1>T-Engine</h1></div>
<form action="@home@/search" method="get" autocomplete="off"><div class="sbar">
<input name="q" id="q" placeholder="Search privately" aria-label="Search" autofocus>
<button type="button" id="clr" aria-label="Clear">@x@</button>
<button type="submit" aria-label="Search">@mag@</button></div></form>
<p class="tag">Searches stay on this device. No history, no accounts, no tracking.</p>
<p id="stat" hidden>Starting the search engine...</p>
<script>
function tick(){var d=new Date();document.getElementById('clk').textContent=
d.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})+' \\u00b7 '+d.toLocaleDateString([],{weekday:'long'});}
tick();setInterval(tick,20000);
document.getElementById('clr').onclick=function(){var q=document.getElementById('q');q.value='';q.focus();};
function poll(){fetch('@home@/',{mode:'no-cors'}).then(function(){document.getElementById('stat').hidden=true;})
.catch(function(){document.getElementById('stat').hidden=false;setTimeout(poll,2000);});}poll();
</script></body></html>"""

SEARX_CSS = """
:root{--te-bg:@bg@;--te-surface:@surface@;--te-surface2:@surface2@;--te-text:@text@;--te-muted:@muted@;
--te-border:@border@;--te-ac:@ac@;--te-acl:@acl@;--te-onac:@onac@;color-scheme:@scheme@}
"""

# The page theme itself lives in theme/tengine.css (served by the nginx proxy).
# This script only passes the app's color + mode to it, so the Appearance panel works on search pages.
SEARX_JS = """(function(){
if(!(location.hostname==='localhost'&&location.port==='8080'))return;
var css=@css@;
function apply(){var s=document.getElementById('te-style');if(!s){s=document.createElement('style');s.id='te-style';
(document.head||document.documentElement).appendChild(s);}s.textContent=css;}
apply();window.__teSetCss=function(c){css=c;apply();};
})();"""


# ------------------------------------------------------------------ helpers
def searx_up():
    try:
        with socket.create_connection(("127.0.0.1", 8080), timeout=0.5):
            return True
    except OSError:
        return False


def start_searxng():
    """Start the SearXNG container in the background (needs Docker running)."""
    def run():
        try:
            subprocess.run(["docker", "compose", "up", "-d"], check=False, cwd=BASE_DIR,
                           capture_output=True, timeout=180)
        except (OSError, subprocess.SubprocessError) as e:
            print("Could not start SearXNG automatically:", e)
    threading.Thread(target=run, daemon=True).start()


def to_url(text):
    t = text.strip()
    if not t:
        return QUrl(NEWTAB)
    if "://" in t:
        return QUrl(t)
    if t.startswith(("localhost", "127.0.0.1")):
        return QUrl("http://" + t)
    if " " not in t and "." in t:
        return QUrl("https://" + t)
    return QUrl(SEARCH + quote_plus(t))


def load_blocklist():
    path = BASE_DIR / "blocklist.txt"
    domains = set()
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.split("#")[0].strip().lower()
            if line:
                domains.add(line.split()[-1])
    return domains


# ------------------------------------------------------------------ privacy layer
class PrivacyInterceptor(QWebEngineUrlRequestInterceptor):
    """Blocks trackers/ads and upgrades HTTP to HTTPS."""

    def __init__(self, blocked):
        super().__init__()
        self.blocked = blocked
        self.blocked_count = 0

    def _is_blocked(self, host):
        parts = host.split(".")
        return any(".".join(parts[i:]) in self.blocked for i in range(len(parts) - 1))

    def interceptRequest(self, info):
        url = info.requestUrl()
        host = url.host().lower()
        if url.scheme() == "tengine" or host in LOCAL_HOSTS:
            return
        if self._is_blocked(host):
            info.block(True)
            self.blocked_count += 1
            return
        if HTTPS_ONLY and url.scheme() == "http":
            secure = QUrl(url)
            secure.setScheme("https")
            info.redirect(secure)


class Page(QWebEnginePage):
    def __init__(self, profile, window, parent=None):
        super().__init__(profile, parent)
        self.window_ref = window
        if hasattr(self, "permissionRequested"):  # Qt >= 6.8
            self.permissionRequested.connect(lambda p: p.deny())
        else:
            self.featurePermissionRequested.connect(
                lambda origin, feat: self.setFeaturePermission(
                    origin, feat, QWebEnginePage.PermissionPolicy.PermissionDeniedByUser))

    def createWindow(self, _type):  # target=_blank / window.open -> new tab
        return self.window_ref.new_tab(None).page()


class NewTabHandler(QWebEngineUrlSchemeHandler):
    """Serves tengine://newtab (our own start page) from memory."""

    def __init__(self, window):
        super().__init__(window)
        self.window_ref = window

    def requestStarted(self, job):
        buf = QBuffer(job)
        buf.setData(QByteArray(self.window_ref.newtab_html().encode("utf-8")))
        buf.open(QIODevice.OpenModeFlag.ReadOnly)
        job.reply(QByteArray(b"text/html"), buf)


# ------------------------------------------------------------------ colour picker
def clamp(v, lo, hi):
    return max(lo, min(hi, v))


class SVSquare(QWidget):
    picked = pyqtSignal(int, int)

    def __init__(self):
        super().__init__()
        self.setFixedSize(200, 160)
        self.h, self.s, self.v = 247, 127, 246

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 8, 8)
        p.setClipPath(path)
        g1 = QLinearGradient(0, 0, self.width(), 0)
        g1.setColorAt(0, QColor(255, 255, 255))
        g1.setColorAt(1, QColor.fromHsv(self.h, 255, 255))
        p.fillRect(self.rect(), QBrush(g1))
        g2 = QLinearGradient(0, 0, 0, self.height())
        g2.setColorAt(0, QColor(0, 0, 0, 0))
        g2.setColorAt(1, QColor(0, 0, 0))
        p.fillRect(self.rect(), QBrush(g2))
        x, y = self.s / 255 * (self.width() - 1), (1 - self.v / 255) * (self.height() - 1)
        p.setClipping(False)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("black"), 3))
        p.drawEllipse(QPointF(x, y), 6, 6)
        p.setPen(QPen(QColor("white"), 2))
        p.drawEllipse(QPointF(x, y), 6, 6)

    def _pick(self, e):
        pos = e.position()
        s = clamp(pos.x() / (self.width() - 1), 0, 1) * 255
        v = (1 - clamp(pos.y() / (self.height() - 1), 0, 1)) * 255
        self.s, self.v = int(s), int(v)
        self.update()
        self.picked.emit(self.s, self.v)

    mousePressEvent = _pick
    mouseMoveEvent = _pick


class HueBar(QWidget):
    picked = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.setFixedSize(16, 160)
        self.h = 247

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        g = QLinearGradient(0, 0, 0, self.height())
        for i in range(7):
            g.setColorAt(i / 6, QColor.fromHsv(min(i * 60, 359), 255, 255))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawRoundedRect(self.rect(), 8, 8)
        y = self.h / 359 * (self.height() - 8)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("black"), 3))
        p.drawRoundedRect(QRectF(-2, y, 20, 8), 4, 4)
        p.setPen(QPen(QColor("white"), 2))
        p.drawRoundedRect(QRectF(-2, y, 20, 8), 4, 4)

    def _pick(self, e):
        self.h = int(clamp(e.position().y() / (self.height() - 1), 0, 1) * 359)
        self.update()
        self.picked.emit(self.h)

    mousePressEvent = _pick
    mouseMoveEvent = _pick


class ColorPicker(QWidget):
    colorChanged = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.sv, self.hb = SVSquare(), HueBar()
        self.new, self.cur = QLabel(), QLabel()
        for w in (self.new, self.cur):
            w.setFixedSize(56, 34)
        self.hex = QLineEdit()
        self.hex.setObjectName("hex")
        self.hex.setFixedWidth(110)
        self.hex.editingFinished.connect(lambda: self.set_color(self.hex.text(), True))
        self.sv.picked.connect(self._sv)
        self.hb.picked.connect(self._hue)
        side = QVBoxLayout()
        for w in (QLabel("new"), self.new, self.cur, QLabel("current")):
            if isinstance(w, QLabel) and not w.text() == "":
                w.setObjectName("pnote")
                w.setAlignment(Qt.AlignmentFlag.AlignCenter)
            side.addWidget(w)
        side.setSpacing(2)
        top = QHBoxLayout()
        top.addWidget(self.sv)
        top.addWidget(self.hb)
        top.addLayout(side)
        top.setSpacing(12)
        row = QHBoxLayout()
        hx = QLabel("Hex")
        hx.setObjectName("psub")
        row.addWidget(hx)
        row.addWidget(self.hex)
        row.addStretch()
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.addLayout(top)
        col.addLayout(row)

    def start(self, hexc):
        self.cur.setStyleSheet(f"background:{hexc};border-radius:0 0 6px 6px;")
        self.set_color(hexc, False)

    def set_color(self, hexc, emit):
        c = QColor(hexc)
        if not c.isValid():
            return
        h, s, v, _ = c.getHsv()
        if h >= 0:
            self.sv.h = self.hb.h = h
        self.sv.s, self.sv.v = s, v
        self.sv.update()
        self.hb.update()
        self._show(c, emit)

    def _show(self, c, emit):
        self.hex.setText(c.name().upper())
        self.new.setStyleSheet(f"background:{c.name()};border-radius:6px 6px 0 0;")
        if emit:
            self.colorChanged.emit(c.name())

    def _sv(self, s, v):
        self.sv.s, self.sv.v = s, v
        self._emit()

    def _hue(self, h):
        self.sv.h = h
        self.sv.update()
        self._emit()

    def _emit(self):
        self._show(QColor.fromHsv(self.sv.h, self.sv.s, self.sv.v), True)


class AppearancePanel(QFrame):
    """Popup under the palette button: wallpaper, theme colour, light/dark mode."""

    def __init__(self, win):
        super().__init__(win, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.win = win
        self.setFixedWidth(372)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        box = QFrame()
        box.setObjectName("box")
        outer.addWidget(box)
        v = QVBoxLayout(box)
        v.setContentsMargins(18, 14, 18, 18)
        v.setSpacing(0)
        head = QHBoxLayout()
        t = QLabel("Appearance")
        t.setObjectName("ptitle")
        self.close_btn = QToolButton()
        self.close_btn.setFixedSize(28, 28)
        self.close_btn.clicked.connect(self.hide)
        head.addWidget(t)
        head.addStretch()
        head.addWidget(self.close_btn)
        v.addLayout(head)
        v.addSpacing(10)
        v.addWidget(self._sub("Wallpaper"))
        v.addSpacing(8)
        self.up = QPushButton("  Upload wallpaper")
        self.up.setObjectName("pbtn")
        self.up.setFixedHeight(44)
        self.up.setCursor(Qt.CursorShape.PointingHandCursor)
        self.up.clicked.connect(self._upload)
        v.addWidget(self.up)
        self.remove = QPushButton("Remove wallpaper")
        self.remove.setObjectName("plink")
        self.remove.clicked.connect(lambda: (self.hide(), win.clear_wallpaper()))
        v.addWidget(self.remove)
        v.addSpacing(14)
        v.addWidget(self._sub("Theme color"))
        v.addSpacing(8)
        self.picker = ColorPicker()
        self.picker.colorChanged.connect(win.set_accent)
        v.addWidget(self.picker)
        v.addSpacing(16)
        v.addWidget(self._sub("Mode"))
        v.addSpacing(8)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.group = QButtonGroup(self)
        self.modes = {}
        for key, label in (("light", "Light mode"), ("system", "System default"), ("dark", "Dark mode")):
            b = QPushButton(label)
            b.setObjectName("mode")
            b.setCheckable(True)
            b.setFixedHeight(40)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _c, k=key: win.set_mode(k))
            self.group.addButton(b)
            self.modes[key] = b
            row.addWidget(b)
        v.addLayout(row)

    @staticmethod
    def _sub(text):
        lab = QLabel(text)
        lab.setObjectName("psub")
        return lab

    def _upload(self):
        self.hide()
        self.win.pick_wallpaper()

    def sync(self):
        self.picker.start(self.win.cfg["accent"])
        self.modes[self.win.cfg["mode"]].setChecked(True)
        self.remove.setVisible(bool(self.win.cfg["wallpaper"]))
        self.up.setIcon(icon("upload", self.win.pal["text"], 20))
        self.close_btn.setIcon(icon("close", self.win.pal["icon"], 16))
        self.adjustSize()


class TabArea(QWidget):
    """Tab strip on top, then the toolbar, then the page (like the design)."""
    currentChanged = pyqtSignal(int)

    def __init__(self, toolbar, plus):
        super().__init__()
        self.bar = QTabBar()
        self.bar.setExpanding(False)
        self.bar.setDrawBase(False)
        self.bar.setElideMode(Qt.TextElideMode.ElideRight)
        self.stack = QStackedWidget()
        strip = QWidget()
        strip.setObjectName("strip")
        strip.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        row = QHBoxLayout(strip)
        row.setContentsMargins(10, 6, 10, 0)
        row.setSpacing(4)
        row.addWidget(self.bar)
        row.addWidget(plus, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch()
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        col.addWidget(strip)
        col.addWidget(toolbar)
        col.addWidget(self.stack, 1)
        self.bar.currentChanged.connect(self._changed)

    def _changed(self, i):
        self.stack.setCurrentIndex(i)
        self.currentChanged.emit(i)

    def tabBar(self):
        return self.bar

    def addTab(self, widget, text):
        self.stack.addWidget(widget)
        return self.bar.addTab(text)

    def removeTab(self, i):
        self.stack.removeWidget(self.stack.widget(i))
        self.bar.removeTab(i)

    def count(self):
        return self.bar.count()

    def widget(self, i):
        return self.stack.widget(i)

    def indexOf(self, widget):
        return self.stack.indexOf(widget)

    def currentWidget(self):
        return self.stack.currentWidget()

    def currentIndex(self):
        return self.bar.currentIndex()

    def setCurrentIndex(self, i):
        self.bar.setCurrentIndex(i)

    def setTabText(self, i, text):
        self.bar.setTabText(i, text)

    def setTabIcon(self, i, ic):
        self.bar.setTabIcon(i, ic)


# ------------------------------------------------------------------ main window
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg = load_cfg()
        self.pal = make_palette(self.cfg["accent"], self.is_dark())
        self.script = None
        self.setWindowTitle(APP)
        self.resize(1280, 820)

        # Off-the-record profile: nothing (history, cache, cookies) is written to disk.
        self.profile = QWebEngineProfile(self)
        self.profile.setHttpUserAgent(GENERIC_UA)
        self.profile.setHttpAcceptLanguage("en-US,en")
        self.profile.cookieStore().setCookieFilter(lambda req: not req.thirdParty)
        # The only cookie kept between runs: SearXNG's own "preferences" (language, categories...) on localhost
        self.profile.cookieStore().cookieAdded.connect(self.on_cookie_added)
        self.profile.cookieStore().cookieRemoved.connect(self.on_cookie_removed)
        self.restore_prefs_cookie()
        s = self.profile.settings()
        s.setAttribute(QWebEngineSettings.WebAttribute.WebRTCPublicInterfacesOnly, True)
        s.setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, False)
        self.interceptor = PrivacyInterceptor(load_blocklist())
        self.profile.setUrlRequestInterceptor(self.interceptor)
        self.profile.downloadRequested.connect(self.on_download)
        self.newtab_handler = NewTabHandler(self)
        self.profile.installUrlSchemeHandler(QByteArray(b"tengine"), self.newtab_handler)

        # Toolbar
        bar = QToolBar()
        bar.setMovable(False)
        bar.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)
        for name, tip, fn in (("back", "Back", lambda: self.cur().back()),
                              ("fwd", "Forward", lambda: self.cur().forward()),
                              ("reload", "Reload", lambda: self.cur().reload()),
                              ("home", "Home", lambda: self.cur().setUrl(QUrl(NEWTAB)))):
            bar.addWidget(self.tool_btn(name, tip, fn))
        self.urlbar = QLineEdit()
        self.urlbar.setObjectName("url")
        self.urlbar.setPlaceholderText("Search with T-Engine or enter address")
        self.urlbar.returnPressed.connect(lambda: self.cur().setUrl(to_url(self.urlbar.text())))
        self.lock_act = QAction(self)
        self.copy_act = QAction("Copy URL", self)
        self.copy_act.triggered.connect(self.copy_url)
        self.urlbar.addAction(self.lock_act, QLineEdit.ActionPosition.LeadingPosition)
        self.urlbar.addAction(self.copy_act, QLineEdit.ActionPosition.TrailingPosition)
        bar.addWidget(self.urlbar)
        self.pal_btn = self.tool_btn("palette", "Appearance: wallpaper, color, mode", self.toggle_panel, 44, 28)
        bar.addWidget(self.pal_btn)
        self.panel = AppearancePanel(self)

        # Tabs: strip above the toolbar
        self.plus = self.tool_btn("plus", "New tab (Ctrl+T)", lambda: self.new_tab(QUrl(NEWTAB)), 30, 18)
        self.tabs = TabArea(bar, self.plus)
        self.tabs.currentChanged.connect(lambda *_: self.sync_urlbar())
        self.setCentralWidget(self.tabs)

        # Status bar
        self.status_left = QLabel("Private session: nothing saved to disk")
        self.status_right = QLabel()
        self.statusBar().addWidget(self.status_left, 1)
        self.statusBar().addPermanentWidget(self.status_right)
        t = QTimer(self)
        t.timeout.connect(self.update_status)
        t.start(500)
        self.apply_timer = QTimer(self)
        self.apply_timer.setSingleShot(True)
        self.apply_timer.timeout.connect(self.apply_theme)

        for key, fn in (("Ctrl+T", lambda: self.new_tab(QUrl(NEWTAB))), ("Ctrl+W", lambda: self.close_tab(
                self.tabs.currentIndex())), ("Ctrl+L", lambda: (self.urlbar.setFocus(), self.urlbar.selectAll())),
                ("F5", lambda: self.cur().reload())):
            QShortcut(QKeySequence(key), self, activated=fn)
        try:
            QGuiApplication.styleHints().colorSchemeChanged.connect(lambda *_: self.apply_timer.start(50))
        except AttributeError:
            pass

        self.apply_theme(first=True)
        if not searx_up():
            start_searxng()
        self.new_tab(QUrl(NEWTAB))

    # ---- theme
    def is_dark(self):
        mode = self.cfg["mode"]
        if mode == "system":
            try:
                return QGuiApplication.styleHints().colorScheme() != Qt.ColorScheme.Light
            except AttributeError:
                return True
        return mode != "light"

    def tool_btn(self, name, tip, fn, size=36, isz=20):
        b = QToolButton()
        b.setFixedSize(size, size)
        b.setIconSize(QSize(isz, isz))
        b.setToolTip(tip)
        b.setProperty("ic", name)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(fn)
        b.setIcon(icon(name, self.pal["icon"], isz))
        return b

    def apply_theme(self, first=False):
        self.pal = p = make_palette(self.cfg["accent"], self.is_dark())
        QApplication.instance().setStyleSheet(fill(QSS, p))
        for b in self.findChildren(QToolButton):
            name = b.property("ic")
            if name:
                b.setIcon(icon(name, p["icon"], b.iconSize().width()))
        self.copy_act.setIcon(icon("copy", p["icon"], 18))
        logo = svg_icon(logo_svg(p["ac"], p["bg"], 32), 16)
        self.setWindowIcon(svg_icon(logo_svg(p["ac"], "#14151A", 64), 32))
        for i in range(self.tabs.count()):
            self.tabs.setTabIcon(i, logo)
            btn = self.tabs.tabBar().tabButton(i, QTabBar.ButtonPosition.RightSide)
            if btn:
                btn.setIcon(icon("close", p["icon"], 14))
        self.sync_urlbar()
        self.refresh_pages(first)

    def searx_css(self):
        return fill(SEARX_CSS, self.pal, scheme="dark" if self.pal["dark"] else "light")

    def refresh_pages(self, first=False):
        css = self.searx_css()
        src = SEARX_JS.replace("@css@", json.dumps(css))
        coll = self.profile.scripts()
        if self.script is not None:
            coll.remove(self.script)
        self.script = QWebEngineScript()
        self.script.setName("te-theme")
        self.script.setSourceCode(src)
        self.script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
        self.script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        self.script.setRunsOnSubFrames(False)
        coll.insert(self.script)
        if first:
            return
        for i in range(self.tabs.count()):
            v = self.tabs.widget(i)
            if v.url().scheme() == "tengine":
                v.reload()
            else:
                v.page().runJavaScript("window.__teSetCss&&window.__teSetCss(%s)" % json.dumps(css))

    def newtab_html(self):
        p = self.pal
        bgcss = p["bg"]
        if self.cfg["wallpaper"] and WALL_FILE.exists():
            b64 = base64.b64encode(WALL_FILE.read_bytes()).decode()
            ov = "rgba(10,10,14,.45)" if p["dark"] else "rgba(255,255,255,.35)"
            bgcss = f"linear-gradient({ov},{ov}),url(data:image/jpeg;base64,{b64}) center/cover no-repeat fixed"
        return fill(NEWTAB_HTML, p, bgcss=bgcss, home=HOME, logo=logo_svg(p["ac"], p["bg"], 72),
                    info=svg_html("info", 22), gear=svg_html("gear", 24), x=svg_html("close", 20),
                    mag=svg_html("search", 22))

    def set_accent(self, hexc):
        self.cfg["accent"] = hexc
        self.apply_timer.start(150)

    def set_mode(self, mode):
        self.cfg["mode"] = mode
        save_cfg(self.cfg)
        self.apply_theme()

    def pick_wallpaper(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose wallpaper", "", "Images (*.png *.jpg *.jpeg *.webp *.bmp)")
        if not path:
            return
        img = QImage(path)
        if img.isNull():
            self.statusBar().showMessage("Could not open that image", 4000)
            return
        if img.width() > 1920 or img.height() > 1080:
            img = img.scaled(1920, 1080, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        CONF_DIR.mkdir(parents=True, exist_ok=True)
        img.save(str(WALL_FILE), "JPEG", 85)
        self.cfg["wallpaper"] = True
        save_cfg(self.cfg)
        self.refresh_pages()

    def clear_wallpaper(self):
        self.cfg["wallpaper"] = False
        save_cfg(self.cfg)
        self.refresh_pages()

    def toggle_panel(self):
        if self.panel.isVisible():
            self.panel.hide()
            return
        self.panel.sync()
        pt = self.pal_btn.mapToGlobal(QPoint(self.pal_btn.width() - self.panel.width(), self.pal_btn.height() + 6))
        self.panel.move(pt)
        self.panel.show()

    # ---- tabs
    def cur(self):
        return self.tabs.currentWidget()

    def new_tab(self, url):
        view = QWebEngineView()
        view.setPage(Page(self.profile, self, view))
        i = self.tabs.addTab(view, "New Tab")
        self.tabs.setCurrentIndex(i)
        self.tabs.setTabIcon(i, svg_icon(logo_svg(self.pal["ac"], self.pal["bg"], 32), 16))
        close = QToolButton()
        close.setIcon(icon("close", self.pal["icon"], 14))
        close.setFixedSize(22, 22)
        close.clicked.connect(lambda: self.close_tab(self.tabs.indexOf(view)))
        self.tabs.tabBar().setTabButton(i, QTabBar.ButtonPosition.RightSide, close)
        view.titleChanged.connect(lambda t, v=view: self.tabs.setTabText(self.tabs.indexOf(v), (t or "New Tab")[:26]))
        view.urlChanged.connect(lambda _u, v=view: self.sync_urlbar() if v is self.cur() else None)
        if url:
            view.setUrl(url)
        return view

    def close_tab(self, i):
        if i < 0:
            return
        if self.tabs.count() == 1:
            self.cur().setUrl(QUrl(NEWTAB))
            return
        w = self.tabs.widget(i)
        self.tabs.removeTab(i)
        w.deleteLater()

    def sync_urlbar(self):
        v = self.cur()
        if v is None:
            return
        u = v.url()
        secure = u.scheme() in ("https", "tengine") or u.host() in LOCAL_HOSTS
        self.lock_act.setIcon(icon("lock" if secure else "unlock", self.pal["icon"], 18))
        if not self.urlbar.hasFocus():
            self.urlbar.setText("" if u.scheme() == "tengine" else u.toString())

    def copy_url(self):
        u = self.cur().url()
        if u.scheme() == "tengine":
            return
        QApplication.clipboard().setText(u.toString())
        QToolTip.showText(self.urlbar.mapToGlobal(QPoint(self.urlbar.width() - 110, self.urlbar.height())),
                          "Link copied", self.urlbar)

    def update_status(self):
        self.status_right.setText(f"HTTPS only · 3rd-party cookies blocked · {self.interceptor.blocked_count} blocked")

    @staticmethod
    def _prefs_value(c):
        if bytes(c.name()).decode("ascii", "ignore") == "preferences" and c.domain().lstrip(".") in LOCAL_HOSTS:
            return bytes(c.value()).decode("ascii", "ignore")
        return None

    def on_cookie_added(self, c):
        v = self._prefs_value(c)
        if v and v != self.cfg.get("searx_prefs"):
            self.cfg["searx_prefs"] = v
            save_cfg(self.cfg)

    def on_cookie_removed(self, c):
        v = self._prefs_value(c)
        if v and v == self.cfg.get("searx_prefs"):  # a reset, not a replacement
            self.cfg["searx_prefs"] = ""
            save_cfg(self.cfg)

    def restore_prefs_cookie(self):
        v = self.cfg.get("searx_prefs")
        if not v:
            return
        c = QNetworkCookie(QByteArray(b"preferences"), QByteArray(v.encode("ascii", "ignore")))
        c.setDomain("localhost")
        c.setPath("/")
        c.setExpirationDate(QDateTime.currentDateTime().addYears(1))
        self.profile.cookieStore().setCookie(c, QUrl(HOME))

    def on_download(self, dl):
        dl.setDownloadDirectory(str(Path.home() / "Downloads"))
        dl.accept()
        self.statusBar().showMessage(f"Downloading {dl.downloadFileName()} to Downloads", 4000)

    def closeEvent(self, e):
        save_cfg(self.cfg)
        super().closeEvent(e)


def register_scheme():
    sch = QWebEngineUrlScheme(QByteArray(b"tengine"))
    sch.setSyntax(QWebEngineUrlScheme.Syntax.Host)
    sch.setDefaultPort(QWebEngineUrlScheme.SpecialPort.PortUnspecified.value)
    sch.setFlags(QWebEngineUrlScheme.Flag.SecureScheme)
    QWebEngineUrlScheme.registerScheme(sch)


if __name__ == "__main__":
    register_scheme()  # must happen before QApplication is created
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())
