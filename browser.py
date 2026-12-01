"""
PrivateBrowser - a privacy-focused browser built on PyQt6 + Chromium (QtWebEngine)
with SearXNG (self-hosted on localhost) as the default search engine.
"""
import socket
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import quote_plus

from PyQt6.QtCore import QTimer, QUrl, Qt
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineSettings,
    QWebEngineUrlRequestInterceptor,
)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import (
    QApplication, QLabel, QLineEdit, QMainWindow, QTabWidget, QToolBar, QToolButton,
)

BASE_DIR = Path(__file__).parent
HOME = "http://localhost:8080"
SEARCH = HOME + "/search?q="
LOCAL_HOSTS = {"localhost", "127.0.0.1"}
HTTPS_ONLY = True  # upgrade http:// to https:// (set False if a site you need has no HTTPS)
GENERIC_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")


# ---------------------------------------------------------------- helpers
def load_blocklist():
    path = BASE_DIR / "blocklist.txt"
    domains = set()
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.split("#")[0].strip().lower()
            if not line:
                continue
            parts = line.split()
            domains.add(parts[-1])
    return domains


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
            subprocess.run(["docker", "compose", "up", "-d"], cwd=BASE_DIR,
                           capture_output=True, timeout=180)
        except Exception as e:
            print("Could not start SearXNG automatically:", e)
    threading.Thread(target=run, daemon=True).start()


def to_url(text):
    t = text.strip()
    if not t:
        return QUrl(HOME)
    if "://" in t:
        return QUrl(t)
    if t.startswith(("localhost", "127.0.0.1")):
        return QUrl("http://" + t)
    if " " not in t and "." in t:
        return QUrl("https://" + t)
    return QUrl(SEARCH + quote_plus(t))


# ---------------------------------------------------------------- privacy layer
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
        if host in LOCAL_HOSTS:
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
        # Deny camera, mic, location, notifications, etc.
        if hasattr(self, "permissionRequested"):          # Qt >= 6.8
            self.permissionRequested.connect(lambda p: p.deny())
        else:
            self.featurePermissionRequested.connect(
                lambda origin, feat: self.setFeaturePermission(
                    origin, feat, QWebEnginePage.PermissionPolicy.PermissionDeniedByUser))

    def createWindow(self, _type):  # target=_blank / window.open -> new tab
        return self.window_ref.new_tab(None).page()


# ---------------------------------------------------------------- main window
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PrivateBrowser")
        self.resize(1280, 820)

        # Off-the-record profile: nothing (history, cache, cookies) is written to disk.
        self.profile = QWebEngineProfile(self)
        self.profile.setHttpUserAgent(GENERIC_UA)
        self.profile.setHttpAcceptLanguage("en-US,en")
        self.profile.cookieStore().setCookieFilter(lambda req: not req.thirdParty)  # block 3rd-party cookies
        s = self.profile.settings()
        s.setAttribute(QWebEngineSettings.WebAttribute.WebRTCPublicInterfacesOnly, True)  # no local-IP leak
        s.setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, False)
        s.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
        self.interceptor = PrivacyInterceptor(load_blocklist())
        self.profile.setUrlRequestInterceptor(self.interceptor)
        self.profile.downloadRequested.connect(self.on_download)

        # Tabs
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self.sync_urlbar)
        self.setCentralWidget(self.tabs)

        # Toolbar
        bar = QToolBar()
        bar.setMovable(False)
        self.addToolBar(bar)
        for label, fn in [("◀", lambda: self.cur().back()), ("▶", lambda: self.cur().forward()),
                          ("⟳", lambda: self.cur().reload()), ("⌂", lambda: self.cur().setUrl(QUrl(HOME)))]:
            b = QToolButton()
            b.setText(label)
            b.clicked.connect(fn)
            bar.addWidget(b)
        self.urlbar = QLineEdit()
        self.urlbar.setPlaceholderText("Search with SearXNG or enter address")
        self.urlbar.returnPressed.connect(lambda: self.cur().setUrl(to_url(self.urlbar.text())))
        bar.addWidget(self.urlbar)
        plus = QToolButton()
        plus.setText("+")
        plus.clicked.connect(lambda: self.new_tab(QUrl(HOME)))
        bar.addWidget(plus)

        # Status bar: blocked counter
        self.shield = QLabel("🛡 Blocked: 0")
        self.statusBar().addPermanentWidget(self.shield)
        timer = QTimer(self)
        timer.timeout.connect(lambda: self.shield.setText(f"🛡 Blocked: {self.interceptor.blocked_count}"))
        timer.start(500)

        # Shortcuts
        QShortcut(QKeySequence("Ctrl+T"), self, activated=lambda: self.new_tab(QUrl(HOME)))
        QShortcut(QKeySequence("Ctrl+W"), self, activated=lambda: self.close_tab(self.tabs.currentIndex()))
        QShortcut(QKeySequence("Ctrl+L"), self, activated=lambda: (self.urlbar.setFocus(), self.urlbar.selectAll()))
        QShortcut(QKeySequence("F5"), self, activated=lambda: self.cur().reload())

        # First tab (+ auto-start SearXNG if needed)
        if searx_up():
            self.new_tab(QUrl(HOME))
        else:
            view = self.new_tab(None)
            view.setHtml("<h2 style='font-family:sans-serif'>Starting search engine…</h2>"
                         "<p style='font-family:sans-serif'>Make sure Docker Desktop is running.</p>")
            start_searxng()
            self.wait = QTimer(self)
            self.wait.timeout.connect(lambda: self._on_ready(view))
            self.wait.start(1000)

    def _on_ready(self, view):
        if searx_up():
            self.wait.stop()
            view.setUrl(QUrl(HOME))

    # ---- tab management
    def cur(self):
        return self.tabs.currentWidget()

    def new_tab(self, url):
        view = QWebEngineView()
        view.setPage(Page(self.profile, self, view))
        i = self.tabs.addTab(view, "New Tab")
        self.tabs.setCurrentIndex(i)
        view.titleChanged.connect(lambda t, v=view: self.tabs.setTabText(self.tabs.indexOf(v), t[:24] or "New Tab"))
        view.urlChanged.connect(lambda u, v=view: self.sync_urlbar() if v is self.cur() else None)
        if url:
            view.setUrl(url)
        return view

    def close_tab(self, i):
        if self.tabs.count() == 1:
            self.cur().setUrl(QUrl(HOME))
            return
        w = self.tabs.widget(i)
        self.tabs.removeTab(i)
        w.deleteLater()

    def sync_urlbar(self, *_):
        if self.cur():
            u = self.cur().url().toString()
            self.urlbar.setText("" if u.startswith(HOME) and "/search" not in u else u)

    def on_download(self, dl):
        dl.setDownloadDirectory(str(Path.home() / "Downloads"))
        dl.accept()
        self.statusBar().showMessage(f"Downloading {dl.downloadFileName()} to Downloads", 4000)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())
