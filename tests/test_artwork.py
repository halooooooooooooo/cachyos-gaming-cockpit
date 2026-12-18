import tempfile
import unittest
from pathlib import Path

import artwork


class NativeGameArtworkTests(unittest.TestCase):
    def test_desktop_icon_matching_uses_steam_appid(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            desktop_dir = root / "applications"
            icon_dir = root / "icons"
            desktop_dir.mkdir()
            icon_dir.mkdir()
            icon = icon_dir / "example.svg"
            icon.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
            (desktop_dir / "example.desktop").write_text(
                "[Desktop Entry]\nName=Example Game\nExec=steam steam://rungameid/12345\nIcon=example\n"
            )
            found = artwork.desktop_icon(
                "12345", "Example Game",
                desktop_dirs=[desktop_dir], icon_dirs=[icon_dir],
            )
        self.assertEqual(found, icon)

    def test_desktop_icon_uses_exact_game_name_when_no_appid_is_present(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            desktop_dir = root / "applications"
            icon_dir = root / "icons"
            desktop_dir.mkdir()
            icon_dir.mkdir()
            icon = icon_dir / "local-game.png"
            icon.write_bytes(b"PNG")
            (desktop_dir / "local-game.desktop").write_text(
                "[Desktop Entry]\nName=Local Game\nExec=local-game\nIcon=local-game.png\n"
            )
            found = artwork.desktop_icon(
                "555", "Local Game",
                desktop_dirs=[desktop_dir], icon_dirs=[icon_dir],
            )
        self.assertEqual(found, icon)

    def test_executable_icon_search_is_bounded(self):
        import inspect
        source = inspect.getsource(artwork.resolve_game_icon)
        self.assertIn("_main_executables(Path(game_path), game_name)[:8]", source)

    def test_missing_native_icon_is_left_unresolved(self):
        with tempfile.TemporaryDirectory() as folder:
            found = artwork.resolve_game_icon(
                "999", "No Native Icon", Path(folder)
            )
        self.assertIsNone(found)


if __name__ == "__main__":
    unittest.main()
