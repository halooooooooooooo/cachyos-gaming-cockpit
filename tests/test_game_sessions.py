import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import game_sessions


class SessionTrackingTests(unittest.TestCase):
    def test_only_installed_steam_appid_is_matched(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "proc"
            proc = root / "2345"
            proc.mkdir(parents=True)
            (proc / "comm").write_text("mygame.exe")
            (proc / "environ").write_bytes(b"SteamAppId=123\0PATH=/usr/bin\0")
            (proc / "cmdline").write_bytes(b"mygame.exe\0")
            game = SimpleNamespace(appid="123", name="Example Game", path=Path("/games/Example"))
            result = game_sessions.detect_running_game([game], root)
            self.assertIsNotNone(result)
            self.assertEqual(result["game"].appid, "123")
            self.assertEqual(result["pids"], [2345])

    def test_unknown_or_uninstalled_game_is_not_tracked(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "proc"
            proc = root / "2345"
            proc.mkdir(parents=True)
            (proc / "comm").write_text("steam")
            (proc / "environ").write_bytes(b"SteamAppId=999\0")
            (proc / "cmdline").write_bytes(b"steam\0")
            installed = SimpleNamespace(appid="123", name="Installed Game", path=Path("/games/Installed"))
            self.assertIsNone(game_sessions.detect_running_game([installed], root))

    def test_session_imports_mangohud_metrics_and_links_them_to_game(self):
        import csv
        from performance import game_log_dir

        with tempfile.TemporaryDirectory() as folder:
            game = SimpleNamespace(appid="321", name="Capture Test", path=Path("/games/Capture"))
            session_id, baseline = game_sessions.start_session(game, [200], folder, now=1000)
            log_dir = game_log_dir("321", folder)
            log_dir.mkdir(parents=True, exist_ok=True)
            capture = log_dir / "game.csv"
            with capture.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["fps", "frametime", "gpu_load", "cpu_load", "gpu_temp", "gpu_power", "vram", "ram"])
                for index in range(20):
                    writer.writerow([60 + index, 16.7, 95, 40, 70, 180, 5000, 12000])
            saved = game_sessions.finish_session(session_id, baseline, folder, now=1300)
            self.assertEqual(saved["duration_seconds"], 300)
            self.assertEqual(saved["capture_status"], "MangoHud metrics captured")
            self.assertAlmostEqual(saved["avg_fps"], 69.5)
            self.assertAlmostEqual(saved["one_percent_low"], 60)
            self.assertEqual(saved["samples"], 20)
            self.assertEqual(saved["capture_file"], str(capture))

    def test_session_persists_duration_and_explicit_missing_capture(self):
        with tempfile.TemporaryDirectory() as folder:
            game = SimpleNamespace(appid="123", name="Example", path=Path("/games/Example"))
            session_id, baseline = game_sessions.start_session(game, [100], folder, now=1000)
            self.assertEqual(game_sessions.update_session(session_id, [100, 101], folder, now=1120), 120)
            saved = game_sessions.finish_session(session_id, baseline, folder, now=1300)
            self.assertEqual(saved["duration_seconds"], 300)
            self.assertIn("MangoHud capture not found", saved["capture_status"])
            self.assertIsNone(saved["avg_fps"])
            rows = game_sessions.list_sessions(data_dir=folder)
            self.assertEqual(rows[0]["appid"], "123")


if __name__ == "__main__":
    unittest.main()
