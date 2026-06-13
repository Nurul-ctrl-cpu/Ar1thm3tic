"""pages/system.py — Hardware, RAM Cleaner, Processes, JVM tabs."""
import time, subprocess, psutil, sys, os
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTabWidget,
    QFrame, QScrollArea, QTableWidget, QTableWidgetItem,
    QHeaderView, QTextEdit, QGridLayout,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from styles import (GlassCard, GreenBtn, OutlineBtn, RedBtn, StatCard, ArcGauge,
                    make_label, accent_bar, hline, make_pbar,
                    S_GREEN, S_GDIM, S_T1, S_T2, S_T3, S_RED, S_YELLOW, S_BLUE,
                    GREEN, RED, YELLOW, T1, T2, T3)
import optimizer as opt


class HardwareTab(QWidget):
    def __init__(self):
        super().__init__()
        pass  # solid bg
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(14)

        gauge_row = QHBoxLayout(); gauge_row.setSpacing(12)
        self._g_cpu  = ArcGauge("CPU", "%")
        self._g_mem  = ArcGauge("RAM", "%")
        self._g_temp = ArcGauge("TEMP", "°C")
        for g in (self._g_cpu, self._g_mem, self._g_temp):
            c = GlassCard(radius=12, alpha=14)
            cl = QVBoxLayout(c); cl.setAlignment(Qt.AlignCenter)
            cl.addWidget(g, alignment=Qt.AlignCenter)
            gauge_row.addWidget(c)
        lay.addLayout(gauge_row)

        sr = QHBoxLayout(); sr.setSpacing(12)
        self._s_freq  = StatCard("CPU FREQ",  "—", "MHz")
        self._s_free  = StatCard("RAM FREE",  "—", "GB")
        self._s_total = StatCard("RAM TOTAL", "—", "GB")
        for s in (self._s_freq, self._s_free, self._s_total): sr.addWidget(s)
        lay.addLayout(sr)

        bc = GlassCard(radius=12, alpha=12)
        bl = QVBoxLayout(bc); bl.setContentsMargins(16,12,16,12); bl.setSpacing(8)
        bl.addWidget(make_label("BREAKDOWN", 10, True, S_T3)); bl.addWidget(hline())
        self._cpu_lbl = make_label("CPU   0%", 11, color=S_T2)
        self._cpu_bar = make_pbar(6)
        self._mem_lbl = make_label("RAM   0%", 11, color=S_T2)
        self._mem_bar = make_pbar(6)
        for lbl, bar in [(self._cpu_lbl, self._cpu_bar), (self._mem_lbl, self._mem_bar)]:
            bl.addWidget(lbl); bl.addWidget(bar)
        lay.addWidget(bc)
        lay.addStretch()

    def update_stats(self, d):
        self._g_cpu.set_value(d["cpu"])
        self._g_mem.set_value(d["mem"], sub=f"{d['mem_avail']}GB free")
        self._g_temp.set_value(
            min(d["temp"]/100*100, 100) if d.get("temp") else 0,
            sub=f"{d['temp']}°C" if d.get("temp") else "N/A"
        )
        self._s_freq.set_value(d["freq"], "MHz")
        self._s_free.set_value(d["mem_avail"], "GB")
        self._s_total.set_value(d["mem_total"], "GB")
        self._cpu_bar.setValue(int(d["cpu"]))
        self._mem_bar.setValue(int(d["mem"]))
        self._cpu_lbl.setText(f"CPU   {d['cpu']:.1f}%")
        self._mem_lbl.setText(f"RAM   {d['mem']:.1f}%  ·  {d['mem_avail']}GB available")


class RAMTab(QWidget):
    def __init__(self):
        super().__init__()
        pass  # solid bg
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(14)
        sr = QHBoxLayout(); sr.setSpacing(12)
        self._s_used  = StatCard("Used",      "—", "GB")
        self._s_free  = StatCard("Available", "—", "GB")
        self._s_total = StatCard("Total",     "—", "GB")
        for s in (self._s_used, self._s_free, self._s_total): sr.addWidget(s)
        lay.addLayout(sr)
        c = GlassCard(radius=14, alpha=12)
        cl = QVBoxLayout(c); cl.setContentsMargins(18,14,18,14); cl.setSpacing(10)
        cl.addWidget(make_label("PAGE CACHE FLUSH", 10, True, S_T3)); cl.addWidget(hline())
        cl.addWidget(make_label(
            "Drops Linux page cache — frees RAM for your game without rebooting.", 12, color=S_T2
        ))
        btn = GreenBtn("🧹  Drop Page Cache & Free RAM", big=True)
        btn.clicked.connect(self._clean)
        cl.addWidget(btn)
        self._result = make_label("", 13, True, S_GREEN)
        cl.addWidget(self._result)
        lay.addWidget(c); lay.addStretch()

    def update_stats(self, d):
        total = d["mem_total"]; avail = d["mem_avail"]
        self._s_used.set_value(round(total-avail, 2), "GB")
        self._s_free.set_value(avail, "GB")
        self._s_total.set_value(total, "GB")

    def _clean(self):
        before = psutil.virtual_memory().available
        subprocess.run(["sync"], capture_output=True)
        try: open("/proc/sys/vm/drop_caches","w").write("3")
        except Exception: pass
        time.sleep(0.3)
        after = psutil.virtual_memory().available
        freed = max(0, after-before)
        self._result.setText(f"✓  Freed ~{freed/1e6:.0f} MB  →  {after/1e9:.2f} GB available")


