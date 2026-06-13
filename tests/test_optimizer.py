"""Unit tests for optimizer.py"""
import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import optimizer as opt


# ── Helper functions ─────────────────────────────────────────────────────────

class TestReadHelper:
    def test_read_existing_file(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            f.write("42")
            f.flush()
            assert opt._r(f.name) == "42"
        os.unlink(f.name)

    def test_read_strips_whitespace(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            f.write("  hello  \n")
            f.flush()
            assert opt._r(f.name) == "hello"
        os.unlink(f.name)

    def test_read_nonexistent(self):
        assert opt._r("/nonexistent/file/abc") is None

    def test_read_empty_file(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            f.write("")
            f.flush()
            assert opt._r(f.name) == ""
        os.unlink(f.name)


class TestWriteHelper:
    def test_write_to_writable_file(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            path = f.name
        result = opt._w(path, "hello")
        assert result is True
        assert opt._r(path) == "hello"
        os.unlink(path)

    def test_write_to_nonexistent_dir(self):
        result = opt._w("/nonexistent/dir/file.txt", "data")
        assert result is False

    def test_write_numeric_value(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            path = f.name
        opt._w(path, 42)
        assert opt._r(path) == "42"
        os.unlink(path)


class TestShellHelper:
    def test_successful_command(self):
        ok, out, err = opt._sh(["echo", "hello"])
        assert ok is True
        assert "hello" in out

    def test_failed_command(self):
        ok, out, err = opt._sh(["false"])
        assert ok is False

    def test_nonexistent_command(self):
        ok, out, err = opt._sh(["nonexistent_command_xyz"])
        assert ok is False

    def test_captures_stdout(self):
        ok, out, err = opt._sh(["echo", "test output"])
        assert out == "test output"


# ── JVM flags generation ────────────────────────────────────────────────────

class TestGenerateJvmFlags:
    def test_basic_structure(self):
        result = opt.generate_jvm_flags(16.0)
        assert "flags" in result
        assert "launch" in result
        assert "heap_gb" in result
        assert "explanation" in result

    def test_heap_16gb_ram(self):
        result = opt.generate_jvm_flags(16.0)
        assert result["heap_gb"] == 12  # 75% of 16 = 12

    def test_heap_minimum_2gb(self):
        result = opt.generate_jvm_flags(1.0)
        assert result["heap_gb"] == 2

    def test_heap_maximum_16gb(self):
        result = opt.generate_jvm_flags(64.0)
        assert result["heap_gb"] == 16

    def test_heap_8gb_ram(self):
        result = opt.generate_jvm_flags(8.0)
        assert result["heap_gb"] == 6  # 75% of 8 = 6

    def test_flags_contain_zgc(self):
        result = opt.generate_jvm_flags(8.0)
        assert "-XX:+UseZGC" in result["flags"]

    def test_flags_contain_generational(self):
        result = opt.generate_jvm_flags(8.0)
        assert "-XX:+ZGenerational" in result["flags"]

    def test_flags_contain_heap_settings(self):
        result = opt.generate_jvm_flags(8.0)
        heap = result["heap_gb"]
        assert f"-Xms{heap}G" in result["flags"]
        assert f"-Xmx{heap}G" in result["flags"]

    def test_flags_contain_pre_touch(self):
        result = opt.generate_jvm_flags(8.0)
        assert "-XX:+AlwaysPreTouch" in result["flags"]

    def test_flags_contain_disable_explicit_gc(self):
        result = opt.generate_jvm_flags(8.0)
        assert "-XX:+DisableExplicitGC" in result["flags"]

    def test_flags_contain_transparent_hugepages(self):
        result = opt.generate_jvm_flags(8.0)
        assert "-XX:+UseTransparentHugePages" in result["flags"]

    def test_launch_string_contains_java(self):
        result = opt.generate_jvm_flags(8.0)
        assert result["launch"].startswith("java")

    def test_launch_contains_jar(self):
        result = opt.generate_jvm_flags(8.0)
        assert "minecraft.jar" in result["launch"]

    def test_explanation_keys(self):
        result = opt.generate_jvm_flags(8.0)
        exp = result["explanation"]
        assert "heap" in exp
        assert "gc" in exp
        assert "hugepages" in exp
        assert "code_cache" in exp
        assert "nogc_calls" in exp

    def test_heap_4gb_ram(self):
        result = opt.generate_jvm_flags(4.0)
        assert result["heap_gb"] == 3  # 75% of 4 = 3

    def test_heap_32gb_ram(self):
        result = opt.generate_jvm_flags(32.0)
        assert result["heap_gb"] == 16  # capped at 16

    def test_flags_list_not_empty(self):
        result = opt.generate_jvm_flags(8.0)
        assert len(result["flags"]) > 10


# ── get_system_state ─────────────────────────────────────────────────────────

class TestGetSystemState:
    def test_returns_dict(self):
        state = opt.get_system_state()
        assert isinstance(state, dict)

    def test_expected_keys(self):
        state = opt.get_system_state()
        expected = {"swappiness", "thp", "vfs_pressure", "compaction",
                    "dirty_ratio", "io_sched", "cpu_governor",
                    "perf_paranoid", "numa_balance", "tcp_cc"}
        assert expected == set(state.keys())

    def test_values_are_strings(self):
        state = opt.get_system_state()
        for v in state.values():
            assert isinstance(v, str)


# ── Undo state management ───────────────────────────────────────────────────

class TestUndoState:
    def test_undo_starts_empty(self):
        opt.restore_all()
        assert opt._undo == {}

    def test_restore_all_clears_undo(self):
        opt._undo["test_key"] = "test_val"
        opt.restore_all()
        assert opt._undo == {}


# ── Apply functions (mocked file I/O) ────────────────────────────────────────

class TestApplySwappiness:
    def test_returns_tuple(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: "60")
        monkeypatch.setattr(opt, "_w", lambda p, v: True)
        result = opt.apply_swappiness()
        assert isinstance(result, tuple)
        assert len(result) == 4

    def test_success_path(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: "60")
        monkeypatch.setattr(opt, "_w", lambda p, v: True)
        status, name, detail, desc = opt.apply_swappiness()
        assert status == "✓"
        assert "Swappiness" in name
        assert "60" in detail and "1" in detail

    def test_failure_when_read_fails(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: None)
        monkeypatch.setattr(opt, "_w", lambda p, v: False)
        status, name, detail, desc = opt.apply_swappiness()
        assert status == "✗"

    def test_failure_when_write_fails(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: "60")
        monkeypatch.setattr(opt, "_w", lambda p, v: False)
        status, name, detail, desc = opt.apply_swappiness()
        assert status == "✗"


class TestRestoreSwappiness:
    def test_restore_with_saved(self, monkeypatch):
        writes = []
        monkeypatch.setattr(opt, "_w", lambda p, v: writes.append((p, v)))
        opt._undo["swappiness"] = "60"
        opt.restore_swappiness()
        assert ("swappiness" not in opt._undo)
        assert writes == [("/proc/sys/vm/swappiness", "60")]

    def test_restore_without_saved(self, monkeypatch):
        writes = []
        monkeypatch.setattr(opt, "_w", lambda p, v: writes.append((p, v)))
        opt._undo.pop("swappiness", None)
        opt.restore_swappiness()
        assert writes == []


class TestApplyThp:
    def test_success(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: "always [madvise] never")
        monkeypatch.setattr(opt, "_w", lambda p, v: True)
        status, name, detail, desc = opt.apply_thp()
        assert status == "✓"
        assert "madvise" in detail

    def test_failure(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: "always [madvise] never")
        monkeypatch.setattr(opt, "_w", lambda p, v: False)
        status, name, detail, desc = opt.apply_thp()
        assert status == "✗"


class TestApplyVfsCache:
    def test_success(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: "100")
        monkeypatch.setattr(opt, "_w", lambda p, v: True)
        status, name, detail, desc = opt.apply_vfs_cache()
        assert status == "✓"
        assert "100" in detail

    def test_failure(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: "100")
        monkeypatch.setattr(opt, "_w", lambda p, v: False)
        status, name, detail, desc = opt.apply_vfs_cache()
        assert status == "✗"


class TestApplyCompaction:
    def test_success(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: "20")
        monkeypatch.setattr(opt, "_w", lambda p, v: True)
        status, name, detail, desc = opt.apply_compaction()
        assert status == "✓"

    def test_failure(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: None)
        monkeypatch.setattr(opt, "_w", lambda p, v: False)
        status, name, detail, desc = opt.apply_compaction()
        assert status == "✗"


class TestApplyPageCluster:
    def test_success(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: "3")
        monkeypatch.setattr(opt, "_w", lambda p, v: True)
        status, name, detail, desc = opt.apply_page_cluster()
        assert status == "✓"

    def test_failure(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: "3")
        monkeypatch.setattr(opt, "_w", lambda p, v: False)
        status, name, detail, desc = opt.apply_page_cluster()
        assert status == "✗"


class TestApplyPerfEvents:
    def test_success(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: "2")
        monkeypatch.setattr(opt, "_w", lambda p, v: True)
        status, name, detail, desc = opt.apply_perf_events()
        assert status == "✓"

    def test_failure(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: "2")
        monkeypatch.setattr(opt, "_w", lambda p, v: False)
        status, name, detail, desc = opt.apply_perf_events()
        assert status == "ℹ"


class TestApplyNuma:
    def test_already_disabled(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: "0")
        status, name, detail, desc = opt.apply_numa()
        assert status == "ℹ"
        assert "already" in detail.lower()

    def test_success(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: "1")
        monkeypatch.setattr(opt, "_w", lambda p, v: True)
        status, name, detail, desc = opt.apply_numa()
        assert status == "✓"


class TestApplyDirtyPages:
    def test_success(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: "20")
        monkeypatch.setattr(opt, "_w", lambda p, v: True)
        status, name, detail, desc = opt.apply_dirty_pages()
        assert status == "✓"
        assert "4/4" in detail

    def test_failure(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: None)
        monkeypatch.setattr(opt, "_w", lambda p, v: False)
        status, name, detail, desc = opt.apply_dirty_pages()
        assert status == "✗"


class TestApplyNetwork:
    def test_success(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: "1000")
        monkeypatch.setattr(opt, "_w", lambda p, v: True)
        status, name, detail, desc = opt.apply_network()
        assert status == "✓"

    def test_failure(self, monkeypatch):
        monkeypatch.setattr(opt, "_r", lambda p: None)
        monkeypatch.setattr(opt, "_w", lambda p, v: False)
        status, name, detail, desc = opt.apply_network()
        assert status == "✗"


# ── run_all ──────────────────────────────────────────────────────────────────

class TestRunAll:
    def test_returns_list(self, monkeypatch):
        import glob as glob_mod
        monkeypatch.setattr(opt, "_r", lambda p: None)
        monkeypatch.setattr(opt, "_w", lambda p, v: False)
        monkeypatch.setattr(opt, "_sh", lambda cmd: (False, "", ""))
        monkeypatch.setattr(opt, "_find_game_procs", lambda: [])
        monkeypatch.setattr(glob_mod, "glob", lambda p: [])
        results = opt.run_all()
        assert isinstance(results, list)
        assert len(results) > 0

    def test_all_results_are_tuples(self, monkeypatch):
        import glob as glob_mod
        monkeypatch.setattr(opt, "_r", lambda p: None)
        monkeypatch.setattr(opt, "_w", lambda p, v: False)
        monkeypatch.setattr(opt, "_sh", lambda cmd: (False, "", ""))
        monkeypatch.setattr(opt, "_find_game_procs", lambda: [])
        monkeypatch.setattr(glob_mod, "glob", lambda p: [])
        results = opt.run_all()
        for r in results:
            assert isinstance(r, tuple)
            assert len(r) == 4


# ── _find_game_procs ─────────────────────────────────────────────────────────

class TestFindGameProcs:
    def test_returns_list(self):
        result = opt._find_game_procs()
        assert isinstance(result, list)

    def test_each_entry_is_tuple(self):
        result = opt._find_game_procs()
        for entry in result:
            assert isinstance(entry, tuple)
            assert len(entry) == 2


# ── Kill hogs ────────────────────────────────────────────────────────────────

class TestKillHogsTargets:
    def test_kill_targets_is_list(self):
        assert isinstance(opt._KILL_TARGETS, list)
        assert len(opt._KILL_TARGETS) > 0

    def test_targets_are_lowercase(self):
        for t in opt._KILL_TARGETS:
            assert t == t.lower()
