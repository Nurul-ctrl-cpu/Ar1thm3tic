"""
game_scanner.py — detects installed games from all launchers.
Works on the user's real machine.
"""
import os, glob, json, subprocess, sqlite3
from dataclasses import dataclass, field
from typing import List, Optional

HOME = os.path.expanduser("~")

@dataclass
class Game:
    name: str
    app_id: str
    source: str          # steam | lutris | heroic | flatpak | filesystem
    install_path: str = ""
    size_bytes: int = 0
    icon: str = ""
    exe: str = ""
    launch_cmd: str = ""
    favourite: bool = False

    @property
    def size_str(self) -> str:
        b = self.size_bytes
        if b <= 0: return "—"
        for unit in ("B","KB","MB","GB","TB"):
            if b < 1024: return f"{b:.1f} {unit}"
            b /= 1024
        return f"{b:.1f} TB"


# ── Steam ─────────────────────────────────────────────────────────────────────

STEAM_ROOTS = [
    f"{HOME}/.steam/steam",
    f"{HOME}/.local/share/Steam",
    f"{HOME}/.var/app/com.valvesoftware.Steam/data/Steam",
    "/usr/share/steam",
]

def _steam_installed() -> bool:
    for r in STEAM_ROOTS:
        if os.path.isdir(r): return True
    return bool(subprocess.run(["which","steam"], capture_output=True).returncode == 0)

def _parse_vdf_value(line: str) -> str:
    parts = line.strip().split('"')
    return parts[-2] if len(parts) >= 2 else ""

def _parse_acf(path: str) -> dict:
    """Parse a Steam .acf manifest into a dict."""
    data = {}
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if line.startswith('"') and line.count('"') == 4:
                    parts = line.split('"')
                    if len(parts) >= 4:
                        data[parts[1].lower()] = parts[3]
    except Exception:
        pass
    return data

def _dir_size(path: str) -> int:
    total = 0
    try:
        for entry in os.scandir(path):
            try:
                if entry.is_file(follow_symlinks=False):
                    total += entry.stat().st_size
                elif entry.is_dir(follow_symlinks=False):
                    total += _dir_size(entry.path)
            except Exception:
                pass
    except Exception:
        pass
    return total

def scan_steam() -> List[Game]:
    if not _steam_installed():
        return []
    games = []
    roots = [r for r in STEAM_ROOTS if os.path.isdir(r)]
    # Also parse libraryfolders.vdf for extra library locations
    for root in roots:
        steamapps_dirs = [f"{root}/steamapps"]
        lf = f"{root}/steamapps/libraryfolders.vdf"
        if os.path.exists(lf):
            try:
                with open(lf) as f:
                    for line in f:
                        if '"path"' in line.lower():
                            p = _parse_vdf_value(line)
                            if p and os.path.isdir(p):
                                steamapps_dirs.append(f"{p}/steamapps")
            except Exception:
                pass
        for sdir in steamapps_dirs:
            for acf in glob.glob(f"{sdir}/appmanifest_*.acf"):
                data = _parse_acf(acf)
                name = data.get("name","")
                appid = data.get("appid","")
                install_dir = data.get("installdir","")
                if not name or not appid:
                    continue
                full_path = f"{sdir}/common/{install_dir}" if install_dir else ""
                size = int(data.get("sizeondisk","0") or "0")
                if size <= 0 and full_path and os.path.isdir(full_path):
                    size = _dir_size(full_path)
                games.append(Game(
                    name=name, app_id=f"steam_{appid}",
                    source="steam", install_path=full_path,
                    size_bytes=size,
                    launch_cmd=f"steam steam://rungameid/{appid}",
                ))
    return games


# ── Lutris ────────────────────────────────────────────────────────────────────

LUTRIS_DB_PATHS = [
    f"{HOME}/.local/share/lutris/pga.db",
    f"{HOME}/.var/app/net.lutris.Lutris/data/lutris/pga.db",
]

def _lutris_installed() -> bool:
    return subprocess.run(["which","lutris"], capture_output=True).returncode == 0 or \
           any(os.path.exists(p) for p in LUTRIS_DB_PATHS)

def scan_lutris() -> List[Game]:
    if not _lutris_installed():
        return []
    games = []
    for db_path in LUTRIS_DB_PATHS:
        if not os.path.exists(db_path):
            continue
        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.execute(
                "SELECT name, slug, runner, directory, playtime FROM games WHERE installed=1"
            )
            for row in cursor.fetchall():
                name, slug, runner, directory, playtime = row
                if not name: continue
                size = _dir_size(directory) if directory and os.path.isdir(directory) else 0
                games.append(Game(
                    name=name, app_id=f"lutris_{slug}",
                    source="lutris", install_path=directory or "",
                    size_bytes=size,
                    launch_cmd=f"lutris lutris:rungameid/{slug}",
                ))
            conn.close()
        except Exception:
            pass
    return games


# ── Heroic ─────────────────────────────────────────────────────────────────────

