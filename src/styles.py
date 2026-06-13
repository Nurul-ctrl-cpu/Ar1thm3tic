"""styles.py — Heroic Games Launcher colour palette + reusable widgets."""
import math
from PyQt5.QtWidgets import (
    QPushButton, QLabel, QFrame, QProgressBar, QWidget,
    QVBoxLayout, QHBoxLayout,
)
from PyQt5.QtCore import Qt, QTimer, QRectF
from PyQt5.QtGui import (
    QColor, QPainter, QPen, QBrush, QPainterPath,
    QLinearGradient, QRadialGradient, QFont,
)

# ── Heroic palette ─────────────────────────────────────────────────────────────
BG_MAIN    = "#131722"
BG_SIDEBAR = "#0d1117"
BG_CARD    = "#1c2333"
BG_HOVER   = "#252d3d"
BORDER     = "#252d3d"
CYAN       = "#00b4ff"
CYAN_DIM   = "#0088cc"
S_GREEN    = "#44d62c"
S_GDIM     = "#2a9018"
S_RED      = "#e84545"
S_YELLOW   = "#f5a623"
S_BLUE     = CYAN
T_WHITE    = "#ffffff"
S_T1       = "#e8eaf0"
S_T2       = "#8b95a8"
S_T3       = "#4a5568"

GREEN  = QColor(S_GREEN)
RED    = QColor(S_RED)
YELLOW = QColor(S_YELLOW)
BLUE   = QColor(CYAN)
T1     = QColor(S_T1)
T2     = QColor(S_T2)
T3     = QColor(S_T3)


# ── Card — Heroic-style dark card ──────────────────────────────────────────────
class GlassCard(QFrame):
    """Dark card matching Heroic's #1c2333 style with subtle border."""
    def __init__(self, parent=None, green_border=False, radius=10, alpha=16):
        super().__init__(parent)
        self._green_border = green_border
        self._radius = radius
        self._glow   = 0.0
        self._target = 0.0
        self._timer  = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)
        self.setStyleSheet(f"""
            QFrame {{
                background: {BG_CARD};
                border: 1px solid {BORDER};
                border-radius: {radius}px;
            }}
        """)

    def set_green_border(self, on):
        self._green_border = on
        col = S_GREEN if on else BORDER
        self.setStyleSheet(f"""
            QFrame {{
                background: {BG_CARD};
                border: 1px solid {col};
                border-radius: {self._radius}px;
            }}
        """)

    def _tick(self):
        d = self._target - self._glow
        if abs(d) > 0.005:
            self._glow += d * 0.14
            self.update()

    def enterEvent(self, e): self._target = 1.0
    def leaveEvent(self, e): self._target = 0.0


# ── Buttons ────────────────────────────────────────────────────────────────────
class GreenBtn(QPushButton):
    def __init__(self, text, big=False):
        super().__init__(text)
        pad = "10px 26px" if big else "7px 18px"
        sz  = "13px" if big else "11px"
        self.setStyleSheet(f"""
            QPushButton {{
                background: {S_GREEN}; color: #111; border: none;
                border-radius: 8px; padding: {pad};
                font-size: {sz}; font-weight: 800; letter-spacing: 0.5px;
            }}
            QPushButton:hover {{ background: #5af040; }}
            QPushButton:pressed {{ background: {S_GDIM}; }}
            QPushButton:disabled {{ background: {BG_HOVER}; color: {S_T3}; }}
        """)
        self.setCursor(Qt.PointingHandCursor)

