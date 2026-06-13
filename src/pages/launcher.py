"""pages/launcher.py — Game library with large portrait cover-art cards."""
import os, sys, hashlib, threading, urllib.request, ssl
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QGridLayout, QStackedWidget, QSizePolicy,
    QLineEdit, QApplication, QLayout,
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer, QSize, QRect, QRectF, QPoint
from PyQt5.QtGui import (
    QColor, QFont, QPixmap, QPainter, QBrush, QPen,
    QPainterPath, QLinearGradient, QRadialGradient, QImage,
)
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from styles import (GlassCard, GreenBtn, OutlineBtn,
                    make_label, accent_bar, hline,
                    S_GREEN, S_T1, S_T2, S_T3, S_RED, S_YELLOW, S_BLUE, S_GDIM)
import game_scanner as gs

COVER_CACHE = os.path.expanduser("~/.cache/ar1thm3tic/covers")
os.makedirs(COVER_CACHE, exist_ok=True)

SOURCE_GRAD = {
    "steam":   [QColor("#1b2838"), QColor("#0d1b2a")],
    "lutris":  [QColor("#3a1a0a"), QColor("#1a0800")],
    "heroic":  [QColor("#1a0a3a"), QColor("#08001a")],
    "flatpak": [QColor("#0a1a3a"), QColor("#00081a")],
}
SOURCE_LABEL = {"steam":"Steam","lutris":"Lutris","heroic":"Heroic","flatpak":"Flatpak"}

# ── Art fetcher (async, cached) ───────────────────────────────────────────────
def _cache_path(url: str) -> str:
    return os.path.join(COVER_CACHE, hashlib.md5(url.encode()).hexdigest() + ".jpg")

def _steam_art_url(app_id: str) -> str:
    raw = app_id.replace("steam_","")
    return f"https://cdn.cloudflare.steamstatic.com/steam/apps/{raw}/library_600x900.jpg"

def _heroic_local_art(app_id: str) -> str:
    """Check if Heroic already cached the art locally."""
    raw = app_id.replace("heroic_epic_","").replace("heroic_gog_","")
    for root in [
        os.path.expanduser("~/.config/heroic/images"),
        os.path.expanduser("~/.var/app/com.heroicgameslauncher.hgl/config/heroic/images"),
    ]:
        for ext in (".jpg",".png",".webp"):
            p = os.path.join(root, raw + ext)
            if os.path.exists(p): return p
    return ""

def _lutris_local_art(app_id: str) -> str:
    raw = app_id.replace("lutris_","")
    for root in [os.path.expanduser("~/.local/share/lutris/coverart")]:
        for ext in (".jpg",".png",".gif"):
            p = os.path.join(root, raw + ext)
            if os.path.exists(p): return p
    return ""

class ArtFetcher(QThread):
    ready = pyqtSignal(str, QPixmap)   # app_id, pixmap

    def __init__(self, app_id: str, source: str):
        super().__init__()
        self._app_id = app_id
        self._source = source

    def run(self):
        pix = self._load()
        if pix and not pix.isNull():
            self.ready.emit(self._app_id, pix)

    def _load(self):
        # 1. Check local Heroic / Lutris cache first
        if self._source == "heroic":
            p = _heroic_local_art(self._app_id)
            if p:
                pix = QPixmap(p)
                if not pix.isNull(): return pix.scaled(200,280, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)

        if self._source == "lutris":
            p = _lutris_local_art(self._app_id)
            if p:
                pix = QPixmap(p)
                if not pix.isNull(): return pix.scaled(200,280, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)

        # 2. Check disk cache
        if self._source == "steam":
            url = _steam_art_url(self._app_id)
            cached = _cache_path(url)
            if os.path.exists(cached):
                pix = QPixmap(cached)
                if not pix.isNull(): return pix.scaled(200,280, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)

            # 3. Fetch from network
            try:
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                req = urllib.request.Request(url, headers={
                    "User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
                    "Referer":"https://store.steampowered.com",
                })
                data = urllib.request.urlopen(req, context=ctx, timeout=8).read()
                if data and len(data) > 1000:
                    with open(cached,"wb") as f: f.write(data)
                    img = QImage()
                    img.loadFromData(data)
                    if not img.isNull():
                        return QPixmap.fromImage(img).scaled(200,280,Qt.KeepAspectRatioByExpanding,Qt.SmoothTransformation)
            except Exception:
                pass

        return None


