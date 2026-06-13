#!/usr/bin/env python3
"""
Ar1thm3tic — Ubuntu FPS Optimizer
UI styled exactly like Heroic Games Launcher.
"""
import sys, os, time, math, psutil
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFrame, QScrollArea, QSizePolicy,
    QStackedWidget, QGraphicsDropShadowEffect,
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer, QRectF
from PyQt5.QtGui import (
    QColor, QPainter, QPen, QBrush, QPainterPath,
    QLinearGradient, QFont, QIcon, QPixmap,
)
from pages.launcher  import LauncherPage
from pages.booster   import BoosterPage
from pages.deals     import DealsPage
from pages.system    import SystemPage
from pages.settings  import SettingsPage

# ── Heroic palette ─────────────────────────────────────────────────────────────
BG_MAIN    = "#131722"
BG_SIDEBAR = "#0d1117"
BG_CARD    = "#1c2333"
BORDER     = "#252d3d"
CYAN       = "#00b4ff"
CYAN_DIM   = "#0088cc"
GREEN      = "#44d62c"
S_GDIM     = "#2a9018"
WHITE      = "#ffffff"
T1         = "#e8eaf0"
T2         = "#8b95a8"
T3         = "#4a5568"
RED_BTN    = "#e84545"
ORG_BTN    = "#f5a623"

class StatsWorker(QThread):
    stats = pyqtSignal(dict)
    def __init__(self): super().__init__(); self._run = True
    def stop(self): self._run = False
    def run(self):
        while self._run:
            try:
                cpu  = psutil.cpu_percent(interval=0.7)
                mem  = psutil.virtual_memory()
                freq = psutil.cpu_freq()
                temp = None
                try:
                    for k in ["coretemp","k10temp","cpu_thermal","acpitz"]:
                        t = psutil.sensors_temperatures().get(k)
                        if t: temp = round(t[0].current,1); break
                except Exception: pass
                games = []
                KW = ["minecraft","lwjgl","fabric","forge","quilt","prism"]
                for pr in psutil.process_iter(["pid","name","cpu_percent","memory_info","cmdline"]):
                    try:
                        nm  = pr.info["name"].lower()
                        cmd = " ".join(pr.info.get("cmdline") or []).lower()
                        if "java" in nm or any(k in cmd for k in KW):
                            games.append({"pid":pr.info["pid"],"name":pr.info["name"],
                                          "cpu":round(pr.info["cpu_percent"],1),
                                          "mem":round(pr.info["memory_info"].rss/1e6)})
                    except Exception: pass
                self.stats.emit({"cpu":cpu,"mem":mem.percent,
                    "mem_avail":round(mem.available/1e9,2),
                    "mem_total":round(mem.total/1e9,2),
                    "freq":round(freq.current) if freq else 0,
                    "temp":temp,"games":games})
            except Exception: pass
            time.sleep(1)

class PillBtn(QPushButton):
    def __init__(self, text, active=False, variant="normal"):
        super().__init__(text)
        self._active  = active
        self._variant = variant
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(34)
        self._style()

    def set_active(self, on):
        self._active = on; self._style()

    def _style(self):
        if self._variant == "red":
            self.setStyleSheet(f"QPushButton{{background:transparent;color:{RED_BTN};"
                f"border:1.5px solid {RED_BTN};border-radius:17px;padding:0 18px;"
                f"font-size:13px;font-weight:700;}}"
                f"QPushButton:hover{{background:{RED_BTN};color:white;}}")
        elif self._variant == "orange":
            self.setStyleSheet(f"QPushButton{{background:transparent;color:{ORG_BTN};"
                f"border:1.5px solid {ORG_BTN};border-radius:17px;padding:0 18px;"
                f"font-size:13px;font-weight:700;}}"
                f"QPushButton:hover{{background:{ORG_BTN};color:white;}}")
        elif self._variant == "green":
            self.setStyleSheet(f"QPushButton{{background:{GREEN};color:#111;border:none;"
                f"border-radius:17px;padding:0 22px;font-size:13px;font-weight:800;}}"
                f"QPushButton:hover{{background:#5af040;}}"
                f"QPushButton:pressed{{background:{S_GDIM};}}")
        elif self._active:
            self.setStyleSheet(f"QPushButton{{background:{WHITE};color:#111;border:none;"
                f"border-radius:17px;padding:0 20px;font-size:13px;font-weight:700;}}"
                f"QPushButton:hover{{background:#e0e0e0;}}")
        else:
            self.setStyleSheet(f"QPushButton{{background:transparent;color:{T2};"
                f"border:1.5px solid {BORDER};border-radius:17px;padding:0 18px;"
                f"font-size:13px;font-weight:600;}}"
                f"QPushButton:hover{{border-color:{T2};color:{T1};}}")