class OutlineBtn(QPushButton):
    def __init__(self, text):
        super().__init__(text)
        self.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {S_T2};
                border: 1px solid {BORDER}; border-radius: 8px;
                padding: 7px 16px; font-size: 11px; font-weight: 700;
            }}
            QPushButton:hover {{ border-color: {S_T2}; color: {S_T1}; background: {BG_HOVER}; }}
            QPushButton:pressed {{ background: {BG_HOVER}; }}
        """)
        self.setCursor(Qt.PointingHandCursor)

class RedBtn(QPushButton):
    def __init__(self, text):
        super().__init__(text)
        self.setStyleSheet(f"""
            QPushButton {{
                background: {S_RED}; color: #fff; border: none;
                border-radius: 6px; padding: 4px 12px;
                font-size: 11px; font-weight: 700;
            }}
            QPushButton:hover {{ background: #ff5555; }}
        """)
        self.setCursor(Qt.PointingHandCursor)


# ── Labels / misc ──────────────────────────────────────────────────────────────
def make_label(text, size=12, bold=False, color=None) -> QLabel:
    l = QLabel(text)
    f = QFont(); f.setPointSize(size); f.setBold(bold); l.setFont(f)
    c = color or S_T1
    l.setStyleSheet(f"color:{c};background:transparent;")
    return l

def accent_bar() -> QFrame:
    f = QFrame(); f.setFixedHeight(1)
    f.setStyleSheet(f"background:{BORDER};border:none;")
    return f

def hline() -> QFrame:
    f = QFrame(); f.setFixedHeight(1)
    f.setStyleSheet(f"background:{BORDER};border:none;")
    return f

def section_label(text) -> QLabel:
    l = QLabel(text.upper())
    l.setStyleSheet(f"color:{S_T3};font-size:10px;font-weight:700;"
                    f"letter-spacing:1.2px;background:transparent;")
    return l

def make_pbar(height=4) -> QProgressBar:
    b = QProgressBar(); b.setFixedHeight(height); b.setTextVisible(False)
    h2 = height // 2
    b.setStyleSheet(f"""
        QProgressBar {{ background:{BG_HOVER};border-radius:{h2}px;border:none; }}
        QProgressBar::chunk {{
            background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {S_GDIM},stop:1 {S_GREEN});
            border-radius:{h2}px;
        }}
    """)
    return b


# ── Arc gauge (Heroic-style minimal) ──────────────────────────────────────────
class ArcGauge(QWidget):
    def __init__(self, label, unit="%"):
        super().__init__()
        self._value   = 0.0
        self._display = 0.0
        self._label   = label
        self._unit    = unit
        self._sub     = ""
        self.setFixedSize(120, 120)
        t = QTimer(self); t.timeout.connect(self._tick); t.start(16)

    def set_value(self, v, sub=""):
        self._value = max(0.0, min(100.0, float(v))); self._sub = sub

    def _tick(self):
        d = self._value - self._display
        if abs(d) > 0.3: self._display += d * 0.12; self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cx, cy, R = self.width()//2, self.height()//2, 46
        v = self._display
        c = RED if v > 85 else YELLOW if v > 65 else BLUE

        p.setPen(QPen(QColor(BG_HOVER), 8, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(cx-R, cy-R, R*2, R*2, -30*16, -300*16)

        if v > 0.5:
            glow = QPen(QColor(c.red(),c.green(),c.blue(),40), 16, Qt.SolidLine, Qt.RoundCap)
            p.setPen(glow)
            p.drawArc(cx-R, cy-R, R*2, R*2, -30*16, int(-300*v/100)*16)
            p.setPen(QPen(c, 8, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(cx-R, cy-R, R*2, R*2, -30*16, int(-300*v/100)*16)

        p.setPen(T1)
        f = QFont(); f.setPointSize(15); f.setBold(True); p.setFont(f)
        p.drawText(QRectF(cx-R,cy-22,R*2,28), Qt.AlignCenter, f"{v:.0f}{self._unit}")
        p.setPen(T3)
        f2 = QFont(); f2.setPointSize(8); f2.setBold(True); p.setFont(f2)
        p.drawText(QRectF(cx-R,cy+50,R*2,14), Qt.AlignCenter, self._label.upper())
        if self._sub:
            p.setPen(T2); f3 = QFont(); f3.setPointSize(7); p.setFont(f3)
            p.drawText(QRectF(cx-R,cy+62,R*2,12), Qt.AlignCenter, self._sub)


# ── Stat card — Heroic-style ───────────────────────────────────────────────────
class StatCard(QFrame):
    def __init__(self, label, value="—", unit="", sub=""):
        super().__init__()
        self.setStyleSheet(f"""
            QFrame {{
                background: {BG_CARD}; border: 1px solid {BORDER};
                border-radius: 10px;
            }}
        """)
        self.setMinimumWidth(110)
        lay = QVBoxLayout(self); lay.setContentsMargins(16,12,16,12); lay.setSpacing(2)
        lbl = QLabel(label.upper())
        lbl.setStyleSheet(f"color:{S_T3};font-size:9px;font-weight:700;"
                          f"letter-spacing:1px;background:transparent;")
        lay.addWidget(lbl)
        row = QHBoxLayout()
        self._val  = QLabel(str(value))
        self._val.setStyleSheet(f"color:{S_T1};font-size:22px;font-weight:900;background:transparent;")
        self._unit = QLabel(unit)
        self._unit.setStyleSheet(f"color:{S_T2};font-size:12px;background:transparent;")
        self._unit.setAlignment(Qt.AlignBottom)
        row.addWidget(self._val); row.addWidget(self._unit); row.addStretch()
        lay.addLayout(row)
        if sub:
            self._sub = QLabel(sub)
            self._sub.setStyleSheet(f"color:{S_T2};font-size:10px;background:transparent;")
            lay.addWidget(self._sub)
        else: self._sub = None

    def set_value(self, v, unit=None, sub=None):
        self._val.setText(str(v))
        if unit: self._unit.setText(unit)
        if sub and self._sub: self._sub.setText(sub)
