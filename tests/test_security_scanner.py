import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import security_scanner


class ClamAVScannerTests(unittest.TestCase):
    def test_scan_command_is_recursive_and_non_destructive(self):
        with tempfile.TemporaryDirectory() as folder:
            command = security_scanner.scan_command(folder, binary="/usr/bin/clamscan")
        self.assertEqual(command[:4], ["/usr/bin/clamscan", "--recursive", "--verbose", "--stdout"])
        self.assertIn("--no-summary", command)
        self.assertNotIn("--remove", command)
        self.assertFalse(any(value.startswith("--move") or value.startswith("--copy") for value in command))

    def test_system_roots_are_blocked(self):
        with self.assertRaises(ValueError):
            security_scanner.scan_command("/", binary="/usr/bin/clamscan")

    def test_protected_pseudo_filesystem_children_are_blocked(self):
        with self.assertRaises(ValueError):
            security_scanner.scan_command("/proc/sys", binary="/usr/bin/clamscan")

    def test_missing_binary_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(security_scanner, "clamav_binary", return_value=None):
                with self.assertRaises(FileNotFoundError):
                    security_scanner.scan_command(folder)

    def test_definitions_are_detected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "daily.cld").write_text("signature database")
            self.assertTrue(security_scanner.definitions_available(root, root / "not-created"))
            empty = root / "empty"
            empty.mkdir()
            self.assertFalse(security_scanner.definitions_available(empty, root / "not-created"))

    def test_scan_streams_output_and_reports_detection(self):
        class FakeProcess:
            def __init__(self):
                self.stdout = io.StringIO(
                    "/home/user/clean.txt: OK\n"
                    "/home/user/suspicious.bin: Test.Signature FOUND\n"
                )
            def wait(self):
                return 1

        output = []
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(security_scanner, "clamav_binary", return_value="/usr/bin/clamscan"), \
                 patch.object(security_scanner.subprocess, "Popen", return_value=FakeProcess()):
                result = security_scanner.run_scan(folder, output.append)
        self.assertEqual(result["status"], "infected")
        self.assertEqual(result["infected"], 1)
        self.assertEqual(result["scanned"], 2)
        self.assertEqual(len(output), 2)


if __name__ == "__main__":
    unittest.main()
