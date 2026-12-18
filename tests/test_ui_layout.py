import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MAIN_SOURCE = (ROOT / "main.py").read_text(encoding="utf-8")
MAIN_TREE = ast.parse(MAIN_SOURCE)


def method_source(name):
    for node in MAIN_TREE.body:
        if isinstance(node, ast.ClassDef) and node.name == "MainWindow":
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and child.name == name:
                    return ast.get_source_segment(MAIN_SOURCE, child)
    raise AssertionError(f"MainWindow.{name} not found")


class UiLayoutRegressionTests(unittest.TestCase):
    def test_builtin_pages_have_isolated_scroll_hosts(self):
        source = method_source("_scroll_page")
        for expected in (
            'setObjectName("pageHost")',
            'setObjectName("pageScroll")',
            'setObjectName("pageContent")',
            "setWidgetResizable(True)",
            "scroll.setWidget(body)",
            "page_layout.addWidget(scroll)",
            "return page, layout",
            "QLayout.SetMinimumSize",
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, source)

    def test_tab_switch_does_not_apply_full_page_opacity_effect(self):
        source = method_source("show_page")
        self.assertIn("self.pages.setCurrentWidget(page)", source)
        self.assertNotIn("QGraphicsOpacityEffect(", source)
        self.assertNotIn("QPropertyAnimation(", source)

    def test_profile_and_library_actions_remain_connected(self):
        profiles = method_source("_make_profiles")
        for handler in (
            "self.profile_list.currentItemChanged.connect(self.describe_template)",
            "save.clicked.connect(self.save_template_profile)",
            "load.clicked.connect(self.load_selected_template_into_game)",
            "copy.clicked.connect(self.copy_selected_template)",
            "delete.clicked.connect(self.delete_selected_template)",
        ):
            with self.subTest(handler=handler):
                self.assertIn(handler, profiles)

        library = method_source("_make_library")
        for handler in (
            "self.prepare_recommended_profile",
            "self.launch_selected_game",
            "self.generate_launch_options",
            "self.save_game_profile",
            "self.apply_to_steam",
        ):
            with self.subTest(handler=handler):
                self.assertIn(handler, library)

    def test_command_center_pages_keep_their_actions(self):
        composer = method_source("_make_composer")
        for handler in (
            "self.generate_composer_options",
            "self.copy_composer_options",
            "self.save_composer_options",
            "self.apply_composer_options",
        ):
            with self.subTest(handler=handler):
                self.assertIn(handler, composer)

        logos = method_source("_make_logo_studio")
        for handler in (
            "self.generate_logo_preview",
            "self.save_game_logo",
            "self.import_game_logo",
            "self.export_game_logo_svg",
            "self.export_game_logo_png",
        ):
            with self.subTest(handler=handler):
                self.assertIn(handler, logos)

        drivers = method_source("_make_driver_page")
        self.assertIn("self.driver_auto_check.toggled.connect(self.set_auto_driver_checks)", drivers)
        sessions = method_source("_make_sessions")
        self.assertIn("self.session_table = QTableWidget(0, 15)", sessions)

    def test_theme_tokens_are_declared(self):
        for token in (
            '"background"', '"panel"', '"accent"', '"blue"', '"purple"',
            '"main_radius"', '"inner_radius"', '"glass_alpha"',
            '"shadow_blur"', '"shadow_alpha"',
        ):
            self.assertIn(token, MAIN_SOURCE)


if __name__ == "__main__":
    unittest.main()
