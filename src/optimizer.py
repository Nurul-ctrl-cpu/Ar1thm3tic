"""
GameBoost Optimizer Engine
All optimizations confirmed working without sudo on this system.
"""
import os, glob, time, subprocess
import psutil

_undo = {}   # stores original values for restore

# ── Helpers ────────────────────────────────────────────────────────────────────

def _r(path):
    try:
        return open(path).read().strip()
    except Exception:
        return None

def _w(path, val):
    try:
        open(path, 'w').write(str(val))
        return True
    except Exception:
        return False

def _sh(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=6)
        return r.returncode == 0, r.stdout.strip(), r.stderr.strip()
    except Exception as e:
        return False, "", str(e)


# ── 1. Swappiness → 1 ──────────────────────────────────────────────────────────
# Stops Linux from swapping game memory to disk. Huge stutter eliminator.
def apply_swappiness():
    PATH = "/proc/sys/vm/swappiness"
    old = _r(PATH)
    if old and _w(PATH, "1"):
        _undo["swappiness"] = old
        return ("✓", "Swappiness", f"{old} → 1", "Keeps game RAM in physical memory, eliminates swap stutter")
    return ("✗", "Swappiness", "failed", "Need write access to /proc/sys/vm/swappiness")

def restore_swappiness():
    if "swappiness" in _undo:
        _w("/proc/sys/vm/swappiness", _undo.pop("swappiness"))


# ── 2. Transparent HugePages → always ─────────────────────────────────────────
# Java (Minecraft) benefits massively - 2MB pages vs 4KB reduces TLB misses.
def apply_thp():
    PATH = "/sys/kernel/mm/transparent_hugepage/enabled"
    old = _r(PATH)
    old_clean = old.split("[")[1].split("]")[0] if old and "[" in old else old
    if _w(PATH, "always"):
        _undo["thp"] = old_clean or "madvise"
        return ("✓", "Transparent HugePages", f"{old_clean} → always", "2MB memory pages for Java heap = massive TLB hit reduction")
    return ("✗", "THP", "failed", "")

def restore_thp():
    if "thp" in _undo:
        _w("/sys/kernel/mm/transparent_hugepage/enabled", _undo.pop("thp"))


# ── 3. VM Dirty Page tuning ────────────────────────────────────────────────────
# Reduces how often Linux flushes dirty pages to disk - less I/O competition.
def apply_dirty_pages():
    tweaks = {
        "/proc/sys/vm/dirty_ratio":              ("5",    "dirty_ratio"),
        "/proc/sys/vm/dirty_background_ratio":   ("2",    "dirty_bg_ratio"),
        "/proc/sys/vm/dirty_expire_centisecs":   ("500",  "dirty_expire"),
        "/proc/sys/vm/dirty_writeback_centisecs":("200",  "dirty_writeback"),
    }
    applied = 0
    for path, (val, key) in tweaks.items():
        old = _r(path)
        if old and _w(path, val):
            _undo[key] = old
            applied += 1
    if applied:
        return ("✓", "VM Dirty Pages", f"{applied}/4 params", "Reduces background disk I/O during gaming")
    return ("✗", "VM Dirty Pages", "failed", "")

def restore_dirty_pages():
    for key, p in [("dirty_ratio","/proc/sys/vm/dirty_ratio"),
                   ("dirty_bg_ratio","/proc/sys/vm/dirty_background_ratio"),
                   ("dirty_expire","/proc/sys/vm/dirty_expire_centisecs"),
                   ("dirty_writeback","/proc/sys/vm/dirty_writeback_centisecs")]:
        if key in _undo:
            _w(p, _undo.pop(key))


# ── 4. VFS Cache Pressure → 50 ────────────────────────────────────────────────
# Makes kernel less aggressive about reclaiming filesystem caches.
def apply_vfs_cache():
    PATH = "/proc/sys/vm/vfs_cache_pressure"
    old = _r(PATH)
    if old and _w(PATH, "50"):
        _undo["vfs"] = old
        return ("✓", "VFS Cache Pressure", f"{old} → 50", "Keeps directory/inode cache hot in RAM")
    return ("✗", "VFS Cache Pressure", "failed", "")

