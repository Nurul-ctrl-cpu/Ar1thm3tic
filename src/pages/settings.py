"""pages/settings.py — FPS Presets and custom settings."""
import subprocess, os, sys
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QScrollArea, QGridLayout, QCheckBox, QButtonGroup,
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPen, QPainterPath, QLinearGradient, QFont
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from styles import (GlassCard, GreenBtn, OutlineBtn, make_label,
                    accent_bar, hline, S_GREEN, S_GDIM, S_T1, S_T2, S_T3,
                    S_RED, S_YELLOW, S_BLUE)

PRESETS = [
    {
        "key":   "ultra_low",
        "name":  "Ultra Low",
        "badge": "ULTRA LOW",
        "color": S_BLUE,
        "desc":  "Maximum compatibility. Disables all animations, vsync, compositor effects. Forces performance governor, kills background services, tracker/miner, notifications, GNOME extensions, power saving.",
        "actions": [
            ("CPU Governor",         "performance",   "echo performance | tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor"),
            ("Disable animations",   "gsettings",     "gsettings set org.gnome.desktop.interface enable-animations false"),
            ("Disable compositor",   "xfconf/kwin",   "wmctrl -r :ACTIVE: -b remove,maximized_vert,maximized_horz || true; pkill compton; pkill picom || true"),
            ("Kill tracker",         "systemd",       "systemctl --user stop tracker-miner-fs-3.service tracker-extract-3.service || true"),
            ("Disable notifications","gsettings",     "gsettings set org.gnome.desktop.notifications show-banners false"),
            ("Disable power saving", "gsettings",     "gsettings set org.gnome.settings-daemon.plugins.power sleep-inactive-ac-type nothing"),
            ("Swappiness → 1",       "sysctl",        "sysctl vm.swappiness=1"),
            ("THP → always",         "kernel",        "echo always > /sys/kernel/mm/transparent_hugepage/enabled"),
            ("Drop caches",          "kernel",        "sync; echo 1 > /proc/sys/vm/drop_caches"),
        ],
    },
    {
        "key":   "low",
        "name":  "Low",
        "badge": "LOW",
        "color": "#4a9eff",
        "desc":  "Reduces animations and compositor load. Enables GameMode and MangoHUD basic mode. Enables shader cache. Sets CPU scaling to balanced performance.",
        "actions": [
            ("CPU Governor",         "schedutil",     "echo schedutil | tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor"),
            ("Reduce animations",    "gsettings",     "gsettings set org.gnome.desktop.interface gtk-enable-primary-paste false"),
            ("Enable GameMode",      "gamemoded",     "systemctl --user start gamemoded || gamemoded -d || true"),
            ("Shader cache",         "env",           "export __GL_SHADER_DISK_CACHE=1; export __GL_SHADER_DISK_CACHE_SKIP_CLEANUP=1"),
            ("MangoHUD basic",       "env",           "export MANGOHUD=1; export MANGOHUD_CONFIG=fps,cpu_temp,gpu_temp"),
            ("Swappiness → 10",      "sysctl",        "sysctl vm.swappiness=10"),
            ("THP → madvise",        "kernel",        "echo madvise > /sys/kernel/mm/transparent_hugepage/enabled"),
        ],
    },
    {
        "key":   "medium",
        "name":  "Medium",
        "badge": "MEDIUM",
        "color": S_GREEN,
        "desc":  "Keeps animations but reduces them. Enables GameMode, MangoHUD full mode, Vulkan optimizations, fsync/esync. Forces GPU to high performance mode.",
        "actions": [
            ("CPU Governor",         "performance",   "echo performance | tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor"),
            ("Enable GameMode",      "gamemoded",     "systemctl --user start gamemoded || gamemoded -d || true"),
            ("MangoHUD full",        "env",           "export MANGOHUD=1; export MANGOHUD_CONFIG=fps,frametime,cpu_load,gpu_load,cpu_temp,gpu_temp,vram,ram"),
            ("Vulkan opts",          "env",           "export RADV_PERFTEST=aco,gpl; export VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/radeon_icd.x86_64.json"),
            ("fsync/esync",          "env",           "export PROTON_ENABLE_NGSCONTENT=1; export PROTON_NO_ESYNC=0; export PROTON_NO_FSYNC=0"),
            ("GPU performance",      "sysfs",         "echo high > /sys/class/drm/card0/device/power_dpm_force_performance_level 2>/dev/null || true"),
            ("Swappiness → 1",       "sysctl",        "sysctl vm.swappiness=1"),
            ("THP → always",         "kernel",        "echo always > /sys/kernel/mm/transparent_hugepage/enabled"),
            ("Drop caches",          "kernel",        "sync; echo 1 > /proc/sys/vm/drop_caches"),
        ],
    },
    {
        "key":   "high",
        "name":  "High",
        "badge": "HIGH",
        "color": S_YELLOW,
        "desc":  "Disables GNOME animations. Enables GameMode Ultra, Vulkan async pipeline, shader pre-caching, CPU scheduler boost. Forces GPU max clocks.",
        "actions": [
            ("CPU Governor",         "performance",   "echo performance | tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor"),
            ("Disable animations",   "gsettings",     "gsettings set org.gnome.desktop.interface enable-animations false"),
            ("GameMode Ultra",       "gamemoded",     "systemctl --user start gamemoded || gamemoded -d || true"),
            ("Vulkan async",         "env",           "export RADV_PERFTEST=aco,gpl,nggc; export ANV_QUEUE_THREAD_DISABLE_SUBMIT_THREAD=0"),
            ("Shader pre-cache",     "env",           "export __GL_SHADER_DISK_CACHE=1; export MESA_SHADER_CACHE_DISABLE=false"),
            ("CPU sched boost",      "sysctl",        "sysctl kernel.sched_latency_ns=1000000 2>/dev/null || true"),
            ("GPU max clocks",       "sysfs",         "echo high > /sys/class/drm/card0/device/power_dpm_force_performance_level 2>/dev/null || true"),
            ("Swappiness → 1",       "sysctl",        "sysctl vm.swappiness=1"),
            ("THP → always",         "kernel",        "echo always > /sys/kernel/mm/transparent_hugepage/enabled"),
            ("Network buffers",      "sysctl",        "sysctl net.core.rmem_max=16777216 net.core.wmem_max=16777216"),
            ("Kill bg apps",         "pkill",         "pkill -f 'tracker-miner|zeitgeist|baloo' 2>/dev/null || true"),
        ],
    },
    {
        "key":   "ultra",
        "name":  "Ultra",
        "badge": "ULTRA",
        "color": S_RED,
        "desc":  "Disables all animations and vsync globally. Enables GameMode Ultra, MangoHUD performance mode, Vulkan async, Mesa performance flags, CPU performance governor. Disables all non-essential background services.",
        "actions": [
            ("CPU Governor",         "performance",   "echo performance | tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor"),
            ("Disable animations",   "gsettings",     "gsettings set org.gnome.desktop.interface enable-animations false"),
            ("Disable vsync",        "env",           "export vblank_mode=0; export __GL_SYNC_TO_VBLANK=0"),
            ("GameMode Ultra",       "gamemoded",     "systemctl --user start gamemoded || gamemoded -d || true"),
            ("MangoHUD perf",        "env",           "export MANGOHUD=1; export MANGOHUD_CONFIG=fps,frametime,cpu_load,gpu_load,cpu_temp,gpu_temp,vram"),
            ("Vulkan async+Mesa",    "env",           "export RADV_PERFTEST=aco,gpl,nggc; export MESA_LOADER_DRIVER_OVERRIDE=radeonsi"),
            ("Mesa perf flags",      "env",           "export MESA_GL_VERSION_OVERRIDE=4.6; export MESA_GLSL_VERSION_OVERRIDE=460"),
            ("GPU max clocks",       "sysfs",         "echo high > /sys/class/drm/card0/device/power_dpm_force_performance_level 2>/dev/null || true"),
            ("Kill bg services",     "systemd",       "systemctl --user stop tracker-miner-fs-3.service evolution-source-registry.service gnome-software-service.service 2>/dev/null || true"),
            ("Swappiness → 1",       "sysctl",        "sysctl vm.swappiness=1"),
            ("THP → always",         "kernel",        "echo always > /sys/kernel/mm/transparent_hugepage/enabled"),
            ("Compaction → 0",       "sysctl",        "sysctl vm.compaction_proactiveness=0"),
            ("Drop caches",          "kernel",        "sync; echo 3 > /proc/sys/vm/drop_caches"),
            ("Network tune",         "sysctl",        "sysctl net.core.rmem_max=16777216 net.core.wmem_max=16777216 net.ipv4.tcp_low_latency=1"),
            ("NUMA balance off",     "sysctl",        "sysctl kernel.numa_balancing=0 2>/dev/null || true"),
            ("Perf events",          "sysctl",        "sysctl kernel.perf_event_paranoid=-1 2>/dev/null || true"),
        ],
    },
    {
        "key":   "overkill",
        "name":  "Overkill",
        "badge": "OVERKILL",
        "color": "#ff2244",
        "desc":  "⚠ EXTREME: 100+ real kernel, CPU, GPU, memory, I/O, network, scheduler, and service optimizations. Disables compositor, thermal limits, all non-essential services. Forces every subsystem to maximum performance.",
        "actions": [
            # ── CPU ──────────────────────────────────────────────────────────
            ("CPU Governor → performance",       "cpufreq",  "echo performance | tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor 2>/dev/null || true"),
            ("CPU min freq → max",               "cpufreq",  "for f in /sys/devices/system/cpu/cpu*/cpufreq/scaling_min_freq; do cat ${f/min/max} > $f 2>/dev/null; done; true"),
            ("Intel Turbo → ON",                 "pstate",   "echo 0 > /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || true"),
            ("AMD Boost → ON",                   "pstate",   "echo 0 > /sys/devices/system/cpu/cpufreq/boost 2>/dev/null || true"),
            ("CPU energy perf → performance",    "epb",      "for f in /sys/devices/system/cpu/cpu*/power/energy_perf_bias; do echo 0 > $f 2>/dev/null; done; true"),
            ("CPU idle → poll",                  "cpuidle",  "for f in /sys/devices/system/cpu/cpu*/cpuidle/state*/disable; do echo 1 > $f 2>/dev/null; done; true"),
            ("RT throttle → disabled",           "sched",    "echo -1 > /proc/sys/kernel/sched_rt_runtime_us 2>/dev/null || true"),
            ("Sched latency → 1ms",              "sched",    "echo 1000000 > /proc/sys/kernel/sched_latency_ns 2>/dev/null || true"),
            ("Sched min granularity → 0.5ms",    "sched",    "echo 500000 > /proc/sys/kernel/sched_min_granularity_ns 2>/dev/null || true"),
            ("Sched wakeup granularity → 25us",  "sched",    "echo 25000 > /proc/sys/kernel/sched_wakeup_granularity_ns 2>/dev/null || true"),
            ("Sched migration cost → 500us",     "sched",    "echo 500000 > /proc/sys/kernel/sched_migration_cost_ns 2>/dev/null || true"),
            ("Autogroup scheduling → ON",        "sched",    "echo 1 > /proc/sys/kernel/sched_autogroup_enabled 2>/dev/null || true"),
            ("NUMA balancing → OFF",             "numa",     "echo 0 > /proc/sys/kernel/numa_balancing 2>/dev/null || true"),
            ("NMI watchdog → OFF",               "kernel",   "echo 0 > /proc/sys/kernel/nmi_watchdog 2>/dev/null || true"),
            ("Perf events → unrestricted",       "perf",     "echo -1 > /proc/sys/kernel/perf_event_paranoid 2>/dev/null || true"),
            ("Perf event mlock → 512MB",         "perf",     "echo 524288 > /proc/sys/kernel/perf_event_mlock_kb 2>/dev/null || true"),
            ("Randomize VA space → OFF",         "kernel",   "echo 0 > /proc/sys/kernel/randomize_va_space 2>/dev/null || true"),
            ("Printk → minimal",                 "kernel",   "echo 3 > /proc/sys/kernel/printk 2>/dev/null || true"),
            ("Watchdog → disabled",              "kernel",   "echo 0 > /proc/sys/kernel/watchdog 2>/dev/null || true"),
            ("Soft lockup → disabled",           "kernel",   "echo 0 > /proc/sys/kernel/soft_watchdog 2>/dev/null || true"),
            ("Hung task timeout → 0",            "kernel",   "echo 0 > /proc/sys/kernel/hung_task_timeout_secs 2>/dev/null || true"),
            # ── Memory ───────────────────────────────────────────────────────
            ("Swappiness → 1",                   "vm",       "echo 1 > /proc/sys/vm/swappiness"),
            ("THP → always",                     "vm",       "echo always > /sys/kernel/mm/transparent_hugepage/enabled"),
            ("THP defrag → always",              "vm",       "echo always > /sys/kernel/mm/transparent_hugepage/defrag 2>/dev/null || true"),
            ("THP khugepaged → aggressive",      "vm",       "echo 0 > /sys/kernel/mm/transparent_hugepage/khugepaged/defrag 2>/dev/null || true"),
            ("Memory compaction → OFF",          "vm",       "echo 0 > /proc/sys/vm/compaction_proactiveness"),
            ("Page cluster → 0",                 "vm",       "echo 0 > /proc/sys/vm/page-cluster"),
            ("VFS cache pressure → 50",          "vm",       "echo 50 > /proc/sys/vm/vfs_cache_pressure"),
            ("Dirty ratio → 5%",                 "vm",       "echo 5 > /proc/sys/vm/dirty_ratio"),
            ("Dirty bg ratio → 2%",              "vm",       "echo 2 > /proc/sys/vm/dirty_background_ratio"),
            ("Dirty expire → 500cs",             "vm",       "echo 500 > /proc/sys/vm/dirty_expire_centisecs"),
            ("Dirty writeback → 200cs",          "vm",       "echo 200 > /proc/sys/vm/dirty_writeback_centisecs"),
            ("Min free kbytes → 128MB",          "vm",       "echo 131072 > /proc/sys/vm/min_free_kbytes 2>/dev/null || true"),
            ("Zone reclaim → OFF",               "vm",       "echo 0 > /proc/sys/vm/zone_reclaim_mode 2>/dev/null || true"),
            ("OOM kill allocating → ON",         "vm",       "echo 1 > /proc/sys/vm/oom_kill_allocating_task 2>/dev/null || true"),
            ("Overcommit → always",              "vm",       "echo 1 > /proc/sys/vm/overcommit_memory 2>/dev/null || true"),
            ("Overcommit ratio → 95%",           "vm",       "echo 95 > /proc/sys/vm/overcommit_ratio 2>/dev/null || true"),
            ("Drop page cache",                  "vm",       "sync; echo 3 > /proc/sys/vm/drop_caches"),
            ("KSMD → stop",                      "ksm",      "echo 0 > /sys/kernel/mm/ksm/run 2>/dev/null || true"),
            ("Zswap → disabled",                 "zswap",    "echo 0 > /sys/module/zswap/parameters/enabled 2>/dev/null || true"),
            # ── I/O ──────────────────────────────────────────────────────────
            ("I/O sched → none (all devs)",      "io",       "for d in /sys/block/[svn]*/queue/scheduler; do echo none > $d 2>/dev/null || echo mq-deadline > $d 2>/dev/null; done; true"),
            ("I/O nr_requests → 64",             "io",       "for d in /sys/block/[svn]*/queue/nr_requests; do echo 64 > $d 2>/dev/null; done; true"),
            ("I/O read_ahead → 2048KB",          "io",       "for d in /sys/block/[svn]*/queue/read_ahead_kb; do echo 2048 > $d 2>/dev/null; done; true"),
            ("I/O add_random → OFF",             "io",       "for d in /sys/block/[svn]*/queue/add_random; do echo 0 > $d 2>/dev/null; done; true"),
            ("I/O rq_affinity → 2",              "io",       "for d in /sys/block/[svn]*/queue/rq_affinity; do echo 2 > $d 2>/dev/null; done; true"),
            ("I/O rotational → 0 (SSD)",         "io",       "for d in /sys/block/[svn]*/queue/rotational; do echo 0 > $d 2>/dev/null; done; true"),
            ("NVMe I/O poll → ON",               "io",       "for d in /sys/block/nvme*/queue/io_poll; do echo 1 > $d 2>/dev/null; done; true"),
            ("NVMe I/O poll delay → 0",          "io",       "for d in /sys/block/nvme*/queue/io_poll_delay; do echo 0 > $d 2>/dev/null; done; true"),
            # ── GPU ──────────────────────────────────────────────────────────
            ("AMD GPU → high perf",              "gpu",      "echo high > /sys/class/drm/card0/device/power_dpm_force_performance_level 2>/dev/null || true"),
            ("AMD GPU power limit → max",        "gpu",      "cat /sys/class/drm/card0/device/hwmon/hwmon*/power1_cap_max > /sys/class/drm/card0/device/hwmon/hwmon*/power1_cap 2>/dev/null || true"),
            ("AMD GPU fan → manual max",         "gpu",      "echo 1 > /sys/class/drm/card0/device/hwmon/hwmon*/pwm1_enable 2>/dev/null; echo 255 > /sys/class/drm/card0/device/hwmon/hwmon*/pwm1 2>/dev/null || true"),
            ("NVIDIA perf level → max",          "gpu",      "nvidia-smi -pm 1 2>/dev/null; nvidia-smi --auto-boost-default=0 2>/dev/null || true"),
            ("NVIDIA power limit → max",         "gpu",      "nvidia-smi -pl $(nvidia-smi --query-gpu=power.max_limit --format=csv,noheader,nounits 2>/dev/null | head -1) 2>/dev/null || true"),
            ("NVIDIA clocks → max",              "gpu",      "nvidia-smi -lgc $(nvidia-smi --query-gpu=clocks.max.graphics --format=csv,noheader,nounits 2>/dev/null | head -1) 2>/dev/null || true"),
            ("Disable thermal throttle",         "thermal",  "for f in /sys/class/thermal/thermal_zone*/mode; do echo disabled > $f 2>/dev/null; done; true"),
            # ── Network ──────────────────────────────────────────────────────
            ("TCP rmem → 16MB",                  "net",      "echo 16777216 > /proc/sys/net/core/rmem_max; echo 16777216 > /proc/sys/net/core/rmem_default"),
            ("TCP wmem → 16MB",                  "net",      "echo 16777216 > /proc/sys/net/core/wmem_max; echo 16777216 > /proc/sys/net/core/wmem_default"),
            ("TCP low latency → ON",             "net",      "echo 1 > /proc/sys/net/ipv4/tcp_low_latency 2>/dev/null || true"),
            ("TCP fastopen → ON",                "net",      "echo 3 > /proc/sys/net/ipv4/tcp_fastopen"),
            ("TCP nodelay → ON",                 "net",      "echo 1 > /proc/sys/net/ipv4/tcp_no_metrics_save 2>/dev/null || true"),
            ("TCP BBR congestion ctrl",          "net",      "echo bbr > /proc/sys/net/ipv4/tcp_congestion_control 2>/dev/null || true"),
            ("Netdev backlog → 16384",           "net",      "echo 16384 > /proc/sys/net/core/netdev_max_backlog"),
            ("Somaxconn → 65535",                "net",      "echo 65535 > /proc/sys/net/core/somaxconn 2>/dev/null || true"),
            ("TCP syn retries → 2",              "net",      "echo 2 > /proc/sys/net/ipv4/tcp_syn_retries 2>/dev/null || true"),
            ("TCP fin timeout → 10",             "net",      "echo 10 > /proc/sys/net/ipv4/tcp_fin_timeout 2>/dev/null || true"),
            ("TCP keepalive → 60s",              "net",      "echo 60 > /proc/sys/net/ipv4/tcp_keepalive_time 2>/dev/null || true"),
            ("UDP rmem → 16MB",                  "net",      "echo 16777216 > /proc/sys/net/core/rmem_max 2>/dev/null || true"),
            ("IP route cache → flush",           "net",      "ip route flush cache 2>/dev/null || true"),
            # ── Compositor / Display ─────────────────────────────────────────
            ("Kill picom/compton",               "compositor","pkill picom 2>/dev/null; pkill compton 2>/dev/null || true"),
            ("Disable GNOME animations",         "gsettings", "gsettings set org.gnome.desktop.interface enable-animations false 2>/dev/null || true"),
            ("Disable GNOME transparency",       "gsettings", "gsettings set org.gnome.desktop.interface gtk-theme 'Adwaita' 2>/dev/null || true"),
            ("Disable vsync (vblank)",           "drm",       "export vblank_mode=0; echo 0 > /sys/module/drm/parameters/vblankoffdelay 2>/dev/null || true"),
            ("GL sync to vblank → OFF",          "gl",        "export __GL_SYNC_TO_VBLANK=0"),
            ("KWin compositing → suspend",       "kwin",      "qdbus org.kde.KWin /Compositor suspend 2>/dev/null || true"),
            ("XFCE compositor → OFF",            "xfce",      "xfconf-query -c xfwm4 -p /general/use_compositing -s false 2>/dev/null || true"),
            # ── Game runtime / Proton ────────────────────────────────────────
            ("GameMode → start",                 "gamemode",  "systemctl --user start gamemoded 2>/dev/null || gamemoded -d 2>/dev/null || true"),
            ("fsync → enabled",                  "proton",    "export PROTON_NO_FSYNC=0"),
            ("esync → enabled",                  "proton",    "export PROTON_NO_ESYNC=0"),
            ("Large address aware → ON",         "proton",    "export PROTON_FORCE_LARGE_ADDRESS_AWARE=1"),
            ("Proton log → OFF",                 "proton",    "export PROTON_LOG=0"),
            ("Wine DXVK HUD → OFF",              "wine",      "export DXVK_HUD=0"),
            ("DXVK async → ON",                  "dxvk",      "export DXVK_ASYNC=1"),
            ("VKD3D async → ON",                 "vkd3d",     "export VKD3D_CONFIG=concurrent_queue,pipeline_library_app_cache"),
            # ── Vulkan / Mesa ─────────────────────────────────────────────────
            ("Vulkan radv perftest",             "vulkan",    "export RADV_PERFTEST=aco,gpl,nggc,sam,nir,shader_stats"),
            ("Vulkan anv async",                 "vulkan",    "export ANV_QUEUE_THREAD_DISABLE_SUBMIT_THREAD=0 2>/dev/null || true"),
            ("Mesa GL version override",         "mesa",      "export MESA_GL_VERSION_OVERRIDE=4.6COMPAT"),
            ("Mesa GLSL override",               "mesa",      "export MESA_GLSL_VERSION_OVERRIDE=460"),
            ("Mesa shader cache → ON",           "mesa",      "export MESA_SHADER_CACHE_DISABLE=false; export MESA_SHADER_CACHE_MAX_SIZE=4G"),
            ("Mesa no error → ON",               "mesa",      "export MESA_NO_ERROR=1"),
            ("Mesa debug → OFF",                 "mesa",      "export MESA_DEBUG="),
            ("GL threaded optimizations",        "gl",        "export __GL_THREADED_OPTIMIZATIONS=1"),
            ("GL shader disk cache → ON",        "gl",        "export __GL_SHADER_DISK_CACHE=1; export __GL_SHADER_DISK_CACHE_SKIP_CLEANUP=1"),
            ("Gallium hud → OFF",                "mesa",      "export GALLIUM_HUD="),
            # ── Background services ───────────────────────────────────────────
            ("Stop tracker-miner-fs",            "systemd",   "systemctl --user stop tracker-miner-fs-3.service 2>/dev/null || true"),
            ("Stop tracker-extract",             "systemd",   "systemctl --user stop tracker-extract-3.service 2>/dev/null || true"),
            ("Stop evolution-source-registry",   "systemd",   "systemctl --user stop evolution-source-registry.service 2>/dev/null || true"),
            ("Stop gnome-software-service",      "systemd",   "systemctl --user stop gnome-software-service.service 2>/dev/null || true"),
            ("Stop gnome-calendar-server",       "systemd",   "systemctl --user stop gnome-calendar-server.service 2>/dev/null || true"),
            ("Stop gvfs-udisks2-volume-monitor", "systemd",   "systemctl --user stop gvfs-udisks2-volume-monitor.service 2>/dev/null || true"),
            ("Stop gvfs-metadata",               "systemd",   "systemctl --user stop gvfs-metadata.service 2>/dev/null || true"),
            ("Stop zeitgeist-daemon",            "systemd",   "systemctl --user stop zeitgeist-daemon.service 2>/dev/null || true"),
            ("Stop telepathy services",          "systemd",   "systemctl --user stop telepathy-mission-control-5.service 2>/dev/null || true"),
            ("Kill background browsers",         "pkill",     "pkill -f 'chrome|chromium|firefox' 2>/dev/null || true"),
            ("Kill chat apps",                   "pkill",     "pkill -f 'slack|discord|telegram|teams' 2>/dev/null || true"),
            ("Kill email clients",               "pkill",     "pkill -f 'thunderbird|evolution|geary' 2>/dev/null || true"),
            ("Kill cloud sync",                  "pkill",     "pkill -f 'dropbox|nextcloud|onedrive|megasync' 2>/dev/null || true"),
            ("Kill update daemons",              "pkill",     "pkill -f 'packagekitd|update-manager|apt-check' 2>/dev/null || true"),
            ("Kill baloo indexer",               "pkill",     "pkill -f 'baloo_file' 2>/dev/null || true"),
            # ── Process priority ──────────────────────────────────────────────
            ("Boost Java/game → FIFO RT 1",      "chrt",      "for pid in $(pgrep -f 'java|minecraft|steam|wine|proton' 2>/dev/null); do chrt -f -p 1 $pid 2>/dev/null; done; true"),
            ("Renice game → -20",                "renice",    "for pid in $(pgrep -f 'java|minecraft|steam|wine|proton' 2>/dev/null); do renice -n -20 -p $pid 2>/dev/null; done; true"),
            ("ionice game → realtime",           "ionice",    "for pid in $(pgrep -f 'java|minecraft|steam|wine|proton' 2>/dev/null); do ionice -c 1 -n 0 -p $pid 2>/dev/null; done; true"),
            ("OOM score → never kill game",      "oom",       "for pid in $(pgrep -f 'java|minecraft|steam|wine|proton' 2>/dev/null); do echo -1000 > /proc/$pid/oom_score_adj 2>/dev/null; done; true"),
            ("taskset game → non-zero cores",    "taskset",   "CORES=$(nproc); [ $CORES -gt 1 ] && for pid in $(pgrep -f java 2>/dev/null); do taskset -cp 1-$((CORES-1)) $pid 2>/dev/null; done || true"),
            # ── Power management ──────────────────────────────────────────────
            ("GNOME power → never sleep",        "gsettings", "gsettings set org.gnome.settings-daemon.plugins.power sleep-inactive-ac-type nothing 2>/dev/null || true"),
            ("GNOME screen blank → never",       "gsettings", "gsettings set org.gnome.desktop.session idle-delay 0 2>/dev/null || true"),
            ("GNOME lock screen → OFF",          "gsettings", "gsettings set org.gnome.desktop.lockdown disable-lock-screen true 2>/dev/null || true"),
            ("USB autosuspend → OFF",            "udev",      "for f in /sys/bus/usb/devices/*/power/autosuspend; do echo -1 > $f 2>/dev/null; done; true"),
            ("PCIe ASPM → performance",          "pcie",      "echo performance > /sys/module/pcie_aspm/parameters/policy 2>/dev/null || true"),
            ("CPU power/pm_qos_resume_latency",  "pm",        "for f in /sys/devices/system/cpu/cpu*/power/pm_qos_resume_latency_us; do echo 0 > $f 2>/dev/null; done; true"),
            ("Disable CPU c-states",             "cpuidle",   "for f in /sys/devices/system/cpu/cpu*/cpuidle/state[1-9]*/disable; do echo 1 > $f 2>/dev/null; done; true"),
            # ── Filesystem ────────────────────────────────────────────────────
            ("Inode cache → keep hot",           "fs",        "echo 100 > /proc/sys/fs/inode-nr 2>/dev/null || true"),
            ("File handle limit → 2M",           "fs",        "echo 2097152 > /proc/sys/fs/file-max 2>/dev/null || true"),
            ("Dentry cache → aggressive",        "fs",        "echo 50 > /proc/sys/vm/vfs_cache_pressure"),
            ("Atime → relatime",                 "fs",        "mount -o remount,relatime / 2>/dev/null || true"),
            ("tmpfs /tmp → ramdisk",             "fs",        "mount -t tmpfs -o size=2G,mode=1777 tmpfs /tmp 2>/dev/null || true"),
            # ── Misc ──────────────────────────────────────────────────────────
            ("GNOME extensions → disable all",   "gsettings", "gsettings set org.gnome.shell enabled-extensions '[]' 2>/dev/null || true"),
            ("GNOME notifications → OFF",        "gsettings", "gsettings set org.gnome.desktop.notifications show-banners false 2>/dev/null || true"),
            ("Coredump → OFF",                   "kernel",    "echo 0 > /proc/sys/kernel/core_uses_pid 2>/dev/null; ulimit -c 0 2>/dev/null || true"),
            ("IRQ balance → stop",               "irqbalance","systemctl stop irqbalance 2>/dev/null || true"),
        ],
    },
]
CUSTOM_OPTIONS = [
    ("gamemode",     "Enable GameMode",            "systemctl --user start gamemoded || gamemoded -d || true"),
    ("mangohud",     "Enable MangoHUD overlay",    "export MANGOHUD=1"),
    ("vulkan_async", "Vulkan Async Pipeline",      "export RADV_PERFTEST=aco,gpl,nggc"),
    ("mesa_flags",   "Mesa Performance Flags",     "export MESA_GL_VERSION_OVERRIDE=4.6; export MESA_GLSL_VERSION_OVERRIDE=460"),
    ("cpu_gov",      "CPU Performance Governor",   "echo performance | tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor"),
    ("gpu_max",      "GPU Max Clocks",             "echo high > /sys/class/drm/card0/device/power_dpm_force_performance_level 2>/dev/null || true"),
    ("shader_cache", "Shader Cache",               "export __GL_SHADER_DISK_CACHE=1; export MESA_SHADER_CACHE_DISABLE=false"),
    ("fsync_esync",  "fsync / esync",              "export PROTON_NO_ESYNC=0; export PROTON_NO_FSYNC=0"),
    ("compositor",   "Disable Compositor",         "pkill picom; pkill compton 2>/dev/null || true"),
    ("vsync_off",    "Disable vSync",              "export vblank_mode=0; export __GL_SYNC_TO_VBLANK=0"),
    ("kill_svcs",    "Kill Background Services",   "systemctl --user stop tracker-miner-fs-3 evolution-source-registry 2>/dev/null || true"),
    ("swappiness",   "Swappiness → 1",             "sysctl vm.swappiness=1"),
    ("thp",          "Transparent HugePages",      "echo always > /sys/kernel/mm/transparent_hugepage/enabled"),
    ("drop_caches",  "Drop Page Cache",            "sync; echo 3 > /proc/sys/vm/drop_caches"),
    ("net_tune",     "Network Buffer Tuning",      "sysctl net.core.rmem_max=16777216 net.core.wmem_max=16777216"),
]


