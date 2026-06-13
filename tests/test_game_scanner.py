"""Unit tests for game_scanner.py"""
import json
import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import game_scanner as gs


# ── Game dataclass ────────────────────────────────────────────────────────────

class TestGameSizeStr:
    def test_zero_bytes(self):
        g = gs.Game(name="Test", app_id="t1", source="steam", size_bytes=0)
        assert g.size_str == "—"

    def test_negative_bytes(self):
        g = gs.Game(name="Test", app_id="t1", source="steam", size_bytes=-100)
        assert g.size_str == "—"

    def test_bytes_range(self):
        g = gs.Game(name="Test", app_id="t1", source="steam", size_bytes=512)
        assert "B" in g.size_str

    def test_kilobytes(self):
        g = gs.Game(name="Test", app_id="t1", source="steam", size_bytes=2048)
        assert "KB" in g.size_str

    def test_megabytes(self):
        g = gs.Game(name="Test", app_id="t1", source="steam", size_bytes=5_000_000)
        assert "MB" in g.size_str

    def test_gigabytes(self):
        g = gs.Game(name="Test", app_id="t1", source="steam", size_bytes=5_000_000_000)
        assert "GB" in g.size_str

    def test_terabytes(self):
        g = gs.Game(name="Test", app_id="t1", source="steam", size_bytes=2_000_000_000_000)
        assert "TB" in g.size_str

    def test_exact_1024(self):
        g = gs.Game(name="Test", app_id="t1", source="steam", size_bytes=1024)
        assert "KB" in g.size_str

    def test_large_terabyte(self):
        g = gs.Game(name="Test", app_id="t1", source="steam",
                    size_bytes=10_000_000_000_000_000)
        assert "TB" in g.size_str


class TestGameDefaults:
    def test_defaults(self):
        g = gs.Game(name="Minecraft", app_id="mc1", source="steam")
        assert g.install_path == ""
        assert g.size_bytes == 0
        assert g.icon == ""
        assert g.exe == ""
        assert g.launch_cmd == ""
        assert g.favourite is False

    def test_custom_fields(self):
        g = gs.Game(name="MC", app_id="mc", source="heroic",
                    install_path="/opt/mc", size_bytes=1024,
                    launch_cmd="mc --run", favourite=True)
        assert g.install_path == "/opt/mc"
        assert g.size_bytes == 1024
        assert g.launch_cmd == "mc --run"
        assert g.favourite is True


# ── VDF / ACF parsing ─────────────────────────────────────────────────────────

class TestParseVdfValue:
    def test_normal_line(self):
        assert gs._parse_vdf_value('"path"  "/mnt/games"') == "/mnt/games"

    def test_empty_line(self):
        assert gs._parse_vdf_value("") == ""

    def test_no_quotes(self):
        assert gs._parse_vdf_value("plain text") == ""

    def test_single_pair(self):
        assert gs._parse_vdf_value('"key" "value"') == "value"


class TestParseAcf:
    def test_valid_acf(self):
        content = '''"AppState"
{
\t"appid"\t\t"730"
\t"name"\t\t"Counter-Strike 2"
\t"installdir"\t\t"Counter-Strike Global Offensive"
\t"SizeOnDisk"\t\t"28000000"
}'''
        with tempfile.NamedTemporaryFile(mode="w", suffix=".acf", delete=False) as f:
            f.write(content)
            f.flush()
            data = gs._parse_acf(f.name)
        os.unlink(f.name)
        assert data["appid"] == "730"
        assert data["name"] == "Counter-Strike 2"
        assert data["installdir"] == "Counter-Strike Global Offensive"

    def test_missing_file(self):
        assert gs._parse_acf("/nonexistent/path.acf") == {}

    def test_empty_file(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".acf", delete=False) as f:
            f.write("")
            f.flush()
            data = gs._parse_acf(f.name)
        os.unlink(f.name)
        assert data == {}

    def test_malformed_lines(self):
        content = '''header line
{ bracket line
"only_key"
"key_with_three_quotes" "val"
}'''
        with tempfile.NamedTemporaryFile(mode="w", suffix=".acf", delete=False) as f:
            f.write(content)
            f.flush()
            data = gs._parse_acf(f.name)
        os.unlink(f.name)
        assert data.get("key_with_three_quotes") == "val"


