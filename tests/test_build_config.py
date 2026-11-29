"""Unit tests for the mangoapp config this plugin writes.

The Decky runtime (``decky`` / ``settings`` modules) does not exist on
a dev machine, so stub them before importing ``main``. Only the pure
config builders are exercised here; the /proc discovery and inotify
watching still need a real Steam Deck.
"""

import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_decky = types.ModuleType("decky")
_decky.DECKY_PLUGIN_SETTINGS_DIR = "/tmp/simplehud-settings"


class _Logger:
    def info(self, *args, **kwargs):
        pass


_decky.logger = _Logger()
sys.modules["decky"] = _decky

_settings = types.ModuleType("settings")


class _SettingsManager:
    def __init__(self, *args, **kwargs):
        pass


_settings.SettingsManager = _SettingsManager
sys.modules["settings"] = _settings

import main  # noqa: E402


class BuildConfigTest(unittest.TestCase):
    def test_default_bar(self):
        config = main.build_config({}, 2)
        lines = config.splitlines()
        self.assertEqual(lines[0], "simplehud_flag=2")
        self.assertIn("horizontal", lines)
        self.assertIn("horizontal_stretch=0", lines)
        self.assertIn("time", lines)
        self.assertIn("time_format=%H:%M", lines)
        self.assertIn("fps", lines)
        self.assertIn("battery", lines)
        self.assertIn("battery_time", lines)
        self.assertNotIn("engine_color=020202", lines)
        self.assertNotIn("battery_color=020202", lines)

    def test_hide_labels_uses_background_colour(self):
        config = main.build_config({"hide_labels": True, "background_color": "020202"}, 2)
        self.assertIn("engine_color=020202", config)
        self.assertIn("battery_color=020202", config)

    def test_level_zero_hides(self):
        config = main.build_config({}, 0)
        self.assertIn("no_display", config)
        self.assertNotIn("fps", config.splitlines())
        self.assertNotIn("battery", config.splitlines())

    def test_disabled_hides(self):
        config = main.build_config({"enabled": False}, 2)
        self.assertIn("no_display", config)

    def test_battery_time_follows_battery(self):
        config = main.build_config({"show_battery": False}, 2)
        self.assertNotIn("battery", config.splitlines())
        self.assertNotIn("battery_time", config.splitlines())
        config = main.build_config({"show_battery": True, "show_battery_time": False}, 2)
        self.assertIn("battery", config.splitlines())
        self.assertNotIn("battery_time", config.splitlines())

    def test_sanitize_bounds(self):
        options = main.sanitize_options(
            {
                "position": "nowhere",
                "background_alpha": 3,
                "background_color": "zzz",
                "font_size": 99,
            }
        )
        self.assertEqual(options["position"], "top-left")
        self.assertEqual(options["background_alpha"], 1.0)
        self.assertEqual(options["background_color"], "020202")
        self.assertEqual(options["font_size"], 32)

    def test_default_config_has_no_spacing_lines(self):
        config = main.build_config({}, 2)
        lines = config.splitlines()
        self.assertNotIn("hud_compact", lines)
        self.assertNotIn("offset_x=0", lines)
        self.assertNotIn("offset_y=0", lines)
        self.assertFalse(any(line.startswith("cellpadding_y=") for line in lines))
        self.assertFalse(
            any(line.startswith("horizontal_separator_color=") for line in lines)
        )

    def test_spacing_options(self):
        config = main.build_config(
            {
                "compact": True,
                "hide_dividers": True,
                "offset_x": 20,
                "offset_y": 10,
                "cellpadding_y": 0.2,
                "background_color": "020202",
            },
            2,
        )
        lines = config.splitlines()
        self.assertIn("hud_compact", lines)
        self.assertIn("offset_x=20", lines)
        self.assertIn("offset_y=10", lines)
        self.assertIn("cellpadding_y=0.2", lines)
        self.assertIn("horizontal_separator_color=020202", lines)

    def test_spacing_bounds(self):
        options = main.sanitize_options(
            {"offset_x": 999, "offset_y": -5, "cellpadding_y": 5, "compact": "yes"}
        )
        self.assertEqual(options["offset_x"], 200)
        self.assertEqual(options["offset_y"], 0)
        self.assertEqual(options["cellpadding_y"], 1.0)
        self.assertTrue(options["compact"])


if __name__ == "__main__":
    unittest.main()
