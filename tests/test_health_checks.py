import unittest
from unittest.mock import patch

import health_checks


class PackageIntegrityTests(unittest.TestCase):
    def test_parses_package_file_warnings(self):
        result = health_checks._integrity_warnings(
            "warning: steam: /usr/bin/steam (Size mismatch)\n"
            "warning: steam: /usr/bin/steam (SHA256 checksum mismatch)\n"
            "warning: mangohud: /usr/bin/mangohud (Modification time mismatch)\n"
        )
        self.assertEqual(len(result["steam"]), 2)
        self.assertEqual(len(result["mangohud"]), 1)

    def test_gaming_scan_uses_qkk_and_lists_affected_packages(self):
        with patch.object(health_checks.shutil, "which", return_value="/usr/bin/pacman"), \
             patch.object(health_checks, "run", side_effect=[
                 (0, "steam\nmangohud\n"),
                 (1, "warning: steam: /usr/bin/steam (SHA256 checksum mismatch)\n"),
                 (0, "mangohud: 12 total files, 0 altered files"),
             ]) as run:
            result = health_checks.scan_integrity(False)
        self.assertEqual(result["packages"], ["steam"])
        self.assertEqual(result["checked"], ["steam", "mangohud"])
        self.assertIn("SHA256 checksum mismatch", result["details"])
        self.assertEqual(run.call_args_list[1].args[0], ["pacman", "-Qkk", "steam"])

    def test_full_scan_uses_qkk_for_all_packages(self):
        with patch.object(health_checks.shutil, "which", return_value="/usr/bin/pacman"), \
             patch.object(health_checks, "run", side_effect=[
                 (1, "warning: example: /usr/bin/example (Size mismatch)\n"),
                 (0, "example\n"),
             ]) as run:
            result = health_checks.scan_integrity(True)
        self.assertEqual(run.call_args_list[0].args[0], ["pacman", "-Qkk"])
        self.assertEqual(result["packages"], ["example"])
        self.assertFalse(result["ok"])


if __name__ == "__main__":
    unittest.main()