# ── Portrait game card ────────────────────────────────────────────────────────
CARD_W, CARD_H = 200, 280

class GameCard(QFrame):
    launch_req   = pyqtSignal(object)
    fav_toggled  = pyqtSignal(object)

    def __init__(self, game: gs.Game, parent=None):
        super().__init__(parent)
        self.game    = game
        self._pixmap = None
        self._glow   = 0.0
        self._tglow  = 0.0
        self._selected = False
        self.setFixedSize(CARD_W, CARD_H)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(f"{game.name}\n{game.size_str}  •  {SOURCE_LABEL.get(game.source,game.source)}")
        pass  # solid bg

        t = QTimer(self); t.timeout.connect(self._tick); t.start(16)
        self._fetch_art()

    def _fetch_art(self):
        self._fetcher = ArtFetcher(self.game.app_id, self.game.source)
        self._fetcher.ready.connect(self._on_art)
        self._fetcher.start()

    def _on_art(self, app_id, pix):
        if app_id == self.game.app_id:
            self._pixmap = pix
            self.update()

    def set_selected(self, on: bool):
        self._selected = on
        self._tglow = 1.0 if on else 0.0

    def enterEvent(self, e): self._tglow = 1.0
    def leaveEvent(self, e):
        if not self._selected: self._tglow = 0.0

    def mouseDoubleClickEvent(self, e):
        self.launch_req.emit(self.game)

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton:
            self.fav_toggled.emit(self.game)

    def _tick(self):
        d = self._tglow - self._glow
        if abs(d) > 0.005:
            self._glow += d * 0.14
            self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        W, H, r = CARD_W, CARD_H, 12

        path = QPainterPath()
        path.addRoundedRect(QRectF(0,0,W,H), r, r)
        p.setClipPath(path)

        # ── Cover art or gradient placeholder ──
        if self._pixmap and not self._pixmap.isNull():
            px = self._pixmap
            # Center-crop to card size
            sx = max(0, (px.width()  - W) // 2)
            sy = max(0, (px.height() - H) // 2)
            src = QRect(sx, sy, min(px.width(),W), min(px.height(),H))
            p.drawPixmap(QRect(0,0,W,H), px, src)
        else:
            # Gradient placeholder
            cols = SOURCE_GRAD.get(self.game.source, [QColor("#1a1a2a"), QColor("#0a0a1a")])
            grad = QLinearGradient(0,0,W,H)
            grad.setColorAt(0, cols[0]); grad.setColorAt(1, cols[1])
            p.fillPath(path, grad)
            # Initials
            initials = "".join(w[0].upper() for w in self.game.name.split()[:3]) or "?"
            p.setPen(QColor(255,255,255,35))
            f = QFont("Ubuntu",36,QFont.Bold); p.setFont(f)
            p.drawText(QRectF(0,0,W,H-60), Qt.AlignCenter, initials)

        # ── Bottom info overlay ──
        # Dark gradient over bottom third
        ov = QLinearGradient(0, H*0.5, 0, H)
        ov.setColorAt(0, QColor(0,0,0,0))
        ov.setColorAt(0.4, QColor(0,0,0,160))
        ov.setColorAt(1,   QColor(0,0,0,220))
        p.fillRect(QRect(0,0,W,H), ov)

        # Source badge (top-left)
        src_label = SOURCE_LABEL.get(self.game.source, self.game.source)
        src_col = {"steam":S_BLUE,"lutris":S_YELLOW,"heroic":"#a066ff","flatpak":S_GREEN}.get(self.game.source, S_T2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0,0,0,140))
        p.drawRoundedRect(QRectF(8,8,52,18), 4,4)
        p.setPen(QColor(src_col))
        f2 = QFont("Ubuntu",8,QFont.Bold); p.setFont(f2)
        p.drawText(QRect(8,8,52,18), Qt.AlignCenter, src_label)

        # Favourite star (top-right)
        star_col = QColor(S_GREEN) if self.game.favourite else QColor(255,255,255,50)
        p.setPen(star_col)
        f3 = QFont("Ubuntu",14); p.setFont(f3)
        p.drawText(QRect(W-26,6,22,22), Qt.AlignCenter, "★")

        # Game name (bottom)
        p.setPen(QColor(255,255,255,240))
        fn = QFont("Ubuntu",11,QFont.Bold); p.setFont(fn)
        name = self.game.name
        # Word-wrap into max 2 lines manually
        fm = p.fontMetrics()
        if fm.horizontalAdvance(name) > W-16:
            # Try to split
            words = name.split()
            line1, line2 = "", ""
            for w in words:
                test = (line1 + " " + w).strip()
                if fm.horizontalAdvance(test) <= W-16:
                    line1 = test
                else:
                    line2 = (line2 + " " + w).strip()
            if line2:
                p.drawText(QRect(8, H-46, W-16, 20), Qt.AlignLeft|Qt.AlignVCenter, line1)
                p.setPen(QColor(255,255,255,180))
                fs = QFont("Ubuntu",10); p.setFont(fs)
                p.drawText(QRect(8, H-26, W-16, 20), Qt.AlignLeft|Qt.AlignVCenter, line2[:22])
            else:
                p.drawText(QRect(8, H-34, W-16, 26), Qt.AlignLeft|Qt.AlignVCenter, line1)
        else:
            p.drawText(QRect(8, H-34, W-16, 26), Qt.AlignLeft|Qt.AlignVCenter, name)

        # Size label
        p.setPen(QColor(255,255,255,100))
        fs2 = QFont("Ubuntu",8); p.setFont(fs2)
        p.drawText(QRect(8, H-12, W-16, 12), Qt.AlignLeft, self.game.size_str)

        # ── Hover / selected border glow ──
        p.setClipping(False)
        if self._glow > 0.05:
            border_col = QColor(68,214,44, int(self._glow*200))
            p.setPen(QPen(border_col, 2.5))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(1,1,W-2,H-2), r, r)
            # Outer soft glow
            for thickness, alpha_mul in [(12,0.12),(7,0.22),(3,0.5)]:
                c2 = QColor(68,214,44,int(self._glow*255*alpha_mul))
                p.setPen(QPen(c2, thickness))
                p.drawRoundedRect(QRectF(0,0,W,H), r,r)