# ── Directory size ────────────────────────────────────────────────────────────

class TestDirSize:
    def test_empty_dir(self):
        with tempfile.TemporaryDirectory() as d:
            assert gs._dir_size(d) == 0

    def test_dir_with_files(self):
        with tempfile.TemporaryDirectory() as d:
            for i in range(3):
                with open(os.path.join(d, f"file{i}.txt"), "w") as f:
                    f.write("x" * 100)
            size = gs._dir_size(d)
            assert size >= 300

    def test_nested_dirs(self):
        with tempfile.TemporaryDirectory() as d:
            sub = os.path.join(d, "sub")
            os.makedirs(sub)
            with open(os.path.join(sub, "nested.txt"), "w") as f:
                f.write("y" * 200)
            size = gs._dir_size(d)
            assert size >= 200

    def test_nonexistent_dir(self):
        assert gs._dir_size("/nonexistent/path/abc") == 0


# ── Favourites persistence ───────────────────────────────────────────────────

class TestFavourites:
    def test_save_and_load(self, tmp_path, monkeypatch):
        fav_path = str(tmp_path / "favourites.json")
        monkeypatch.setattr(gs, "FAV_PATH", fav_path)

        favs = {"steam_730", "lutris_minecraft"}
        gs.save_favourites(favs)

        loaded = gs.load_favourites()
        assert loaded == favs

    def test_load_empty(self, tmp_path, monkeypatch):
        fav_path = str(tmp_path / "nonexistent" / "favourites.json")
        monkeypatch.setattr(gs, "FAV_PATH", fav_path)
        assert gs.load_favourites() == set()

    def test_toggle_favourite_on(self, tmp_path, monkeypatch):
        fav_path = str(tmp_path / "favourites.json")
        monkeypatch.setattr(gs, "FAV_PATH", fav_path)

        g = gs.Game(name="Test", app_id="test_1", source="steam", favourite=False)
        result = gs.toggle_favourite(g)
        assert result is True
        assert g.favourite is True
        assert "test_1" in gs.load_favourites()

    def test_toggle_favourite_off(self, tmp_path, monkeypatch):
        fav_path = str(tmp_path / "favourites.json")
        monkeypatch.setattr(gs, "FAV_PATH", fav_path)

        gs.save_favourites({"test_1"})
        g = gs.Game(name="Test", app_id="test_1", source="steam", favourite=True)
        result = gs.toggle_favourite(g)
        assert result is False
        assert g.favourite is False
        assert "test_1" not in gs.load_favourites()

    def test_save_preserves_existing(self, tmp_path, monkeypatch):
        fav_path = str(tmp_path / "favourites.json")
        monkeypatch.setattr(gs, "FAV_PATH", fav_path)

        gs.save_favourites({"a", "b", "c"})
        loaded = gs.load_favourites()
        assert loaded == {"a", "b", "c"}


# ── scan_all dedup and sort ──────────────────────────────────────────────────

