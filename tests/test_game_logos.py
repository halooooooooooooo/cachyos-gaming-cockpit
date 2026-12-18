import tempfile
import unittest
from pathlib import Path

import game_logos


class GameLogoTests(unittest.TestCase):
    def test_logo_is_svg_and_escapes_game_title(self):
        svg = game_logos.generate_svg("A&B <Test>", style="Holographic", palette="Violet", emblem="Shield")
        self.assertIn("A&amp;B &lt;TEST&gt;", svg)
        self.assertIn('id="holo"', svg)
        self.assertIn("Shield", game_logos.EMBLEMS)
        self.assertNotIn("<rect", svg)

    def test_logo_is_saved_per_appid(self):
        with tempfile.TemporaryDirectory() as folder:
            svg = game_logos.generate_svg("Example Game")
            path = game_logos.save_logo("123", svg, folder)
            self.assertEqual(path.name, "123.svg")
            self.assertEqual(game_logos.logo_path("123", folder), path)
            self.assertFalse(game_logos.remove_logo("1234", folder))
            self.assertTrue(game_logos.remove_logo("123", folder))
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
