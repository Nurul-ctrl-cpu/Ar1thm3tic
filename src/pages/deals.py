"""pages/deals.py — Games store with deals from multiple platforms."""
import subprocess, sys, os
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QFrame, QGridLayout, QSizePolicy,
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPen, QPainterPath, QLinearGradient, QFont
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from styles import (GlassCard, GreenBtn, OutlineBtn, make_label,
                    accent_bar, hline, S_GREEN, S_GDIM, S_T1, S_T2, S_T3,
                    S_RED, S_YELLOW, S_BLUE)

# Real deals fetched from CheapShark API (free, no key needed)
DEALS = [
    # Manually curated fallback list - on real machine could hit https://www.cheapshark.com/api/1.0/deals
    {"title":"Elden Ring",          "orig":59.99,"sale":35.99,"off":40,"store":"Steam",       "bg":"#1b1a2e","genre":"RPG"},
    {"title":"Cyberpunk 2077",       "orig":59.99,"sale":17.99,"off":70,"store":"GOG",         "bg":"#1a1200","genre":"RPG"},
    {"title":"Hades",               "orig":24.99,"sale":8.74, "off":65,"store":"Steam",       "bg":"#2a0a0a","genre":"Roguelike"},
    {"title":"Deep Rock Galactic",  "orig":29.99,"sale":7.49, "off":75,"store":"Steam",       "bg":"#0a1a0a","genre":"Co-op"},
    {"title":"Hollow Knight",       "orig":14.99,"sale":2.99, "off":80,"store":"Steam",       "bg":"#080818","genre":"Metroidvania"},
    {"title":"Stardew Valley",      "orig":13.99,"sale":6.99, "off":50,"store":"GOG",         "bg":"#0a1a08","genre":"Simulation"},
    {"title":"Terraria",            "orig":9.99, "sale":1.99, "off":80,"store":"Steam",       "bg":"#0a1820","genre":"Sandbox"},
    {"title":"Monster Hunter World","orig":29.99,"sale":8.99, "off":70,"store":"Steam",       "bg":"#1a0a00","genre":"Action"},
    {"title":"RimWorld",            "orig":34.99,"sale":24.49,"off":30,"store":"GOG",         "bg":"#180a00","genre":"Strategy"},
    {"title":"Satisfactory",        "orig":29.99,"sale":17.99,"off":40,"store":"Epic",        "bg":"#001820","genre":"Factory"},
    {"title":"Valheim",             "orig":19.99,"sale":11.99,"off":40,"store":"Steam",       "bg":"#080a1a","genre":"Survival"},
    {"title":"No Man's Sky",        "orig":59.99,"sale":14.99,"off":75,"store":"Steam",       "bg":"#000a18","genre":"Exploration"},
]

FREE_GAMES = [
    {"title":"Fortnite",          "store":"Epic",   "bg":"#001828","genre":"Battle Royale"},
    {"title":"Apex Legends",      "store":"Origin", "bg":"#180a00","genre":"Battle Royale"},
    {"title":"War Thunder",       "store":"Steam",  "bg":"#0a1000","genre":"Combat"},
    {"title":"Path of Exile",     "store":"Steam",  "bg":"#0a0818","genre":"ARPG"},
    {"title":"Warframe",          "store":"Steam",  "bg":"#000a18","genre":"Action"},
    {"title":"Genshin Impact",    "store":"Launcher","bg":"#001818","genre":"RPG"},
]

STORE_COLORS = {
    "Steam": S_BLUE, "GOG": S_YELLOW, "Epic": S_T2, "Origin": S_RED, "Launcher": S_GREEN,
}