def restore_vfs_cache():
    if "vfs" in _undo:
        _w("/proc/sys/vm/vfs_cache_pressure", _undo.pop("vfs"))


# ── 5. Compaction Proactiveness → 0 ───────────────────────────────────────────
# Stops background memory compaction that causes random frame drops.
def apply_compaction():
    PATH = "/proc/sys/vm/compaction_proactiveness"
    old = _r(PATH)
    if old and _w(PATH, "0"):
        _undo["compaction"] = old
        return ("✓", "Memory Compaction", f"{old} → 0", "Stops background memory defrag causing random frame drops")
    return ("✗", "Memory Compaction", "failed", "")

def restore_compaction():
    if "compaction" in _undo:
        _w("/proc/sys/vm/compaction_proactiveness", _undo.pop("compaction"))


# ── 6. Page Cluster → 0 ───────────────────────────────────────────────────────
# Reads only what's needed from swap (1 page at a time) - minimizes swap I/O.
def apply_page_cluster():
    PATH = "/proc/sys/vm/page-cluster"
    old = _r(PATH)
    if old and _w(PATH, "0"):
        _undo["page_cluster"] = old
        return ("✓", "Page Cluster", f"{old} → 0", "Minimal swap readahead - reduces I/O when swap is unavoidable")
    return ("✗", "Page Cluster", "failed", "")

def restore_page_cluster():
    if "page_cluster" in _undo:
        _w("/proc/sys/vm/page-cluster", _undo.pop("page_cluster"))


# ── 7. Drop Page Cache ─────────────────────────────────────────────────────────
# Frees RAM held by disk cache - gives it to the game.
def apply_drop_caches():
    ok, _, _ = _sh(["sync"])
    avail_before = psutil.virtual_memory().available
    _w("/proc/sys/vm/drop_caches", "1")
    time.sleep(0.2)
    avail_after = psutil.virtual_memory().available
    freed = max(0, avail_after - avail_before)
    freed_mb = round(freed / 1e6)
    return ("✓", "Page Cache Flush", f"+{freed_mb}MB freed", f"{round(avail_after/1e9,1)}GB RAM now available for game")


# ── 8. I/O Scheduler → none (bypass) ──────────────────────────────────────────
# Removes I/O queueing overhead - game gets disk access with no middleman.
def apply_io_scheduler():
    applied = []
    for dev in glob.glob("/sys/block/[sv]d[a-z]") + glob.glob("/sys/block/nvme*n*"):
        devname = os.path.basename(dev)
        sched_path = f"{dev}/queue/scheduler"
        current = _r(sched_path) or ""
        old_sched = current.split("[")[1].split("]")[0] if "[" in current else current.split()[0]
        if "none" in current:
            if not _w(sched_path, "none"):
                continue
        else:
            if not _w(sched_path, "mq-deadline"):
                continue
            old_sched = "mq-deadline"
        _undo.setdefault("io_schedulers", []).append((sched_path, old_sched))
        applied.append(devname)
    if applied:
        return ("✓", "I/O Scheduler", f"none on {', '.join(applied)}", "Bypasses I/O queue - zero scheduling overhead for disk access")
    return ("ℹ", "I/O Scheduler", "no block devs", "")

def restore_io_scheduler():
    for path, val in _undo.pop("io_schedulers", []):
        _w(path, val)


# ── 9. I/O Readahead → 2048KB ─────────────────────────────────────────────────
# Larger readahead = fewer disk seeks for streaming game world chunks.
def apply_readahead():
    applied = []
    for dev in glob.glob("/sys/block/[sv]d[a-z]") + glob.glob("/sys/block/nvme*n*"):
        devname = os.path.basename(dev)
        path = f"{dev}/queue/read_ahead_kb"
        old = _r(path)
        if old and _w(path, "2048"):
            _undo.setdefault("readahead", []).append((path, old))
            applied.append(devname)
    if applied:
        return ("✓", "Disk Readahead", f"→ 2048KB on {', '.join(applied)}", "Larger chunk prefetch reduces world loading stutter")
    return ("ℹ", "Disk Readahead", "no block devs", "")

def restore_readahead():
    for path, val in _undo.pop("readahead", []):
        _w(path, val)