class ProcessTab(QWidget):
    def __init__(self):
        super().__init__()
        pass  # solid bg
        self._procs = []
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(10)
        hdr = QHBoxLayout()
        hdr.addWidget(make_label("Background Processes", 13, True)); hdr.addStretch()
        ref = OutlineBtn("🔄  Refresh"); ref.clicked.connect(self._load)
        kill = RedBtn("Kill All Hogs"); kill.clicked.connect(self._kill_all)
        hdr.addWidget(ref); hdr.addWidget(kill)
        lay.addLayout(hdr)
        self._table = QTableWidget(0, 5)
        self._table.setHorizontalHeaderLabels(["Process","CPU %","RAM MB","Type",""])
        self._table.setStyleSheet(f"""
            QTableWidget {{
                background:#1c2333;border:1px solid rgba(255,255,255,18);
                border-radius:10px;gridline-color:rgba(255,255,255,8);color:{S_T1};font-size:12px;
            }}
            QTableWidget::item{{padding:6px 8px;border:none;}}
            QTableWidget::item:selected{{background:#252d3d;}}
            QHeaderView::section{{
                background:#252d3d;color:{S_T3};border:none;
                padding:6px 8px;font-size:10px;font-weight:bold;letter-spacing:1px;
                border-bottom:1px solid rgba(255,255,255,15);
            }}
        """)
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        for i in (1,2,3,4): hh.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        self._table.verticalHeader().setVisible(False)
        self._table.setSelectionMode(QTableWidget.NoSelection)
        lay.addWidget(self._table)
        self._load()

    def _load(self):
        SKIP = {"python3","ar1thm3tic","bash","sh","systemd","kthreadd","Xorg",
                "Xwayland","kwin_wayland","gnome-shell","mutter","pipewire",
                "pulseaudio","dbus-daemon","NetworkManager"}
        HEAVY = {"chrome","chromium","firefox","slack","discord","telegram",
                 "skype","zoom","thunderbird","evolution","dropbox","nextcloud",
                 "gnome-software","packagekitd","electron","spotify"}
        procs = []
        for pr in psutil.process_iter(["pid","name","cpu_percent","memory_info"]):
            try:
                nm = pr.info["name"]
                if nm in SKIP or nm.startswith("kworker"): continue
                mb = round(pr.info["memory_info"].rss/1e6,1)
                if mb < 10: continue
                procs.append({"pid":pr.info["pid"],"name":nm,
                              "cpu":round(pr.info["cpu_percent"],1),"mem_mb":mb,
                              "killable":any(h in nm.lower() for h in HEAVY)})
            except Exception: pass
        procs.sort(key=lambda x:x["mem_mb"],reverse=True)
        self._procs = procs[:35]
        self._table.setRowCount(len(self._procs))
        for row, pr in enumerate(self._procs):
            items = [QTableWidgetItem(pr["name"]),
                     QTableWidgetItem(f"{pr['cpu']}%"),
                     QTableWidgetItem(f"{pr['mem_mb']}"),
                     QTableWidgetItem("HOG" if pr["killable"] else "SYS")]
            from PyQt5.QtGui import QColor
            items[0].setForeground(QColor(S_T1))
            items[1].setForeground(QColor(S_YELLOW if pr["cpu"]>15 else S_T2))
            items[2].setForeground(QColor(S_YELLOW if pr["mem_mb"]>300 else S_T2))
            items[3].setForeground(QColor(S_GREEN if pr["killable"] else S_T3))
            for col, it in enumerate(items):
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                it.setTextAlignment(Qt.AlignLeft|Qt.AlignVCenter if col==0 else Qt.AlignRight|Qt.AlignVCenter)
                self._table.setItem(row, col, it)
            if pr["killable"]:
                btn = RedBtn("Kill")
                pid = pr["pid"]
                btn.clicked.connect(lambda _, p=pid, r=row: self._kill(p,r))
                self._table.setCellWidget(row, 4, btn)

    def _kill(self, pid, row):
        try: psutil.Process(pid).terminate(); self._table.removeRow(row)
        except Exception: pass

    def _kill_all(self):
        for p in self._procs:
            if p["killable"]:
                try: psutil.Process(p["pid"]).terminate()
                except Exception: pass
        self._load()