class TestScanAll:
    def test_dedup_by_name(self, monkeypatch):
        games = [
            gs.Game(name="Minecraft", app_id="steam_1", source="steam"),
            gs.Game(name="Minecraft", app_id="lutris_mc", source="lutris"),
            gs.Game(name="Terraria", app_id="steam_2", source="steam"),
        ]
        monkeypatch.setattr(gs, "scan_steam", lambda: games[:2])
        monkeypatch.setattr(gs, "scan_lutris", lambda: [games[2]])
        monkeypatch.setattr(gs, "scan_heroic", lambda: [])
        monkeypatch.setattr(gs, "scan_flatpak", lambda: [])
        monkeypatch.setattr(gs, "load_favourites", lambda: set())

        result = gs.scan_all()
        names = [g.name for g in result]
        assert names.count("Minecraft") == 1
        assert "Terraria" in names

    def test_sorted_alphabetically(self, monkeypatch):
        games = [
            gs.Game(name="Zelda", app_id="z1", source="steam"),
            gs.Game(name="Apex", app_id="a1", source="steam"),
            gs.Game(name="Mario", app_id="m1", source="steam"),
        ]
        monkeypatch.setattr(gs, "scan_steam", lambda: games)
        monkeypatch.setattr(gs, "scan_lutris", lambda: [])
        monkeypatch.setattr(gs, "scan_heroic", lambda: [])
        monkeypatch.setattr(gs, "scan_flatpak", lambda: [])
        monkeypatch.setattr(gs, "load_favourites", lambda: set())

        result = gs.scan_all()
        names = [g.name for g in result]
        assert names == ["Apex", "Mario", "Zelda"]

    def test_favourites_applied(self, monkeypatch):
        games = [
            gs.Game(name="MC", app_id="steam_mc", source="steam"),
        ]
        monkeypatch.setattr(gs, "scan_steam", lambda: games)
        monkeypatch.setattr(gs, "scan_lutris", lambda: [])
        monkeypatch.setattr(gs, "scan_heroic", lambda: [])
        monkeypatch.setattr(gs, "scan_flatpak", lambda: [])
        monkeypatch.setattr(gs, "load_favourites", lambda: {"steam_mc"})

        result = gs.scan_all()
        assert result[0].favourite is True

    def test_empty_scanners(self, monkeypatch):
        monkeypatch.setattr(gs, "scan_steam", lambda: [])
        monkeypatch.setattr(gs, "scan_lutris", lambda: [])
        monkeypatch.setattr(gs, "scan_heroic", lambda: [])
        monkeypatch.setattr(gs, "scan_flatpak", lambda: [])
        monkeypatch.setattr(gs, "load_favourites", lambda: set())

        result = gs.scan_all()
        assert result == []


# ── launcher_status ──────────────────────────────────────────────────────────

class TestLauncherStatus:
    def test_returns_all_keys(self, monkeypatch):
        monkeypatch.setattr(gs, "_steam_installed", lambda: True)
        monkeypatch.setattr(gs, "_lutris_installed", lambda: False)
        monkeypatch.setattr(gs, "_heroic_installed", lambda: False)
        monkeypatch.setattr(gs, "_flatpak_installed", lambda: True)

        status = gs.launcher_status()
        assert status["steam"] is True
        assert status["lutris"] is False
        assert status["heroic"] is False
        assert status["flatpak"] is True


# ── launch_game ──────────────────────────────────────────────────────────────

class TestLaunchGame:
    def test_no_crash_without_cmd(self):
        g = gs.Game(name="Test", app_id="t1", source="steam", launch_cmd="")
        gs.launch_game(g)  # should not raise

    def test_launch_with_cmd(self, monkeypatch):
        import subprocess
        calls = []
        monkeypatch.setattr(subprocess, "Popen",
                            lambda cmd, shell=False: calls.append(cmd))
        g = gs.Game(name="Test", app_id="t1", source="steam",
                    launch_cmd="echo hello")
        gs.launch_game(g)
        assert calls == ["echo hello"]


# ── Steam art URL helpers (from launcher.py but importable) ───────────────────

class TestSteamScanHelpers:
    def test_steam_roots_defined(self):
        assert len(gs.STEAM_ROOTS) > 0

    def test_lutris_db_paths_defined(self):
        assert len(gs.LUTRIS_DB_PATHS) > 0

    def test_heroic_config_paths_defined(self):
        assert len(gs.HEROIC_CONFIG_PATHS) > 0