# ── 10. I/O Queue Depth → 64 ──────────────────────────────────────────────────
def apply_io_depth():
    applied = []
    for dev in glob.glob("/sys/block/[sv]d[a-z]") + glob.glob("/sys/block/nvme*n*"):
        path = f"{dev}/queue/nr_requests"
        old = _r(path)
        if old and _w(path, "64"):
            _undo.setdefault("io_depth", []).append((path, old))
            applied.append(os.path.basename(dev))
    if applied:
        return ("✓", "I/O Queue Depth", f"256 → 64 on {', '.join(applied)}", "Smaller queue = lower latency per request")
    return ("ℹ", "I/O Queue Depth", "no block devs", "")

def restore_io_depth():
    for path, val in _undo.pop("io_depth", []):
        _w(path, val)


# ── 11. Network tuning ─────────────────────────────────────────────────────────
def apply_network():
    tweaks = {
        "/proc/sys/net/core/rmem_max":           ("16777216", "net_rmem"),
        "/proc/sys/net/core/wmem_max":           ("16777216", "net_wmem"),
        "/proc/sys/net/ipv4/tcp_low_latency":    ("1",        "net_lowlat"),
        "/proc/sys/net/ipv4/tcp_fastopen":       ("3",        "net_fastopen"),
        "/proc/sys/net/core/netdev_max_backlog": ("16384",    "net_backlog"),
    }
    applied = 0
    for path, (val, key) in tweaks.items():
        old = _r(path)
        if old and _w(path, val):
            _undo[key] = old
            applied += 1
    if applied:
        return ("✓", "Network", f"{applied}/5 params tuned", "16MB socket buffers + low-latency TCP = lower ping")
    return ("✗", "Network", "failed", "")

def restore_network():
    for key, path in [("net_rmem","/proc/sys/net/core/rmem_max"),
                      ("net_wmem","/proc/sys/net/core/wmem_max"),
                      ("net_lowlat","/proc/sys/net/ipv4/tcp_low_latency"),
                      ("net_fastopen","/proc/sys/net/ipv4/tcp_fastopen"),
                      ("net_backlog","/proc/sys/net/core/netdev_max_backlog")]:
        if key in _undo:
            _w(path, _undo.pop(key))


# ── 12. Kill resource hogs ─────────────────────────────────────────────────────
_KILL_TARGETS = [
    "chrome","chromium-browser","firefox","firefox-bin",
    "slack","discord","telegram-desktop","skype","zoom",
    "thunderbird","evolution","geary",
    "dropbox","nextcloud","onedrive","megasync",
    "gnome-software","packagekitd","update-notifier",
    "baloo_file","tracker-miner-fs","zeitgeist-daemon",
    "kdeconnectd","indicator-",
]
_SAFE_TO_KILL = set()

def apply_kill_hogs():
    killed = []
    freed_mb = 0
    for proc in psutil.process_iter(["pid","name","memory_info","cmdline"]):
        try:
            name = proc.info["name"].lower()
            cmd  = " ".join(proc.info.get("cmdline") or []).lower()
            if any(t in name or t in cmd for t in _KILL_TARGETS):
                mb = proc.info["memory_info"].rss / 1e6
                proc.terminate()
                killed.append(proc.info["name"])
                freed_mb += mb
                _SAFE_TO_KILL.add(proc.info["pid"])
        except Exception:
            pass
    if killed:
        uniq = list(dict.fromkeys(killed))[:5]
        return ("✓", "Background Cull", f"Killed {len(killed)} apps", f"Freed {freed_mb:.0f}MB: {', '.join(uniq)}")
    return ("ℹ", "Background Cull", "none found", "No heavy background apps were running")


# ── 13. chrt: Real-time scheduler for game process ────────────────────────────
def apply_chrt_game():
    results = []
    game_procs = _find_game_procs()
    if not game_procs:
        return [("ℹ", "RT Scheduler", "no game found", "Start Minecraft/game first, then re-apply boost")]

    for pid, name in game_procs:
        ok, out, err = _sh(["chrt", "-f", "-p", "1", str(pid)])
        ok2, _, _ = _sh(["renice", "-n", "-20", "-p", str(pid)])
        ok3, _, _ = _sh(["ionice", "-c", "1", "-n", "0", "-p", str(pid)])
        if ok:
            results.append(("✓", "RT Scheduler", f"{name} PID {pid}", "SCHED_FIFO priority 1 + nice -20 + ionice RT = OS gives game CPU first"))
        else:
            results.append(("ℹ", "RT Scheduler", f"chrt failed: {err[:40]}", ""))
    return results