class TopBar(QWidget):
    page_changed = pyqtSignal(str)
    minimize_req = pyqtSignal()
    maximize_req = pyqtSignal()
    close_req    = pyqtSignal()

    PAGES = [("library","Library"),("booster","⚡ Boost"),
             ("system","System"),("deals","Deals"),("settings","Settings")]

    def __init__(self):
        super().__init__()
        self.setFixedHeight(56)
        self._pills = {}
        self._build()

    def _build(self):
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 0, 10, 0)
        lay.setSpacing(0)

        # Logo bolt
        logo = QPushButton("⚡")
        logo.setFixedSize(36, 36)
        logo.setCursor(Qt.PointingHandCursor)
        logo.setStyleSheet(f"QPushButton{{background:{CYAN};border-radius:8px;border:none;"
                           f"font-size:17px;font-weight:900;color:#111;}}"
                           f"QPushButton:hover{{background:{CYAN_DIM};}}")
        logo.clicked.connect(lambda: self.page_changed.emit("library"))
        lay.addWidget(logo)
        lay.addSpacing(12)

        # App name
        nm = QLabel("AR1THM3TIC")
        nm.setStyleSheet(f"color:{T1};font-size:13px;font-weight:900;"
                         f"letter-spacing:2.5px;background:transparent;")
        lay.addWidget(nm)
        lay.addSpacing(24)

        # Nav pills
        for key, label in self.PAGES:
            btn = PillBtn(label, active=(key=="library"))
            btn.clicked.connect(lambda _, k=key: self._sel(k))
            self._pills[key] = btn
            lay.addWidget(btn)
            lay.addSpacing(6)

        lay.addStretch()

        # Live stats — small and subtle like Heroic
        self._lbl_cpu  = self._stat("—%")
        self._lbl_ram  = self._stat("—%")
        self._lbl_temp = self._stat("")
        for lbl in (self._lbl_cpu, self._lbl_ram, self._lbl_temp):
            lay.addWidget(lbl); lay.addSpacing(14)

        lay.addSpacing(6)

        # Window controls
        for sym, sig, danger in [("—", self.minimize_req, False),
                                   ("□", self.maximize_req, False),
                                   ("✕", self.close_req,    True)]:
            b = QPushButton(sym)
            b.setFixedSize(30, 30)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(
                f"QPushButton{{background:transparent;color:{T3};border:none;"
                f"border-radius:6px;font-size:{'13' if sym=='✕' else '12'}px;font-weight:bold;}}"
                + (f"QPushButton:hover{{background:rgba(232,69,69,0.22);color:{RED_BTN};}}"
                   if danger else
                   f"QPushButton:hover{{background:rgba(255,255,255,0.07);color:{T1};}}")
            )
            b.clicked.connect(sig.emit)
            lay.addWidget(b)
            lay.addSpacing(1)

    def _stat(self, val):
        l = QLabel(val)
        l.setStyleSheet(f"color:{T3};font-size:11px;font-weight:600;background:transparent;")
        return l

    def _sel(self, key):
        for k, btn in self._pills.items():
            btn.set_active(k == key)
        self.page_changed.emit(key)

    def update_stats(self, d):
        self._lbl_cpu.setText(f"CPU {d['cpu']:.0f}%")
        self._lbl_ram.setText(f"RAM {d['mem']:.0f}%")
        self._lbl_temp.setText(f"🌡{d['temp']}°" if d.get("temp") else "")

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(BG_SIDEBAR))
        p.setPen(QPen(QColor(BORDER), 1))
        p.drawLine(0, self.height()-1, self.width(), self.height()-1)

    def mousePressEvent(self, e):   e.ignore()
    def mouseMoveEvent(self, e):    e.ignore()
    def mouseReleaseEvent(self, e): e.ignore()
    def mouseDoubleClickEvent(self, e): e.ignore()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Ar1thm3tic")
        self.setMinimumSize(1000, 660)
        self.resize(1280, 820)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self._drag_pos = None
        self._build()
        self._start_stats()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.y() <= 56:
            child = self.childAt(e.pos())
            if not isinstance(child, QPushButton):
                self._drag_pos = e.globalPos() - self.frameGeometry().topLeft()
                e.accept(); return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and (e.buttons() & Qt.LeftButton):
            if not self.isMaximized():
                self.move(e.globalPos() - self._drag_pos)
            e.accept(); return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None; super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.y() <= 56:
            child = self.childAt(e.pos())
            if not isinstance(child, QPushButton):
                self._toggle_max(); return
        super().mouseDoubleClickEvent(e)

    def _toggle_max(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def _build(self):
        central = QWidget(); central.setAttribute(Qt.WA_TranslucentBackground)
        self.setCentralWidget(central)
        outer = QVBoxLayout(central); outer.setContentsMargins(8,8,8,8); outer.setSpacing(0)

        self._wrap = QWidget()
        self._wrap.setObjectName("wrap")
        self._wrap.setStyleSheet(f"QWidget#wrap{{background:{BG_MAIN};border-radius:12px;}}")
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(36); shadow.setColor(QColor(0,0,0,190)); shadow.setOffset(0,6)
        self._wrap.setGraphicsEffect(shadow)
        outer.addWidget(self._wrap)

        root = QVBoxLayout(self._wrap); root.setContentsMargins(0,0,0,0); root.setSpacing(0)

        self._topbar = TopBar()
        self._topbar.page_changed.connect(self._on_page)
        self._topbar.minimize_req.connect(self.showMinimized)
        self._topbar.maximize_req.connect(self._toggle_max)
        self._topbar.close_req.connect(self.close)
        root.addWidget(self._topbar)

        div = QFrame(); div.setFixedHeight(1)
        div.setStyleSheet(f"background:{BORDER};border:none;")
        root.addWidget(div)

        self._stack = QStackedWidget()
        self._stack.setStyleSheet(f"background:{BG_MAIN};border:none;")
        root.addWidget(self._stack)

        self._pages = {}
        self._pidx  = {}
        for i, (key, Cls) in enumerate([
            ("library",  LauncherPage),
            ("booster",  BoosterPage),
            ("system",   SystemPage),
            ("deals",    DealsPage),
            ("settings", SettingsPage),
        ]):
            pg = Cls()
            pg.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            self._pages[key] = pg
            self._stack.addWidget(pg)
            self._pidx[key] = i

        self._stack.setCurrentIndex(0)

    def _on_page(self, key):
        self._stack.setCurrentIndex(self._pidx.get(key, 0))

    def _start_stats(self):
        self._sw = StatsWorker()
        self._sw.stats.connect(self._on_stats)
        self._sw.start()

    def _on_stats(self, d):
        self._topbar.update_stats(d)
        for k in ("booster","system"):
            pg = self._pages.get(k)
            if pg and hasattr(pg,"update_stats"): pg.update_stats(d)

    def closeEvent(self, e):
        self._sw.stop(); self._sw.wait(800); super().closeEvent(e)

def main():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setApplicationName("Ar1thm3tic")
    app.setStyleSheet(f"""
        * {{ font-family: "Inter", "Ubuntu", "Segoe UI", sans-serif; }}
        QScrollBar:vertical {{ background:{BG_SIDEBAR};width:5px;border-radius:2px; }}
        QScrollBar::handle:vertical {{ background:{BORDER};border-radius:2px;min-height:24px; }}
        QScrollBar::handle:vertical:hover {{ background:{T3}; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
        QScrollBar:horizontal {{ background:{BG_SIDEBAR};height:5px; }}
        QScrollBar::handle:horizontal {{ background:{BORDER};border-radius:2px; }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width:0; }}
        QToolTip {{ background:{BG_CARD};color:{T1};border:1px solid {BORDER};
                    border-radius:6px;padding:5px 9px;font-size:12px; }}
    """)
    pix = QPixmap(64,64); pix.fill(Qt.transparent)
    pp  = QPainter(pix); pp.setRenderHint(QPainter.Antialiasing)
    pp.setBrush(QBrush(QColor(CYAN))); pp.setPen(Qt.NoPen)
    pp.drawRoundedRect(4,4,56,56,12,12)
    f = QFont(); f.setPointSize(32); f.setBold(True); pp.setFont(f)
    pp.setPen(QColor("#111")); pp.drawText(pix.rect(),Qt.AlignCenter,"⚡"); pp.end()
    app.setWindowIcon(QIcon(pix))
    win = MainWindow(); win.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