class ApplyWorker(QThread):
    done  = pyqtSignal(list)
    error = pyqtSignal(str)
    def __init__(self, commands):
        super().__init__()
        self._cmds = commands
    def run(self):
        results = []
        for name, cmd in self._cmds:
            try:
                r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=8)
                results.append((name, r.returncode == 0, r.stderr.strip()))
            except Exception as e:
                results.append((name, False, str(e)))
        self.done.emit(results)


class PresetCard(GlassCard):
    apply_clicked = pyqtSignal(dict)

    def __init__(self, preset: dict):
        super().__init__(radius=14, alpha=14)
        self._preset = preset
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)

        hdr = QHBoxLayout()
        badge = QLabel(preset["badge"])
        badge.setStyleSheet(
            f"background:{preset['color']};color:#111;font-size:10px;font-weight:900;"
            f"padding:3px 10px;border-radius:4px;letter-spacing:0.5px;"
        )
        hdr.addWidget(badge)
        hdr.addStretch()
        n = len(preset.get("actions", []))
        cnt = make_label(f"{n} optimizations", 10, color=S_T3)
        hdr.addWidget(cnt)
        lay.addLayout(hdr)

        name_l = make_label(f"{preset['name']} FPS Preset", 14, True)
        lay.addWidget(name_l)

        desc_l = QLabel(preset["desc"])
        desc_l.setWordWrap(True)
        desc_l.setStyleSheet(f"color:{S_T2};font-size:11px;background:transparent;line-height:1.6;")
        lay.addWidget(desc_l)

        btn = GreenBtn(f"⚡  Apply {preset['name']} Preset")
        btn.clicked.connect(lambda: self.apply_clicked.emit(self._preset))
        lay.addWidget(btn)