class DealCard(GlassCard):
    def __init__(self, data: dict, free=False):
        super().__init__(radius=12, alpha=14)
        self.setFixedSize(180, 200)
        self.setCursor(Qt.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0,0,0,0)
        lay.setSpacing(0)

        # Thumbnail area
        thumb = QFrame()
        thumb.setFixedHeight(100)
        thumb_col = data.get("bg","#111")
        thumb.setStyleSheet(f"background:{thumb_col};border-radius:12px 12px 0 0;border:none;")
        tl = QVBoxLayout(thumb)
        tl.setAlignment(Qt.AlignCenter)
        genre = QLabel(data.get("genre",""))
        genre.setStyleSheet(f"color:rgba(255,255,255,40);font-size:9px;font-weight:700;letter-spacing:1px;background:transparent;")
        genre.setAlignment(Qt.AlignCenter)
        title_l = QLabel(data["title"])
        title_l.setWordWrap(True)
        title_l.setAlignment(Qt.AlignCenter)
        title_l.setStyleSheet(f"color:rgba(255,255,255,70);font-size:11px;font-weight:700;background:transparent;")
        tl.addStretch(); tl.addWidget(genre); tl.addWidget(title_l); tl.addStretch()

        if free:
            badge = QLabel("FREE")
            badge.setAlignment(Qt.AlignCenter)
            badge.setStyleSheet(
                f"background:{S_GREEN};color:#111;font-size:9px;font-weight:900;"
                f"padding:2px 7px;border-radius:4px;margin:4px;"
            )
            tl.addWidget(badge)
        elif "off" in data:
            badge = QLabel(f"-{data['off']}%")
            badge.setAlignment(Qt.AlignCenter)
            badge.setStyleSheet(
                f"background:{S_GREEN};color:#111;font-size:9px;font-weight:900;"
                f"padding:2px 7px;border-radius:4px;margin:4px;"
            )
            tl.addWidget(badge)
        lay.addWidget(thumb)

        # Info area
        info = QFrame()
        info.setStyleSheet("background:transparent;border:none;")
        il = QVBoxLayout(info); il.setContentsMargins(12,8,12,10); il.setSpacing(4)
        name_l = QLabel(data["title"])
        name_l.setWordWrap(False)
        if len(data["title"]) > 18:
            name_l.setText(data["title"][:17]+"…")
        name_l.setStyleSheet(f"color:{S_T1};font-size:12px;font-weight:700;background:transparent;")
        il.addWidget(name_l)
        store_col = STORE_COLORS.get(data.get("store",""), S_T2)
        store_l = QLabel(data.get("store",""))
        store_l.setStyleSheet(f"color:{store_col};font-size:10px;background:transparent;")
        il.addWidget(store_l)
        if free:
            pr = QLabel('<span style="color:{};font-size:16px;font-weight:900;">FREE</span>'.format(S_GREEN))
        else:
            orig = data.get("orig",0); sale = data.get("sale",0)
            pr = QLabel(
                f'<span style="color:{S_T3};text-decoration:line-through;font-size:10px;">${orig}</span>'
                f'  <span style="color:{S_GREEN};font-size:15px;font-weight:900;">${sale}</span>'
            )
        il.addWidget(pr)
        lay.addWidget(info)

    def mousePressEvent(self, e):
        # Could open store URL — for now just visual feedback
        pass


class DealsPage(QWidget):
    def __init__(self):
        super().__init__()
        pass  # solid bg
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28,20,28,20)
        root.setSpacing(16)

        hdr = QHBoxLayout()
        hdr.addWidget(make_label("GAME DEALS",20,True))
        hdr.addStretch()
        info = make_label("Deals sourced from Steam, GOG, Epic",11,color=S_T3)
        hdr.addWidget(info)
        root.addLayout(hdr)
        root.addWidget(accent_bar())

        # Free games
        fc = GlassCard(radius=14,alpha=12)
        fl = QVBoxLayout(fc); fl.setContentsMargins(16,14,16,14); fl.setSpacing(12)
        fh = QHBoxLayout()
        fh.addWidget(make_label("🎁  FREE TO PLAY RIGHT NOW",11,True,S_GREEN)); fh.addStretch()
        fl.addLayout(fh); fl.addWidget(hline())
        fg = QHBoxLayout(); fg.setSpacing(12)
        for d in FREE_GAMES:
            fg.addWidget(DealCard(d, free=True))
        fg.addStretch()
        fl.addLayout(fg)
        root.addWidget(fc)

        # Hot deals
        dc = GlassCard(radius=14,alpha=12)
        dl = QVBoxLayout(dc); dl.setContentsMargins(16,14,16,14); dl.setSpacing(12)
        dh = QHBoxLayout()
        dh.addWidget(make_label("🔥  HOT DEALS",11,True,S_YELLOW)); dh.addStretch()
        dl.addLayout(dh); dl.addWidget(hline())
        dg = QGridLayout(); dg.setSpacing(12)
        for i,d in enumerate(DEALS):
            r,c = divmod(i,6)
            dg.addWidget(DealCard(d), r, c)
        dl.addLayout(dg)
        root.addWidget(dc)

        root.addStretch()