class JVMTab(QWidget):
    def __init__(self):
        super().__init__()
        pass  # solid bg
        self._data = {}
        self._build()
        self._load()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(12)
        hdr = QHBoxLayout()
        hdr.addWidget(make_label("Optimal JVM Flags — Minecraft / Java 21", 13, True)); hdr.addStretch()
        cf = OutlineBtn("📋 Copy Flags"); cf.clicked.connect(self._copy_flags)
        cs = OutlineBtn("📋 Copy Script"); cs.clicked.connect(self._copy_script)
        hdr.addWidget(cf); hdr.addWidget(cs)
        lay.addLayout(hdr)
        sr = QHBoxLayout(); sr.setSpacing(10)
        self._s_heap = StatCard("Heap","—","GB")
        self._s_gc   = StatCard("GC","ZGC Gen","")
        self._s_java = StatCard("Java","21 LTS","")
        for s in (self._s_heap,self._s_gc,self._s_java): sr.addWidget(s)
        lay.addLayout(sr)
        self._flags_text = QTextEdit(); self._flags_text.setReadOnly(True); self._flags_text.setFixedHeight(160)
        self._flags_text.setStyleSheet(
            f"background:#1c2333;color:{S_GREEN};border:none;"
            f"border-radius:8px;font-family:'Courier New',monospace;font-size:11px;padding:10px;"
        )
        lay.addWidget(self._flags_text)
        self._explain = QLabel(); self._explain.setWordWrap(True)
        self._explain.setStyleSheet(f"color:{S_T2};font-size:12px;background:transparent;")
        lay.addWidget(self._explain)

        mods_card = GlassCard(radius=12, alpha=12)
        ml = QVBoxLayout(mods_card); ml.setContentsMargins(14,12,14,12); ml.setSpacing(6)
        ml.addWidget(make_label("MUST-HAVE FABRIC MODS", 10, True, S_T3)); ml.addWidget(hline())
        for nm, desc in [
            ("Sodium",         "Replaces the renderer — biggest single FPS boost"),
            ("Lithium",        "Server-side logic optimizations"),
            ("Starlight",      "Full lighting engine rewrite"),
            ("FerriteCore",    "Cuts RAM usage 30-40%"),
            ("EntityCulling",  "Skip rendering entities out of sight"),
            ("ImmediatelyFast","Immediate-mode rendering speedup"),
            ("ModernFix",      "General micro-optimizations"),
        ]:
            r = QHBoxLayout()
            nl = QLabel(f"⚡  <b style='color:{S_GREEN}'>{nm}</b>"); nl.setFixedWidth(160)
            nl.setStyleSheet("background:transparent;font-size:12px;")
            dl = QLabel(desc); dl.setStyleSheet(f"color:{S_T2};font-size:11px;background:transparent;")
            r.addWidget(nl); r.addWidget(dl); r.addStretch()
            ml.addLayout(r)
        lay.addWidget(mods_card)
        lay.addStretch()

    def _load(self):
        total = psutil.virtual_memory().total / 1e9
        self._data = opt.generate_jvm_flags(total)
        self._s_heap.set_value(self._data["heap_gb"], "GB")
        self._flags_text.setPlainText("\n".join(self._data["flags"]))
        ex = self._data["explanation"]
        self._explain.setText("  ".join(
            f"<b style='color:{S_T1}'>{k}:</b> {v}" for k,v in ex.items()
        ))

    def _copy_flags(self):
        if self._data.get("flags"):
            from PyQt5.QtWidgets import QApplication
            QApplication.clipboard().setText(" ".join(self._data["flags"]))

    def _copy_script(self):
        if self._data.get("launch"):
            from PyQt5.QtWidgets import QApplication
            QApplication.clipboard().setText(self._data["launch"])


class SystemPage(QWidget):
    def __init__(self):
        super().__init__()
        pass  # solid bg
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 20)
        root.setSpacing(14)
        root.addWidget(make_label("SYSTEM BOOSTER", 20, True))
        root.addWidget(accent_bar())

        tabs = QTabWidget()
        tabs.setStyleSheet(f"""
            QTabWidget::pane {{
                background:transparent; border:none;
            }}
            QTabBar::tab {{
                background:transparent; color:{S_T2}; padding:8px 20px;
                font-size:11px; font-weight:700; text-transform:uppercase;
                letter-spacing:0.5px; border-bottom:2px solid transparent;
            }}
            QTabBar::tab:selected {{ color:{S_GREEN}; border-bottom:2px solid {S_GREEN}; }}
            QTabBar::tab:hover {{ color:{S_T1}; }}
            QTabWidget {{ background:transparent; }}
        """)

        self._hw_tab   = HardwareTab()
        self._ram_tab  = RAMTab()
        self._proc_tab = ProcessTab()
        self._jvm_tab  = JVMTab()

        tabs.addTab(self._hw_tab,   "Hardware")
        tabs.addTab(self._ram_tab,  "RAM Cleaner")
        tabs.addTab(self._proc_tab, "Processes")
        tabs.addTab(self._jvm_tab,  "JVM / Minecraft")
        root.addWidget(tabs)

    def update_stats(self, d):
        self._hw_tab.update_stats(d)
        self._ram_tab.update_stats(d)