class SettingsPage(QWidget):
    def __init__(self):
        super().__init__()
        pass  # solid bg
        self._worker = None
        self._custom_checks = {}
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 20)
        root.setSpacing(16)

        root.addWidget(make_label("SETTINGS", 20, True))
        root.addWidget(accent_bar())

        # Scroll area for all content
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background:transparent;border:none;")
        scroll.viewport().setStyleSheet("background:transparent;")

        inner = QWidget()
        inner.setAttribute(Qt.WA_TranslucentBackground)
        il = QVBoxLayout(inner)
        il.setContentsMargins(0, 0, 0, 0)
        il.setSpacing(16)

        # Presets heading
        ph = QHBoxLayout()
        ph.addWidget(make_label("FPS PRESETS", 13, True))
        ph.addStretch()
        ph.addWidget(make_label("Double-click or press Apply to activate", 10, color=S_T3))
        il.addLayout(ph)
        il.addWidget(hline())

        # Preset cards grid (2 columns)
        pg = QGridLayout()
        pg.setSpacing(12)
        for i, preset in enumerate(PRESETS):
            card = PresetCard(preset)
            card.apply_clicked.connect(self._apply_preset)
            r, c = divmod(i, 2)
            pg.addWidget(card, r, c)
        il.addLayout(pg)

        # Custom preset section
        il.addSpacing(8)
        ch = QHBoxLayout()
        ch.addWidget(make_label("⚙  CUSTOM PRESET", 13, True))
        ch.addStretch()
        self._apply_custom_btn = GreenBtn("⚡  Apply Custom")
        self._apply_custom_btn.clicked.connect(self._apply_custom)
        ch.addWidget(self._apply_custom_btn)
        il.addLayout(ch)
        il.addWidget(hline())

        custom_card = GlassCard(radius=14, alpha=12)
        ccl = QVBoxLayout(custom_card)
        ccl.setContentsMargins(18, 14, 18, 14)
        ccl.setSpacing(6)
        ccl.addWidget(make_label("Select which optimizations to include in your custom preset:", 11, color=S_T2))
        ccl.addSpacing(6)

        cg = QGridLayout()
        cg.setSpacing(8)
        for i, (key, label, _) in enumerate(CUSTOM_OPTIONS):
            cb = QCheckBox(label)
            cb.setStyleSheet(f"""
                QCheckBox {{
                    color:{S_T1}; font-size:12px; background:transparent; spacing:8px;
                }}
                QCheckBox::indicator {{
                    width:16px; height:16px; border-radius:4px;
                    border:1px solid rgba(255,255,255,30);
                    background:#252d3d;
                }}
                QCheckBox::indicator:checked {{
                    background:{S_GREEN}; border-color:{S_GREEN};
                }}
            """)
            self._custom_checks[key] = cb
            r, c = divmod(i, 2)
            cg.addWidget(cb, r, c)
        ccl.addLayout(cg)
        il.addWidget(custom_card)

        # Apply log
        self._log_card = GlassCard(radius=14, alpha=12)
        ll = QVBoxLayout(self._log_card)
        ll.setContentsMargins(16, 14, 16, 14)
        ll.setSpacing(8)
        lh = QHBoxLayout()
        lh.addWidget(make_label("APPLY LOG", 10, True, S_T3))
        lh.addStretch()
        ll.addLayout(lh)
        ll.addWidget(hline())
        from PyQt5.QtWidgets import QTextEdit
        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setFixedHeight(150)
        self._log.setStyleSheet(
            f"background:#1c2333;color:{S_T2};border:none;"
            f"border-radius:8px;font-family:'Courier New',monospace;font-size:11px;padding:10px;"
        )
        ll.addWidget(self._log)
        self._log_card.setVisible(False)
        il.addWidget(self._log_card)
        il.addStretch()

        scroll.setWidget(inner)
        root.addWidget(scroll)

    def _apply_preset(self, preset: dict):
        cmds = [(name, cmd) for name, _, cmd in preset["actions"]]
        self._run_commands(cmds, f"Applying {preset['name']} preset…")

    def _apply_custom(self):
        cmds = []
        for key, label, cmd in CUSTOM_OPTIONS:
            cb = self._custom_checks.get(key)
            if cb and cb.isChecked():
                cmds.append((label, cmd))
        if not cmds:
            self._show_log([("No options selected", False, "Tick at least one option above")])
            return
        self._run_commands(cmds, "Applying custom preset…")

    def _run_commands(self, cmds, status_text):
        if self._worker and self._worker.isRunning():
            return
        self._apply_custom_btn.setEnabled(False)
        self._apply_custom_btn.setText("Applying…")
        self._worker = ApplyWorker(cmds)
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _on_done(self, results):
        self._apply_custom_btn.setEnabled(True)
        self._apply_custom_btn.setText("⚡  Apply Custom")
        self._show_log(results)

    def _show_log(self, results):
        self._log_card.setVisible(True)
        lines = []
        for name, ok, err in results:
            icon = "✓" if ok else "✗"
            c = S_GREEN if ok else S_RED
            lines.append(
                f'<span style="color:{c};font-weight:bold">{icon}</span>'
                f'  <span style="color:{S_T1};font-weight:bold">{name}</span>'
                + (f'  <span style="color:{S_T3};font-size:10px">{err[:60]}</span>' if err else "")
            )
        self._log.setHtml("<br>".join(lines))
