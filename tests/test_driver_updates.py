import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import driver_updates


class DriverUpdateTests(unittest.TestCase):
    def test_parses_checkupdates_output(self):
        result = driver_updates._parse_updates(
            "nvidia-utils 590.10-1 -> 590.12-1\nmesa 25.0-1 -> 25.1-1\n"
        )
        self.assertEqual(result["nvidia-utils"], "590.10-1 → 590.12-1")
        self.assertEqual(result["mesa"], "25.0-1 → 25.1-1")

    def test_reports_current_only_after_fresh_package_check(self):
        gpu = {
            "vendor": "NVIDIA", "name": "NVIDIA GPU", "pci_id": "0000:01:00.0",
            "kernel_driver": "nvidia",
        }
        installed = {"nvidia-utils": "590.10-1"}
        with patch.object(driver_updates, "detect_gpus", return_value=[gpu]), \
             patch.object(driver_updates, "installed_packages", return_value=installed), \
             patch.object(driver_updates, "pending_updates", return_value={
                 "updates": {}, "source": "checkupdates", "fresh": True, "error": ""
             }):
            result = driver_updates.check_driver_updates()
            self.assertEqual(result["devices"][0]["status"], "current")
        with patch.object(driver_updates, "detect_gpus", return_value=[gpu]), \
             patch.object(driver_updates, "installed_packages", return_value=installed), \
             patch.object(driver_updates, "pending_updates", return_value={
                 "updates": {}, "source": "pacman sync database", "fresh": False, "error": "stale"
             }):
            result = driver_updates.check_driver_updates()
            self.assertEqual(result["devices"][0]["status"], "unknown")

    def test_reports_matching_vendor_package_update(self):
        gpu = {
            "vendor": "AMD", "name": "AMD GPU", "pci_id": "0000:03:00.0",
            "kernel_driver": "amdgpu",
        }
        with patch.object(driver_updates, "detect_gpus", return_value=[gpu]), \
             patch.object(driver_updates, "installed_packages", return_value={"mesa": "25.0-1"}), \
             patch.object(driver_updates, "pending_updates", return_value={
                 "updates": {"mesa": "25.0-1 → 25.1-1"}, "source": "checkupdates",
                 "fresh": True, "error": ""
             }):
            result = driver_updates.check_driver_updates()
            self.assertEqual(result["devices"][0]["status"], "update")
            self.assertIn("mesa", result["devices"][0]["updates"])

    def test_amd_kernel_package_updates_are_included(self):
        gpu = {
            "vendor": "AMD", "name": "AMD GPU", "pci_id": "0000:03:00.0",
            "kernel_driver": "amdgpu",
        }
        installed = {"mesa": "25.0-1", "linux-cachyos": "6.15.1-1"}
        with patch.object(driver_updates, "detect_gpus", return_value=[gpu]), \\
             patch.object(driver_updates, "installed_packages", return_value=installed), \\
             patch.object(driver_updates, "pending_updates", return_value={
                 "updates": {"linux-cachyos": "6.15.1-1 → 6.15.2-1"},
                 "source": "checkupdates", "fresh": True, "error": ""
             }):
            result = driver_updates.check_driver_updates()
            self.assertEqual(result["devices"][0]["status"], "update")
            self.assertIn("linux-cachyos", result["devices"][0]["updates"])

    def test_does_not_mark_an_unexpected_bound_driver_as_current(self):
        gpu = {
            "vendor": "NVIDIA", "name": "NVIDIA GPU", "pci_id": "0000:01:00.0",
            "kernel_driver": "nouveau",
        }
        with patch.object(driver_updates, "detect_gpus", return_value=[gpu]), patch.object(driver_updates, "installed_packages", return_value={"nvidia-utils": "590.10-1"}), patch.object(driver_updates, "pending_updates", return_value={"updates": {}, "source": "checkupdates", "fresh": True, "error": ""}):
            result = driver_updates.check_driver_updates()
            self.assertEqual(result["devices"][0]["status"], "unknown")

    def test_detects_nvidia_and_amd_from_pci_sysfs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            nvidia = root / "0000:01:00.0"
            amd = root / "0000:03:00.0"
            for path, vendor in ((nvidia, "0x10de"), (amd, "0x1002")):
                path.mkdir()
                (path / "vendor").write_text(vendor)
                (path / "class").write_text("0x030000")
            drivers = root / "drivers"
            (drivers / "nvidia").mkdir(parents=True)
            (drivers / "amdgpu").mkdir()
            (nvidia / "driver").symlink_to(drivers / "nvidia", target_is_directory=True)
            (amd / "driver").symlink_to(drivers / "amdgpu", target_is_directory=True)
            detected = driver_updates.detect_gpus(root)
            self.assertEqual({item["vendor"] for item in detected}, {"NVIDIA", "AMD"})
            self.assertEqual({item["kernel_driver"] for item in detected}, {"nvidia", "amdgpu"})


if __name__ == "__main__":
    unittest.main()
