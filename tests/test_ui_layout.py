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

    def test_navigation_has_no_duplicate_composer_or_logo_pages(self):
        source = method_source("_build_ui")
        self.assertIn('("library", "▣", "Game library")', source)
        self.assertIn('("performance", "⌁", "Performance")', source)
        self.assertIn('("optimize", "✦", "Optimization center")', source)
        self.assertIn('("system", "⬡", "System & security")', source)
        for removed in ('("composer"', '("logo-studio"', '("sessions"'):
            with self.subTest(removed=removed):
                self.assertNotIn(removed, source)
        self.assertNotIn("game_logos", MAIN_SOURCE)
        self.assertNotIn("def _make_composer", MAIN_SOURCE)
        self.assertNotIn("def _make_logo_studio", MAIN_SOURCE)

    def test_game_library_is_single_launch_configuration_surface(self):
        library = method_source("_make_library")
        for handler in (
            "self.launch_game_btn.clicked.connect(self.launch_selected_game)",
            "self.generate_btn.clicked.connect(self.generate_launch_options)",
            "self.save_profile_btn.clicked.connect(self.save_game_profile)",
            "self.apply_btn.clicked.connect(self.apply_to_steam)",
            'self.record_perf_check = QCheckBox("Record FPS, lows, frametime and sensors")',
        ):
            with self.subTest(handler=handler):
                self.assertIn(handler, library)

    def test_performance_page_contains_session_history_and_graph(self):
        performance = method_source("_make_performance")
        self.assertIn("self.session_table = QTableWidget(0, 8)", performance)
        self.assertIn("self.frametime_graph = FrametimeGraph()", performance)
        self.assertIn("self.session_table.itemSelectionChanged.connect(self.update_selected_session_graph)", performance)
        self.assertIn("def update_selected_session_graph", MAIN_SOURCE)

    def test_system_security_page_contains_integrity_drivers_and_clamav(self):
        page = method_source("_make_health")
        self.assertIn('tabs.addTab(integrity_tab, "Integrity")', page)
        self.assertIn('tabs.addTab(self._make_driver_page(), "GPU drivers")', page)
        self.assertIn('tabs.addTab(clamav_tab, "ClamAV")', page)
        self.assertIn("self.clamav_scan_btn.clicked.connect(self.start_clamav_scan)", page)
        refresh = method_source("refresh_clamav_status")
        self.assertIn("self.clamav_last_result", refresh)
        self.assertIn("self.clamav_status.setText(message)", refresh)
        self.assertIn("self.full_system_check", page)

    def test_optimization_is_explicit_and_per_game(self):
        page = method_source("_make_hardware_profiles")
        self.assertIn("self.optimization_apply_btn.clicked.connect(self.apply_gamemode_recommendation)", page)
        action = method_source("apply_gamemode_recommendation")
        self.assertIn("QMessageBox.question", action)
        self.assertIn("steam.write_game_settings", action)
        self.assertIn("Restore previous", page)

    def test_saved_profile_and_library_actions_remain_connected(self):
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

    def test_theme_tokens_are_declared(self):
        for token in (
            '"background"', '"panel"', '"accent"', '"blue"', '"purple"',
            '"main_radius"', '"inner_radius"', '"glass_alpha"',
            '"shadow_blur"', '"shadow_alpha"',
        ):
            self.assertIn(token, MAIN_SOURCE)


if __name__ == "__main__":
    unittest.main()