# ── Flow layout (wrapping grid) ───────────────────────────────────────────────
class FlowLayout(QLayout):
    """Qt flow layout — wraps cards like Heroic does."""
    def __init__(self, parent=None, h_spacing=14, v_spacing=14):
        super().__init__(parent)
        self._items = []
        self._h_gap = h_spacing
        self._v_gap = v_spacing

    def addItem(self, item): self._items.append(item)
    def count(self): return len(self._items)
    def itemAt(self, i): return self._items[i] if 0 <= i < len(self._items) else None
    def takeAt(self, i):
        if 0 <= i < len(self._items): return self._items.pop(i)
        return None
    def hasHeightForWidth(self): return True

    def heightForWidth(self, width):
        return self._do_layout(QRect(0,0,width,0), test=True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do_layout(rect, test=False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        return s + QSize(2*self.contentsMargins().left(), 2*self.contentsMargins().top())

    def _do_layout(self, rect, test):
        l, t, r2, b = self.getContentsMargins()
        eff = rect.adjusted(l, t, -r2, -b)
        x, y, row_h = eff.x(), eff.y(), 0
        for it in self._items:
            w = it.widget()
            if not w: continue
            sw = it.sizeHint().width(); sh = it.sizeHint().height()
            next_x = x + sw + self._h_gap
            if next_x - self._h_gap > eff.right() and row_h > 0:
                x = eff.x(); y += row_h + self._v_gap; row_h = 0; next_x = x + sw + self._h_gap
            if not test:
                it.setGeometry(QRect(QPoint(x,y), QSize(sw,sh)))
            x = next_x; row_h = max(row_h, sh)
        return y + row_h - rect.y() + b


# ── Game grid using FlowLayout ────────────────────────────────────────────────
class GameGrid(QWidget):
    def __init__(self):
        super().__init__()
        pass  # solid bg
        self._layout = FlowLayout(self, h_spacing=14, v_spacing=14)
        self.setLayout(self._layout)
        self._cards = []

    def populate(self, games):
        for c in self._cards:
            self._layout.removeWidget(c)
            c.setParent(None); c.deleteLater()
        self._cards.clear()

        for g in games:
            card = GameCard(g)
            card.launch_req.connect(lambda game: gs.launch_game(game))
            card.fav_toggled.connect(self._toggle_fav)
            self._layout.addWidget(card)
            self._cards.append(card)
        self.adjustSize()

    def _toggle_fav(self, game):
        gs.toggle_favourite(game)
        for c in self._cards:
            if c.game.app_id == game.app_id:
                c.update()


# ── Scan worker ───────────────────────────────────────────────────────────────
class ScanWorker(QThread):
    done = pyqtSignal(list)
    def run(self): self.done.emit(gs.scan_all())


# ── Not-installed widget ──────────────────────────────────────────────────────
PLATFORM_INFO = {
    "steam": {
        "label":"Steam","icon":"🟦",
        "msg":"Steam is not installed. Install Steam and try again.\n\nInstall:\n  sudo apt install steam\n\nOr: https://store.steampowered.com/about/",
    },
    "lutris": {
        "label":"Lutris","icon":"🍷",
        "msg":"Lutris is not installed. Install Lutris and try again.\n\nInstall:\n  sudo apt install lutris\n\nOr: https://lutris.net/downloads",
    },
    "heroic": {
        "label":"Heroic Games Launcher","icon":"🦸",
        "msg":"Heroic Games Launcher is not installed. Install Heroic and try again.\n\nInstall via Flatpak:\n  flatpak install com.heroicgameslauncher.hgl\n\nOr: https://heroicgameslauncher.com",
    },
    "flatpak": {
        "label":"Flatpak","icon":"📦",
        "msg":"Flatpak is not installed.\n\nUbuntu / Debian:\n  sudo apt install flatpak\n  sudo apt install gnome-software-plugin-flatpak\n  flatpak remote-add --if-not-exists flathub\n    https://dl.flathub.org/repo/flathub.flatpakrepo\n\nFedora:  (built-in, just add Flathub remote above)\nArch:  sudo pacman -S flatpak\n\nLog out and back in after installing.",
    },
}

def not_installed_widget(key):
    info = PLATFORM_INFO[key]
    w = QWidget(); w.setAttribute(Qt.WA_TranslucentBackground)
    lay = QVBoxLayout(w); lay.setAlignment(Qt.AlignCenter); lay.setSpacing(14)
    lay.addWidget(make_label(info["icon"], 52))
    title = make_label(f"{info['label']} is not installed.", 16, bold=True)
    title.setAlignment(Qt.AlignCenter); lay.addWidget(title)
    guide = QLabel(info["msg"].replace("\n","<br>"))
    guide.setWordWrap(True); guide.setAlignment(Qt.AlignCenter)
    guide.setStyleSheet(f"color:{S_T2};font-size:12px;background:transparent;line-height:1.9;font-family:monospace;")
    lay.addWidget(guide)
    return w


# ── Platform page ─────────────────────────────────────────────────────────────
class PlatformPage(QWidget):
    def __init__(self, key):
        super().__init__()
        pass  # solid bg
        self._key = key
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(0,0,0,0)

    def populate(self, games, installed):
        while self._lay.count():
            it = self._lay.takeAt(0)
            if it.widget(): it.widget().deleteLater()

        info = PLATFORM_INFO[self._key]
        hdr = QHBoxLayout()
        hdr.addWidget(make_label(f"{info['icon']}  {info['label']}", 16, True))
        hdr.addStretch()
        hdr.addWidget(make_label("✓ Installed" if installed else "Not installed", 11,
                                  color=S_GREEN if installed else S_T3))
        self._lay.addLayout(hdr)
        self._lay.addWidget(accent_bar())
        self._lay.addSpacing(8)

        if not installed:
            self._lay.addWidget(not_installed_widget(self._key))
        elif not games:
            e = make_label(f"No {info['label']} games found.", 13, color=S_T2)
            e.setAlignment(Qt.AlignCenter); self._lay.addWidget(e)
        else:
            grid = GameGrid(); grid.populate(games)
            sa = QScrollArea(); sa.setWidget(grid); sa.setWidgetResizable(True)
            sa.setFrameShape(QFrame.NoFrame)
            sa.setStyleSheet("background:transparent;border:none;")
            sa.viewport().setStyleSheet("background:transparent;")
            self._lay.addWidget(sa)


# ── Filter / sort bar (like Heroic's "All", "Epic", "A→Z") ───────────────────
class FilterBar(QWidget):
    filter_changed = pyqtSignal(str)
    sort_changed   = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        pass  # solid bg
        lay = QHBoxLayout(self); lay.setContentsMargins(0,0,0,0); lay.setSpacing(8)

        self._filter_btns = {}
        for key, label in [("all","All"),("steam","Steam"),("lutris","Lutris"),
                            ("heroic","Heroic"),("flatpak","Flatpak")]:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setChecked(key == "all")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(self._pill_style(key == "all"))
            k = key
            btn.clicked.connect(lambda _, k=k: self._set_filter(k))
            self._filter_btns[key] = btn
            lay.addWidget(btn)

        lay.addStretch()

        # Sort button
        self._sort_state = "az"
        self._sort_btn = QPushButton("A → Z")
        self._sort_btn.setCursor(Qt.PointingHandCursor)
        self._sort_btn.setStyleSheet(self._pill_style(False, outline=True))
        self._sort_btn.clicked.connect(self._toggle_sort)
        lay.addWidget(self._sort_btn)

    def _pill_style(self, active, outline=False):
        if active:
            return (f"QPushButton{{background:{S_GREEN};color:#111;border:none;"
                    f"border-radius:14px;padding:5px 16px;font-size:12px;font-weight:700;}}"
                    f"QPushButton:hover{{background:#5af040;}}")
        if outline:
            return (f"QPushButton{{background:transparent;color:{S_T1};"
                    f"border:1px solid rgba(255,255,255,30);border-radius:14px;"
                    f"padding:5px 16px;font-size:12px;font-weight:600;}}"
                    f"QPushButton:hover{{border-color:{S_GREEN};color:{S_GREEN};}}")
        return (f"QPushButton{{background:rgba(255,255,255,12);color:{S_T2};"
                f"border:1px solid rgba(255,255,255,20);border-radius:14px;"
                f"padding:5px 16px;font-size:12px;font-weight:600;}}"
                f"QPushButton:hover{{border-color:rgba(255,255,255,40);color:{S_T1};}}")

    def _set_filter(self, key):
        for k, btn in self._filter_btns.items():
            btn.setChecked(k == key)
            btn.setStyleSheet(self._pill_style(k == key))
        self.filter_changed.emit(key)

    def _toggle_sort(self):
        if self._sort_state == "az":
            self._sort_state = "za"
            self._sort_btn.setText("Z → A")
        else:
            self._sort_state = "az"
            self._sort_btn.setText("A → Z")
        self.sort_changed.emit(self._sort_state)


# ── Main Launcher page ────────────────────────────────────────────────────────
class LauncherPage(QWidget):
    def __init__(self):
        super().__init__()
        pass  # solid bg
        self._all_games = []
        self._current_filter = "all"
        self._current_sort   = "az"
        self._build()
        self._start_scan()

    def _build(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0,0,0,0)
        root.setSpacing(0)

        # ── Left sidebar ──────────────────────────────────────────────
        sb = QFrame()
        sb.setFixedWidth(198)
        sb.setAttribute(Qt.WA_TranslucentBackground)
        sb.setStyleSheet("background:transparent;")
        sbl = QVBoxLayout(sb); sbl.setContentsMargins(0,14,0,14); sbl.setSpacing(0)

        # Games section
        gl = QLabel("  GAMES")
        gl.setStyleSheet(f"color:{S_T3};font-size:9px;font-weight:700;letter-spacing:1.2px;"
                          "background:transparent;padding:0 8px 6px;")
        sbl.addWidget(gl)

        self._nav_btns = {}
        for key, icon, label in [
            ("summary",   "📊","Summary"),
            ("all",       "🎮","All Games"),
            ("installed", "💾","Installed"),
            ("favourites","⭐","Favourites"),
        ]:
            btn = self._make_nav(icon, label, key)
            self._nav_btns[key] = btn; sbl.addWidget(btn)

        div = QFrame(); div.setFixedHeight(1)
        div.setStyleSheet("background:rgba(255,255,255,15);margin:6px 8px;")
        sbl.addWidget(div)

        pl = QLabel("  PLATFORMS")
        pl.setStyleSheet(f"color:{S_T3};font-size:9px;font-weight:700;letter-spacing:1.2px;"
                          "background:transparent;padding:6px 8px 6px;")
        sbl.addWidget(pl)

        for key, icon, label in [
            ("steam",   "🟦","Steam"),
            ("lutris",  "🍷","Lutris"),
            ("heroic",  "🦸","Heroic"),
            ("flatpak", "📦","Flatpak"),
        ]:
            btn = self._make_nav(icon, label, key)
            self._nav_btns[key] = btn; sbl.addWidget(btn)

        sbl.addStretch()
        ref = OutlineBtn("🔄  Refresh")
        ref.setStyleSheet(ref.styleSheet()+"margin:6px 10px;")
        ref.clicked.connect(self._start_scan)
        sbl.addWidget(ref)

        root.addWidget(sb)
        vl = QFrame(); vl.setFixedWidth(1)
        vl.setStyleSheet("background:rgba(255,255,255,15);")
        root.addWidget(vl)

        # ── Right content stack ───────────────────────────────────────
        self._stack = QStackedWidget()
        self._stack.setAttribute(Qt.WA_TranslucentBackground)
        self._stack.setStyleSheet("background:transparent;")

        # 0: Summary
        self._stack.addWidget(self._build_summary())
        # 1: All Games
        self._pg_all_w, self._grid_all = self._build_grid_page("ALL GAMES")
        self._stack.addWidget(self._pg_all_w)
        # 2: Installed
        self._pg_inst_w, self._grid_installed = self._build_grid_page("INSTALLED")
        self._stack.addWidget(self._pg_inst_w)
        # 3: Favourites
        self._pg_fav_w, self._grid_favs = self._build_grid_page("FAVOURITES")
        self._stack.addWidget(self._pg_fav_w)
        # 4-7: Platform pages
        self._platform_pages = {}
        for key in ("steam","lutris","heroic","flatpak"):
            pg = PlatformPage(key)
            w = QWidget(); w.setAttribute(Qt.WA_TranslucentBackground)
            wl = QVBoxLayout(w); wl.setContentsMargins(24,20,24,20)
            sa = QScrollArea(); sa.setWidget(pg); sa.setWidgetResizable(True)
            sa.setFrameShape(QFrame.NoFrame)
            sa.setStyleSheet("background:transparent;border:none;")
            sa.viewport().setStyleSheet("background:transparent;")
            wl.addWidget(sa)
            self._platform_pages[key] = pg
            self._stack.addWidget(w)

        root.addWidget(self._stack)
        self._select_tab("summary")

    def _make_nav(self, icon, label, key):
        btn = QPushButton(f"  {icon}  {label}")
        btn.setCheckable(True); btn.setFixedHeight(36)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(self._btn_style(False))
        btn.clicked.connect(lambda _, k=key: self._select_tab(k))
        return btn

    def _btn_style(self, checked):
        if checked:
            return (f"QPushButton{{background:rgba(68,214,44,0.10);color:{S_GREEN};"
                    f"border:none;border-left:2px solid {S_GREEN};"
                    f"text-align:left;padding:0 12px;font-size:12px;font-weight:600;border-radius:0;}}")
        return (f"QPushButton{{background:transparent;color:{S_T2};"
                f"border:none;border-left:2px solid transparent;"
                f"text-align:left;padding:0 12px;font-size:12px;font-weight:500;border-radius:0;}}"
                f"QPushButton:hover{{background:#252d3d;color:{S_T1};}}")

    _PAGE_IDX = {"summary":0,"all":1,"installed":2,"favourites":3,
                 "steam":4,"lutris":5,"heroic":6,"flatpak":7}

    def _select_tab(self, key):
        for k,b in self._nav_btns.items():
            b.setChecked(k==key); b.setStyleSheet(self._btn_style(k==key))
        self._stack.setCurrentIndex(self._PAGE_IDX[key])
        if key == "favourites":
            self._grid_favs.populate([g for g in self._all_games if g.favourite])

    def _build_summary(self):
        w = QWidget(); w.setAttribute(Qt.WA_TranslucentBackground)
        lay = QVBoxLayout(w); lay.setContentsMargins(24,20,24,20); lay.setSpacing(14)
        lay.addWidget(make_label("MY LIBRARY",20,True))
        lay.addWidget(accent_bar())
        sr = QHBoxLayout(); sr.setSpacing(12)
        from styles import StatCard
        self._s_total  = StatCard("Total Games","—")
        self._s_steam  = StatCard("Steam","—")
        self._s_lutris = StatCard("Lutris","—")
        self._s_heroic = StatCard("Heroic","—")
        self._s_flatpak= StatCard("Flatpak","—")
        for s in (self._s_total,self._s_steam,self._s_lutris,self._s_heroic,self._s_flatpak):
            sr.addWidget(s)
        lay.addLayout(sr)

        from styles import GlassCard
        rc = GlassCard(radius=14,alpha=12)
        rl = QVBoxLayout(rc); rl.setContentsMargins(16,14,16,14); rl.setSpacing(10)
        rh = QHBoxLayout()
        rh.addWidget(make_label("GAMES",10,True,S_T3)); rh.addStretch()
        self._scan_status = make_label("Scanning…",10,color=S_T3)
        rh.addWidget(self._scan_status)
        rl.addLayout(rh); rl.addWidget(hline())
        self._summary_grid = GameGrid()
        sa = QScrollArea(); sa.setWidget(self._summary_grid); sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        sa.setStyleSheet("background:transparent;border:none;")
        sa.viewport().setStyleSheet("background:transparent;")
        rl.addWidget(sa)
        lay.addWidget(rc)
        return w

    def _build_grid_page(self, title):
        w = QWidget(); w.setAttribute(Qt.WA_TranslucentBackground)
        lay = QVBoxLayout(w); lay.setContentsMargins(24,20,24,20); lay.setSpacing(12)
        lay.addWidget(make_label(title,20,True))
        lay.addWidget(accent_bar())
        # Filter bar
        fb = FilterBar()
        fb.filter_changed.connect(self._on_filter)
        fb.sort_changed.connect(self._on_sort)
        lay.addWidget(fb)
        grid = GameGrid()
        sa = QScrollArea(); sa.setWidget(grid); sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        sa.setStyleSheet("background:transparent;border:none;")
        sa.viewport().setStyleSheet("background:transparent;")
        lay.addWidget(sa)
        return w, grid

    def _start_scan(self):
        self._scan_status.setText("Scanning…")
        self._worker = ScanWorker()
        self._worker.done.connect(self._on_scan)
        self._worker.start()

    def _on_scan(self, games):
        self._all_games = games
        counts = {}
        for g in games: counts[g.source] = counts.get(g.source,0)+1
        self._scan_status.setText(f"{len(games)} games found")
        self._s_total.set_value(len(games))
        self._s_steam.set_value(counts.get("steam",0))
        self._s_lutris.set_value(counts.get("lutris",0))
        self._s_heroic.set_value(counts.get("heroic",0))
        self._s_flatpak.set_value(counts.get("flatpak",0))
        self._summary_grid.populate(games[:18])
        self._refresh_grids()
        status = gs.launcher_status()
        for key in ("steam","lutris","heroic","flatpak"):
            self._platform_pages[key].populate(
                [g for g in games if g.source==key], status.get(key,False))

    def _refresh_grids(self):
        games = self._all_games
        f = self._current_filter
        filtered = games if f=="all" else [g for g in games if g.source==f]
        if self._current_sort == "za":
            filtered = sorted(filtered, key=lambda g: g.name.lower(), reverse=True)
        self._grid_all.populate(filtered)
        self._grid_installed.populate(filtered)

    def _on_filter(self, f): self._current_filter = f; self._refresh_grids()
    def _on_sort(self, s):   self._current_sort   = s; self._refresh_grids()