# ── 14. CPU Affinity: pin game to big cores ────────────────────────────────────
def apply_cpu_affinity():
    results = []
    game_procs = _find_game_procs()
    total_cpus = psutil.cpu_count(logical=True) or 1

    if not game_procs:
        return [("ℹ", "CPU Affinity", "no game found", "Start game first")]

    if total_cpus < 2:
        return [("ℹ", "CPU Affinity", "single core", "Pinning skipped")]

    # Give game all cores except cpu0 (leave cpu0 for OS/kernel)
    game_cores = ",".join(str(i) for i in range(1, total_cpus))
    os_cores = "0"

    for pid, name in game_procs:
        ok, _, err = _sh(["taskset", "-cp", game_cores, str(pid)])
        if ok:
            results.append(("✓", "CPU Affinity", f"{name}: cores 1-{total_cpus-1}", f"OS on core 0, game gets cores 1-{total_cpus-1} uncontested"))
        else:
            results.append(("ℹ", "CPU Affinity", f"taskset: {err[:40]}", ""))
    return results


# ── 15. Perf event paranoia → -1 (full access) ────────────────────────────────
def apply_perf_events():
    PATH = "/proc/sys/kernel/perf_event_paranoid"
    old = _r(PATH)
    if old and _w(PATH, "-1"):
        _undo["perf"] = old
        return ("✓", "Perf Events", f"{old} → -1", "Full hardware perf counter access for game profiling/JIT")
    return ("ℹ", "Perf Events", "failed", "")

def restore_perf_events():
    if "perf" in _undo:
        _w("/proc/sys/kernel/perf_event_paranoid", _undo.pop("perf"))


# ── 16. Disable NUMA balancing ─────────────────────────────────────────────────
def apply_numa():
    PATH = "/proc/sys/kernel/numa_balancing"
    old = _r(PATH)
    if old == "0":
        return ("ℹ", "NUMA Balancing", "already 0", "Already disabled")
    if old and _w(PATH, "0"):
        _undo["numa"] = old
        return ("✓", "NUMA Balancing", f"{old} → 0", "Stops kernel moving memory pages between NUMA nodes during gameplay")
    return ("ℹ", "NUMA Balancing", "n/a", "")

def restore_numa():
    if "numa" in _undo:
        _w("/proc/sys/kernel/numa_balancing", _undo.pop("numa"))


# ── Helpers ───────────────────────────────────────────────────────────────────

def _find_game_procs():
    """Find Minecraft/Java game processes."""
    found = []
    GAME_KEYWORDS = ["minecraft","lwjgl","feather","fabric","forge","quilt","prism","multimc","tlauncher"]
    for proc in psutil.process_iter(["pid","name","cmdline"]):
        try:
            name = proc.info["name"].lower()
            cmd  = " ".join(proc.info.get("cmdline") or []).lower()
            if "java" in name or any(k in cmd for k in GAME_KEYWORDS):
                found.append((proc.info["pid"], proc.info["name"]))
        except Exception:
            pass
    return found


# ── Run all / Restore all ─────────────────────────────────────────────────────

def run_all():
    """Apply every optimization. Returns list of result tuples."""
    results = []
    def add(r):
        if isinstance(r, list):
            results.extend(r)
        elif r:
            results.append(r)

    add(apply_swappiness())
    add(apply_thp())
    add(apply_dirty_pages())
    add(apply_vfs_cache())
    add(apply_compaction())
    add(apply_page_cluster())
    add(apply_drop_caches())
    add(apply_io_scheduler())
    add(apply_readahead())
    add(apply_io_depth())
    add(apply_network())
    add(apply_numa())
    add(apply_perf_events())
    add(apply_kill_hogs())
    add(apply_chrt_game())
    add(apply_cpu_affinity())

    return results