HEROIC_CONFIG_PATHS = [
    f"{HOME}/.config/heroic",
    f"{HOME}/.var/app/com.heroicgameslauncher.hgl/config/heroic",
]

def _heroic_installed() -> bool:
    return subprocess.run(["which","heroic"], capture_output=True).returncode == 0 or \
           any(os.path.isdir(p) for p in HEROIC_CONFIG_PATHS)

def scan_heroic() -> List[Game]:
    if not _heroic_installed():
        return []
    games = []
    for cfg_root in HEROIC_CONFIG_PATHS:
        if not os.path.isdir(cfg_root):
            continue
        # Epic (Legendary) games
        legendary = f"{cfg_root}/store/legendary/installed.json"
        if not os.path.exists(legendary):
            legendary = f"{cfg_root}/legendaryConfig/legendary/installed.json"
        if os.path.exists(legendary):
            try:
                with open(legendary) as f:
                    data = json.load(f)
                for app_name, info in data.items():
                    title = info.get("title", app_name)
                    install_path = info.get("install_path", "")
                    size = int(info.get("install_size", 0) or 0)
                    if size <= 0 and install_path and os.path.isdir(install_path):
                        size = _dir_size(install_path)
                    games.append(Game(
                        name=title, app_id=f"heroic_epic_{app_name}",
                        source="heroic", install_path=install_path,
                        size_bytes=size,
                        launch_cmd=f"xdg-open heroic://launch/legendary/{app_name}",
                    ))
            except Exception:
                pass
        # GOG games
        gog = f"{cfg_root}/store/gog/installed.json"
        if os.path.exists(gog):
            try:
                with open(gog) as f:
                    data = json.load(f)
                for app_id, info in data.items():
                    title = info.get("title", app_id)
                    install_path = info.get("install_path","")
                    size = int(info.get("install_size",0) or 0)
                    games.append(Game(
                        name=title, app_id=f"heroic_gog_{app_id}",
                        source="heroic", install_path=install_path,
                        size_bytes=size,
                        launch_cmd=f"xdg-open heroic://launch/gog/{app_id}",
                    ))
            except Exception:
                pass
    return games


# ── Flatpak ───────────────────────────────────────────────────────────────────

def _flatpak_installed() -> bool:
    return subprocess.run(["which","flatpak"], capture_output=True).returncode == 0

def scan_flatpak() -> List[Game]:
    if not _flatpak_installed():
        return []
    games = []
    try:
        r = subprocess.run(
            ["flatpak","list","--app","--columns=name,application,installation,version"],
            capture_output=True, text=True, timeout=10
        )
        for line in r.stdout.strip().splitlines():
            parts = line.split("\t")
            if len(parts) < 2: continue
            name, app_id = parts[0].strip(), parts[1].strip()
            install_path = f"/var/lib/flatpak/app/{app_id}" if "system" in line else \
                           f"{HOME}/.local/share/flatpak/app/{app_id}"
            size = _dir_size(install_path) if os.path.isdir(install_path) else 0
            games.append(Game(
                name=name, app_id=f"flatpak_{app_id}",
                source="flatpak", install_path=install_path,
                size_bytes=size,
                launch_cmd=f"flatpak run {app_id}",
            ))
    except Exception:
        pass
    return games


# ── Favourites persistence ────────────────────────────────────────────────────

FAV_PATH = os.path.expanduser("~/.config/ar1thm3tic/favourites.json")

def load_favourites() -> set:
    try:
        os.makedirs(os.path.dirname(FAV_PATH), exist_ok=True)
        with open(FAV_PATH) as f:
            return set(json.load(f))
    except Exception:
        return set()

def save_favourites(fav_ids: set):
    try:
        os.makedirs(os.path.dirname(FAV_PATH), exist_ok=True)
        with open(FAV_PATH, "w") as f:
            json.dump(list(fav_ids), f)
    except Exception:
        pass


# ── Master scan ───────────────────────────────────────────────────────────────

def scan_all() -> List[Game]:
    games = []
    games += scan_steam()
    games += scan_lutris()
    games += scan_heroic()
    games += scan_flatpak()
    # Deduplicate by name (keep first)
    seen = set()
    unique = []
    for g in games:
        if g.name not in seen:
            seen.add(g.name)
            unique.append(g)
    favs = load_favourites()
    for g in unique:
        g.favourite = g.app_id in favs
    unique.sort(key=lambda g: g.name.lower())
    return unique

def launcher_status() -> dict:
    """Returns dict of launcher -> (installed: bool, game_count: int)"""
    return {
        "steam":  _steam_installed(),
        "lutris": _lutris_installed(),
        "heroic": _heroic_installed(),
        "flatpak":_flatpak_installed(),
    }

def launch_game(game: Game):
    if game.launch_cmd:
        subprocess.Popen(game.launch_cmd, shell=True)

def toggle_favourite(game: Game) -> bool:
    favs = load_favourites()
    if game.app_id in favs:
        favs.discard(game.app_id)
        game.favourite = False
    else:
        favs.add(game.app_id)
        game.favourite = True
    save_favourites(favs)
    return game.favourite
