import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import system_tools
import tool_catalog
import vdf


class VdfTests(unittest.TestCase):
    def test_nested_round_trip(self):
        source = '"root" { "entry" { "name" "CachyOS Gaming Cockpit" "appid" "141207476" } }'
        parsed = vdf.loads(source)
        restored = vdf.loads(vdf.dumps(parsed))
        self.assertEqual(restored["root"]["entry"]["name"], "CachyOS Gaming Cockpit")
        self.assertEqual(restored["root"]["entry"]["appid"], "141207476")


class ToolCatalogueTests(unittest.TestCase):
    def test_mangohud_optional_multilib_detection(self):
        tool = next(item for item in tool_catalog.TOOLS if item["id"] == "mangohud")
        with patch.object(system_tools, "command_exists", return_value=False), \
             patch.object(system_tools, "flatpak_installed", return_value=False):
            result = system_tools.detect_tool(tool, {"mangohud"})
        self.assertTrue(result["installed"])
        self.assertEqual(result["optional_missing"], ["lib32-mangohud"])

    def test_missing_aur_tool_is_installable(self):
        tool = next(item for item in tool_catalog.TOOLS if item["id"] == "protonup-qt")
        with patch.object(system_tools, "command_exists", return_value=False), \
             patch.object(system_tools, "flatpak_installed", return_value=False):
            result = system_tools.detect_tool(tool, set())
        self.assertFalse(result["installed"])
        self.assertEqual(tool["kind"], "aur")

    def test_install_commands_are_not_auto_confirmed(self):
        script = system_tools.terminal_script(["sudo", "pacman", "-S", "--needed", "mangohud"], "test")
        self.assertNotIn("--noconfirm", script)


if __name__ == "__main__":
    unittest.main()

class HealthCheckTests(unittest.TestCase):
    def test_package_scan_uses_read_only_query(self):
        import health_checks
        with patch.object(health_checks.shutil, "which", return_value="/usr/bin/pacman"), \
             patch.object(health_checks, "run", side_effect=[(0, "mangohud\ngamemode"), (0, "mangohud: 10 total files, 0 missing files"), (0, "gamemode: 8 total files, 0 missing files")]) as mocked:
            result = health_checks.scan_integrity(False)
        self.assertTrue(result["ok"])
        self.assertEqual(result["checked"], ["mangohud", "gamemode"])
        self.assertTrue(all(call.args[0][0] == "pacman" for call in mocked.call_args_list))

    def test_optimization_actions_are_individually_named(self):
        import health_checks
        with patch.object(health_checks.shutil, "which", side_effect=lambda name: "/usr/bin/x" if name in {"powerprofilesctl", "systemctl"} else None), \
             patch.object(health_checks, "run", side_effect=[(0, "balanced"), (1, "disabled")]):
            items = health_checks.optimization_candidates()
        self.assertIn("power-performance", {item["id"] for item in items})
        self.assertIn("fstrim", {item["id"] for item in items})

    def test_full_package_scan_parses_missing_file_counts(self):
        import health_checks
        with patch.object(health_checks.shutil, "which", return_value="/usr/bin/pacman"), \
             patch.object(health_checks, "run", side_effect=[(0, "mangohud: 12 total files, 2 missing files\nsteam: 200 total files, 0 missing files"), (0, "mangohud\nsteam")]):
            result = health_checks.scan_integrity(True)
        self.assertEqual(result["packages"], ["mangohud"])
        self.assertFalse(result["ok"])