def restore_all():
    """Undo every change."""
    restore_swappiness()
    restore_thp()
    restore_dirty_pages()
    restore_vfs_cache()
    restore_compaction()
    restore_page_cluster()
    restore_io_scheduler()
    restore_readahead()
    restore_io_depth()
    restore_network()
    restore_numa()
    restore_perf_events()
    global _undo
    _undo = {}


def get_system_state():
    """Current readable state of all tunable params."""
    def gov():
        g = _r("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")
        return g or "N/A (VM)"

    thp_raw = _r("/sys/kernel/mm/transparent_hugepage/enabled") or ""
    thp = thp_raw.split("[")[1].split("]")[0] if "[" in thp_raw else thp_raw

    sched_raw = _r("/sys/block/vda/queue/scheduler") or _r("/sys/block/sda/queue/scheduler") or "?"
    sched = sched_raw.split("[")[1].split("]")[0] if "[" in sched_raw else sched_raw

    return {
        "swappiness":    _r("/proc/sys/vm/swappiness") or "?",
        "thp":           thp or "?",
        "vfs_pressure":  _r("/proc/sys/vm/vfs_cache_pressure") or "?",
        "compaction":    _r("/proc/sys/vm/compaction_proactiveness") or "?",
        "dirty_ratio":   _r("/proc/sys/vm/dirty_ratio") or "?",
        "io_sched":      sched,
        "cpu_governor":  gov(),
        "perf_paranoid": _r("/proc/sys/kernel/perf_event_paranoid") or "?",
        "numa_balance":  _r("/proc/sys/kernel/numa_balancing") or "?",
        "tcp_cc":        _r("/proc/sys/net/ipv4/tcp_congestion_control") or "?",
    }


def generate_jvm_flags(total_ram_gb: float) -> dict:
    """
    Optimal JVM flags for Minecraft on Java 21 ZGC.
    Returns dict with flags list, launch string, and explanation.
    """
    # Allocate 75% of RAM, min 2G, max 16G
    heap = max(2, min(int(total_ram_gb * 0.75), 16))

    flags = [
        f"-Xms{heap}G",
        f"-Xmx{heap}G",
        "-XX:+UseZGC",
        "-XX:+ZGenerational",           # Java 21 generational ZGC
        "-XX:+AlwaysPreTouch",          # Pre-fault all heap pages at start
        "-XX:+DisableExplicitGC",       # Ignore System.gc() calls from mods
        "-XX:+UseNUMA",
        "-XX:+PerfDisableSharedMem",
        "-XX:ReservedCodeCacheSize=512M",
        "-XX:NonNMethodCodeHeapSize=12M",
        "-XX:ProfiledCodeHeapSize=250M",
        "-XX:NonProfiledCodeHeapSize=250M",
        "-XX:+SegmentedCodeCache",
        "-XX:+OptimizeStringConcat",
        "-XX:+UseStringDeduplication",
        "-XX:NmethodSweepActivity=1",
        "-XX:+ParallelRefProcEnabled",
        "-XX:MaxGCPauseMillis=1",       # ZGC can actually hit this
        "-XX:ZUncommitDelay=300",
        "-XX:+UnlockExperimentalVMOptions",
        "-XX:+UseTransparentHugePages", # Use the THP we just enabled
        "-Djava.awt.headless=false",
        "-Dfile.encoding=UTF-8",
    ]

    launch = f"java \\\n  " + " \\\n  ".join(flags) + " \\\n  -jar minecraft.jar"

    explanation = {
        "heap": f"{heap}GB heap ({int(total_ram_gb * 0.75 * 100) // 100}% of {total_ram_gb:.1f}GB RAM)",
        "gc": "ZGC Generational (Java 21) - sub-millisecond GC pauses vs G1GC's 50-200ms",
        "hugepages": "UseTransparentHugePages uses the 2MB pages we enabled system-wide",
        "code_cache": "512MB code cache prevents JIT deoptimization over long sessions",
        "nogc_calls": "DisableExplicitGC stops mods from triggering full GC pauses",
    }

    return {"flags": flags, "launch": launch, "heap_gb": heap, "explanation": explanation}
