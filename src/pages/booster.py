"""pages/booster.py — Game Booster with animated button and live process list."""
import time, psutil
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTextEdit,
    QFrame, QScrollArea, QTableWidget, QTableWidgetItem, QHeaderView, QGridLayout,
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer, QRectF, QRect
from PyQt5.QtGui import (
    QColor, QPainter, QPen, QBrush, QPainterPath,
    QLinearGradient, QRadialGradient, QFont, QFontMetrics,
)
import math, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from styles import (GlassCard, GreenBtn, OutlineBtn, RedBtn, StatCard,
                    make_label, accent_bar, hline, ArcGauge,
                    S_GREEN, S_GDIM, S_T1, S_T2, S_T3, S_RED, S_YELLOW, S_BLUE,
                    GREEN, RED, YELLOW, T1, T2, T3)
import optimizer as opt


# ── Workers ───────────────────────────────────────────────────────────────────
class BoostWorker(QThread):
    done  = pyqtSignal(list)
    error = pyqtSignal(str)
    def run(self):
        try: self.done.emit(opt.run_all())
        except Exception as e: self.error.emit(str(e))


# ── Animated boost button ─────────────────────────────────────────────────────
class BoostButton(QWidget):
    clicked = pyqtSignal()
    def __init__(self):
        super().__init__()
        self.setFixedSize(190, 190)
        self._state  = "idle"
        self._angle  = 0.0
        self._pulse  = 0.0
        self._glow   = 0.0
        self._tglow  = 0.0
        t = QTimer(self); t.timeout.connect(self._tick); t.start(16)
        self.setCursor(Qt.PointingHandCursor)

    def set_state(self, s): self._state = s

    def enterEvent(self, e): self._tglow = 1.0
    def leaveEvent(self, e): self._tglow = 0.0
    def mousePressEvent(self, e):
        if self._state != "spinning": self.clicked.emit()

    def _tick(self):
        if self._state == "spinning": self._angle = (self._angle + 3.0) % 360
        self._pulse = (self._pulse + 0.04) % (2*math.pi)
        d = self._tglow - self._glow
        if abs(d) > 0.005: self._glow += d * 0.12
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cx, cy, R = self.width()//2, self.height()//2, 80

        # Outer pulse
        pr = R + 12 + 4*math.sin(self._pulse)
        pa = int(15 + self._glow*30 + 12*math.sin(self._pulse))
        col = QColor(245,166,35,pa) if self._state=="spinning" else QColor(68,214,44,pa)
        for thick, mul in [(20,0.3),(12,0.5),(6,0.9)]:
            c2 = QColor(col); c2.setAlpha(int(col.alpha()*mul))
            p.setPen(QPen(c2, thick)); p.setBrush(Qt.NoBrush)
            p.drawEllipse(int(cx-pr),int(cy-pr),int(pr*2),int(pr*2))

        # Body
        bg = QRadialGradient(cx-20,cy-20,R*1.8)
        if self._state=="spinning":
            bg.setColorAt(0,QColor(50,35,5,230)); bg.setColorAt(1,QColor(5,5,5,240))
        elif self._state=="boosted":
            bg.setColorAt(0,QColor(10,40,8,230)); bg.setColorAt(1,QColor(3,8,3,240))
        else:
            bg.setColorAt(0,QColor(20,35,18,220)); bg.setColorAt(1,QColor(5,5,5,240))
        p.setBrush(QBrush(bg))
        bc = QColor(245,166,35,int(180+self._glow*75)) if self._state=="spinning" \
             else QColor(68,214,44,int(180+self._glow*75))
        p.setPen(QPen(bc, 2.5))
        p.drawEllipse(cx-R,cy-R,R*2,R*2)

        if self._state=="spinning":
            p.setPen(QPen(QColor(245,166,35,80),8,Qt.SolidLine,Qt.RoundCap))
            p.drawArc(cx-R+4,cy-R+4,(R-4)*2,(R-4)*2,int(self._angle)*16,100*16)
            p.setPen(QPen(QColor(245,166,35,200),4,Qt.SolidLine,Qt.RoundCap))
            p.drawArc(cx-R+4,cy-R+4,(R-4)*2,(R-4)*2,int(self._angle)*16,100*16)

        ic = QColor(245,166,35) if self._state=="spinning" else QColor(68,214,44)
        p.setPen(ic)
        f = QFont("Ubuntu",42,QFont.Bold); p.setFont(f)
        p.drawText(QRect(cx-R,cy-R-8,R*2,R*2),Qt.AlignCenter,"⚡")
        f2 = QFont("Ubuntu",10,QFont.Bold); f2.setLetterSpacing(QFont.AbsoluteSpacing,2); p.setFont(f2)
        p.setPen(ic)
        txt = "BOOSTING…" if self._state=="spinning" else "BOOSTED ✓" if self._state=="boosted" else "BOOST NOW"
        p.drawText(QRect(cx-R,cy+38,R*2,26),Qt.AlignCenter,txt)


