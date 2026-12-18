import tempfile
import unittest
from pathlib import Path

import driver_updates


class DriverUpdateTests(unittest.TestCase):
    def test_parses_checkupdates_output(self):
        result = driver_updates._parse_updates(
            "nvidia-utils 590.10-1 -> 590.12-1\nmesa 25.0-1 -> 25.1-1\n"
        )
        self.assertEqual(result["nvidia-utils"], "590.10-1 → 590.12-1")
        self.assertEqual(result["mesa"], "25.0-1 → 25.1-1")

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
