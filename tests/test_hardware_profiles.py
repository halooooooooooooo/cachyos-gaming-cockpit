import unittest
import hardware_profiles


class HardwareProfileTests(unittest.TestCase):
    def test_recommended_targets_use_only_available_profiles(self):
        self.assertEqual(
            hardware_profiles.recommended_targets(["balanced", "power-saver"]),
            {"gaming": "balanced", "quiet": "power-saver"},
        )

    def test_empty_profile_list_has_no_recommendation(self):
        self.assertEqual(hardware_profiles.recommended_targets({}), {"gaming": "", "quiet": ""})


if __name__ == "__main__":
    unittest.main()
