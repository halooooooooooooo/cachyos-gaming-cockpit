import csv
import tempfile
import unittest
from pathlib import Path

import performance


class MangoHudParserTests(unittest.TestCase):
    def test_parses_fps_frametime_and_sensor_columns(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "game.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["fps", "frametime", "gpu_load", "cpu_load", "gpu_temp", "vram"])
                for index in range(100):
                    writer.writerow([50 + index, 20 - index * 0.1, 95, 42, 70 + index * 0.01, 700 + index])
            result = performance.parse_mangohud_csv(path)
        self.assertIsNotNone(result)
        self.assertAlmostEqual(result["avg_fps"], 99.5)
        self.assertAlmostEqual(result["one_percent_low"], 50.0)
        self.assertAlmostEqual(result["avg_gpu_load"], 95.0)
        self.assertAlmostEqual(result["avg_cpu_load"], 42.0)
        self.assertAlmostEqual(result["max_gpu_temp"], 70.99)
        self.assertAlmostEqual(result["peak_vram_mb"], 799.0)

    def test_gpu_bottleneck_is_reported_as_a_pattern(self):
        result = performance.assess_bottleneck({
            "samples": 100,
            "avg_gpu_load": 96,
            "avg_cpu_load": 45,
            "peak_vram_mb": 4000,
        }, total_vram_mb=12000)
        self.assertEqual(result["kind"], "gpu")
        self.assertEqual(result["title"], "GPU-limited pattern")
        self.assertIn("Test lower resolution", result["detail"])

    def test_short_capture_is_inconclusive(self):
        result = performance.assess_bottleneck({"samples": 2, "avg_gpu_load": 99})
        self.assertEqual(result["kind"], "inconclusive")

    def test_extended_mangohud_metrics_are_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "extended.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["fps", "frametime", "gpu_load", "cpu_load", "gpu_temp", "cpu_temp", "gpu_power", "vram", "ram", "cpu_mhz", "gpu_core_clock", "gpu_mem_clock"])
                for index in range(100):
                    writer.writerow([60 + index, 16.7, 96, 40, 70, 65, 180, 5000, 12000, 4200, 2500, 10000])
            result = performance.parse_mangohud_csv(path)
        self.assertAlmostEqual(result["avg_gpu_power_w"], 180)
        self.assertAlmostEqual(result["avg_cpu_temp"], 65)
        self.assertAlmostEqual(result["avg_cpu_clock_mhz"], 4200)
        self.assertAlmostEqual(result["avg_gpu_clock_mhz"], 2500)
        self.assertAlmostEqual(result["avg_gpu_mem_clock_mhz"], 10000)
        self.assertAlmostEqual(result["zero_point_one_percent_low"], 60)

    def test_ingests_extended_metrics_into_local_database(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = performance.game_log_dir("123", folder)
            directory.mkdir(parents=True)
            path = directory / "capture.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["fps", "frametime", "gpu_power", "cpu_temp", "gpu_core_clock"])
                for _ in range(20):
                    writer.writerow([120, 8.3, 150, 60, 2400])
            self.assertEqual(performance.ingest_logs("123", "Example", folder), 1)
            rows = performance.list_sessions("123", data_dir=folder)
            self.assertEqual(len(rows), 1)
            self.assertAlmostEqual(rows[0]["avg_gpu_power_w"], 150)
            self.assertAlmostEqual(rows[0]["avg_cpu_temp"], 60)
            self.assertAlmostEqual(rows[0]["avg_gpu_clock_mhz"], 2400)

    def test_frametime_series_reads_real_samples_and_downsamples(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "capture.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["fps", "frametime"])
                for index in range(20):
                    writer.writerow([60, 10 + index])
            values = performance.frametime_series(path, max_points=5)
        self.assertEqual(len(values), 5)
        self.assertEqual(values[0], 10.0)
        self.assertEqual(values[-1], 29.0)

    def test_frametime_series_returns_empty_for_missing_capture(self):
        self.assertEqual(performance.frametime_series(None), [])

    def test_logging_config_is_per_game_and_never_uploads(self):
        with tempfile.TemporaryDirectory() as folder:
            config = performance.write_mangohud_config("12345", folder)
            text = config.read_text(encoding="utf-8")
            self.assertIn("autostart_log=1", text)
            self.assertIn("permit_upload=0", text)
            self.assertIn("output_folder=", text)
            # Keep the AppID in the per-title config name and output directory.
            self.assertEqual(config.name, "12345.conf")
            self.assertTrue((Path(folder) / "mangohud-logs" / "12345").is_dir())


if __name__ == "__main__":
    unittest.main()
