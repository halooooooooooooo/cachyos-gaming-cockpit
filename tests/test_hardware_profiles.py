import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import hardware_profiles


class HardwareProfileTests(unittest.TestCase):
    def test_recommended_targets_use_only_available_profiles(self):
        self.assertEqual(
            hardware_profiles.recommended_targets(["balanced", "power-saver"]),
            {"gaming": "balanced", "quiet": "power-saver"},
        )

    def test_apply_and_restore_previous_profile(self):
        with tempfile.TemporaryDirectory() as folder:
            state_file = Path(folder) / "state.json"
            with patch.object(hardware_profiles, "available_profiles", return_value=["balanced", "performance", "power-saver"]), \
                 patch.object(hardware_profiles, "current_profile", side_effect=["balanced", "performance", "performance", "balanced"]), \
                 patch.object(hardware_profiles, "_run", return_value=(0, "")):
                ok, message = hardware_profiles.apply_profile("performance", state_file)
                self.assertTrue(ok, message)
                state = json.loads(state_file.read_text())
                self.assertEqual(state["previous"], "balanced")
                self.assertEqual(state["applied"], "performance")
                ok, message = hardware_profiles.restore_previous(state_file)
                self.assertTrue(ok, message)
                self.assertFalse(state_file.exists())

    def test_restore_does_not_override_external_profile_change(self):
        with tempfile.TemporaryDirectory() as folder:
            state_file = Path(folder) / "state.json"
            state_file.write_text(json.dumps({
                "previous": "balanced", "applied": "performance", "automatic": True
            }))
            with patch.object(hardware_profiles, "current_profile", return_value="power-saver"), \
                 patch.object(hardware_profiles, "available_profiles", return_value=["balanced", "performance", "power-saver"]), \
                 patch.object(hardware_profiles, "_run") as run:
                ok, message = hardware_profiles.restore_previous(state_file, automatic_only=True)
                self.assertFalse(ok)
                self.assertIn("Nothing was changed", message)
                run.assert_not_called()

    def test_empty_profile_list_has_no_recommendation(self):
        self.assertEqual(hardware_profiles.recommended_targets({}), {"gaming": "", "quiet": ""})


if __name__ == "__main__":
    unittest.main()