# ── Booster page ──────────────────────────────────────────────────────────────
class BoosterPage(QWidget):
    def __init__(self):
        super().__init__()
        pass  # solid bg
        self._worker = None
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28,20,28,20)
        root.setSpacing(14)

        hdr = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(make_label("GAME BOOSTER",20,True))
        self._sub = make_label("Applies 16 real kernel optimizations to max FPS on any game",11,color=S_T2)
        left.addWidget(self._sub)
        hdr.addLayout(left); hdr.addStretch()
        self._restore_btn = OutlineBtn("↩  Restore Defaults")
        self._restore_btn.setEnabled(False)
        self._restore_btn.clicked.connect(self._do_restore)
        hdr.addWidget(self._restore_btn)
        root.addLayout(hdr)
        root.addWidget(accent_bar())

        # Game detection
        self._game_card = GlassCard(radius=10,alpha=14)
        gcl = QHBoxLayout(self._game_card)
        gcl.setContentsMargins(16,11,16,11)
        self._game_dot  = make_label("⚪",14)
        self._game_name = make_label("No game detected — start any game then click Boost",12,color=S_T2)
        self._game_info = make_label("",11,color=S_T3)
        gcl.addWidget(self._game_dot); gcl.addWidget(self._game_name)
        gcl.addStretch(); gcl.addWidget(self._game_info)
        root.addWidget(self._game_card)

        # Boost button
        br = QHBoxLayout(); br.addStretch()
        self._boost_btn = BoostButton()
        self._boost_btn.clicked.connect(self._do_boost)
        br.addWidget(self._boost_btn); br.addStretch()
        root.addLayout(br)

        # State grid
        sc = GlassCard(radius=14,alpha=12)
        sl = QVBoxLayout(sc); sl.setContentsMargins(16,14,16,14); sl.setSpacing(10)
        sh = QHBoxLayout()
        sh.addWidget(make_label("CURRENT KERNEL STATE",10,True,S_T3)); sh.addStretch()
        self._state_time = make_label("",9,color=S_T3)
        sh.addWidget(self._state_time)
        sl.addLayout(sh); sl.addWidget(hline())
        self._state_grid = QGridLayout(); self._state_grid.setSpacing(8)
        sl.addLayout(self._state_grid)
        root.addWidget(sc)

        # Log
        self._log_card = GlassCard(radius=14,alpha=12)
        ll = QVBoxLayout(self._log_card); ll.setContentsMargins(16,14,16,14); ll.setSpacing(8)
        lh = QHBoxLayout()
        lh.addWidget(make_label("BOOST LOG",10,True,S_T3)); lh.addStretch()
        self._log_ts = make_label("",9,color=S_T3); lh.addWidget(self._log_ts)
        ll.addLayout(lh); ll.addWidget(hline())
        self._log = QTextEdit(); self._log.setReadOnly(True); self._log.setFixedHeight(190)
        self._log.setStyleSheet(
            f"background:#1c2333;color:{S_T2};border:none;border-radius:8px;"
            f"font-family:'Courier New',monospace;font-size:11px;padding:10px;"
        )
        ll.addWidget(self._log)
        self._log_card.setVisible(False)
        root.addWidget(self._log_card)

        root.addStretch()
        self._refresh_state()

    def update_stats(self, d):
        games = d.get("games",[])
        if games:
            g = games[0]
            self._game_dot.setText("🟢")
            self._game_name.setText(f"  {g['name']}  ·  PID {g['pid']}")
            self._game_name.setStyleSheet(f"color:{S_GREEN};font-weight:bold;background:transparent;font-size:12px;")
            self._game_info.setText(f"CPU {g['cpu']}%  ·  {g['mem']} MB")
        else:
            self._game_dot.setText("⚪")
            self._game_name.setText("  No game detected — start any game then click Boost")
            self._game_name.setStyleSheet(f"color:{S_T2};background:transparent;font-size:12px;")
            self._game_info.setText("")

    def _refresh_state(self):
        state = opt.get_system_state()
        GOOD = {"swappiness":lambda v:v=="1","thp":lambda v:v=="always",
                "vfs_pressure":lambda v:int(v)<=50,"compaction":lambda v:v=="0",
                "dirty_ratio":lambda v:int(v)<=10,"perf_paranoid":lambda v:int(v)<=0}
        LABELS = {"swappiness":"Swappiness","thp":"HugePages","vfs_pressure":"VFS Press",
                  "compaction":"Compaction","dirty_ratio":"Dirty Ratio","io_sched":"I/O Sched",
                  "cpu_governor":"CPU Gov","perf_paranoid":"Perf Events",
                  "numa_balance":"NUMA Bal","tcp_cc":"TCP CC"}
        for i in reversed(range(self._state_grid.count())):
            w = self._state_grid.itemAt(i).widget()
            if w: w.deleteLater()
        for idx,(k,v) in enumerate(state.items()):
            good = GOOD.get(k,lambda _:None)(v)
            vc = S_GREEN if good is True else S_YELLOW if good is False else S_T1
            f = GlassCard(radius=8,alpha=12); f.setFixedHeight(56)
            fl = QVBoxLayout(f); fl.setContentsMargins(10,8,10,8); fl.setSpacing(2)
            kl = QLabel(LABELS.get(k,k).upper())
            kl.setStyleSheet(f"color:{S_T3};font-size:9px;font-weight:700;letter-spacing:0.6px;background:transparent;")
            vl = QLabel(v)
            vl.setStyleSheet(f"color:{vc};font-size:12px;font-weight:800;background:transparent;")
            fl.addWidget(kl); fl.addWidget(vl)
            r,c = divmod(idx,5)
            self._state_grid.addWidget(f,r,c)
        self._state_time.setText(time.strftime("%H:%M:%S"))

    def _do_boost(self):
        if self._worker and self._worker.isRunning(): return
        self._boost_btn.set_state("spinning")
        self._sub.setText("Applying kernel optimizations…")
        self._sub.setStyleSheet(f"color:{S_YELLOW};background:transparent;font-size:11px;")
        self._worker = BoostWorker()
        self._worker.done.connect(self._on_done)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _on_done(self, results):
        wins = sum(1 for r in results if r[0]=="✓")
        self._boost_btn.set_state("boosted")
        self._sub.setText(f"✓  {wins} optimizations applied — works on every game")
        self._sub.setStyleSheet(f"color:{S_GREEN};background:transparent;font-size:11px;font-weight:bold;")
        self._restore_btn.setEnabled(True)
        self._refresh_state()
        self._log_card.setVisible(True)
        self._log_ts.setText(time.strftime("%H:%M:%S"))
        lines = []
        for icon,name,val,desc in results:
            c = S_GREEN if icon=="✓" else S_BLUE if icon=="ℹ" else S_YELLOW
            lines.append(
                f'<span style="color:{c};font-weight:bold">{icon}</span>'
                f'  <b style="color:{S_T1}">{name}</b>'
                f'  <span style="color:{S_T2}">{val}</span>'
                + (f'  <span style="color:{S_T3};font-size:10px">— {desc}</span>' if desc else "")
            )
        self._log.setHtml("<br>".join(lines))

    def _on_error(self, err):
        self._boost_btn.set_state("idle")
        self._sub.setText(f"Error: {err}")
        self._sub.setStyleSheet(f"color:{S_RED};background:transparent;font-size:11px;")

    def _do_restore(self):
        opt.restore_all()
        self._boost_btn.set_state("idle")
        self._restore_btn.setEnabled(False)
        self._sub.setText("Restored to defaults")
        self._sub.setStyleSheet(f"color:{S_T2};background:transparent;font-size:11px;")
        self._refresh_state()
