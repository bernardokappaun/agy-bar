from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

import agy_bar


SAMPLE_COSMIC_DARK_BG = """\
(
    // Top-level background base
    base: (
        red: 0.10588235,
        green: 0.10588235,
        blue: 0.10588235,
        alpha: 1.0,
    ),
    component: (
        base: (
            red: 0.2,
            green: 0.2,
            blue: 0.2,
            alpha: 1.0,
        ),
        selected: (
            red: 0.2639777,
            green: 0.2639777,
            blue: 0.2639777,
            alpha: 1.0,
        ),
    ),
    divider: (
        red: 0.2662247,
        green: 0.2662247,
        blue: 0.2662247,
        alpha: 1.0,
    ),
    on: (
        red: 0.90759414,
        green: 0.9075942,
        blue: 0.90759414,
        alpha: 1.0,
    ),
)
"""

SAMPLE_COSMIC_DARK_ACCENT = """\
(
    base: (
        red: 0.3882353,
        green: 0.8156863,
        blue: 0.8745098,
        alpha: 1.0,
    ),
)
"""

SAMPLE_COSMIC_LIGHT_BG = """\
(
    base: (
        red: 0.95,
        green: 0.96,
        blue: 0.98,
        alpha: 1.0,
    ),
    component: (
        selected: (
            red: 0.85,
            green: 0.88,
            blue: 0.92,
            alpha: 1.0,
        ),
    ),
    divider: (
        red: 0.70,
        green: 0.72,
        blue: 0.75,
        alpha: 1.0,
    ),
    on: (
        red: 0.08,
        green: 0.09,
        blue: 0.12,
        alpha: 1.0,
    ),
)
"""

SAMPLE_COSMIC_RADII_ROUND = """\
(
    radius_0: (0.0, 0.0, 0.0, 0.0),
    radius_xs: (4.0, 4.0, 4.0, 4.0),
    radius_s: (8.0, 8.0, 8.0, 8.0),
    radius_m: (16.0, 16.0, 16.0, 16.0),
)
"""

SAMPLE_COSMIC_RADII_SLIGHT = """\
(
    radius_s: (8.0, 8.0, 8.0, 8.0),
    radius_m: (8.0, 8.0, 8.0, 8.0),
)
"""

SAMPLE_COSMIC_RADII_SQUARE = """\
(
    radius_s: (2.0, 2.0, 2.0, 2.0),
    radius_m: (2.0, 2.0, 2.0, 2.0),
)
"""

SAMPLE_COSMIC_FONT = """\
(
    family: "IBM Plex Sans",
    weight: Normal,
    stretch: Normal,
    style: Normal,
)
"""


SAMPLE_COSMIC_V2_DARK_BG = """\
(
    base: "#24192BFF",
    component: (
        base: "#33263BFF",
        selected: "#4A3A54FF",
    ),
    divider: "#554460FF",
    on: "#F1EAF5FF",
)
"""

SAMPLE_COSMIC_V2_DARK_ACCENT = """\
(
    base: "#42B4E6FF",
)
"""


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class TestRonParser(unittest.TestCase):
    def test_parses_nested_structs_and_comments(self) -> None:
        parsed = agy_bar.parse_ron(SAMPLE_COSMIC_DARK_BG)
        self.assertIsInstance(parsed, dict)
        # Ensure top-level base is NOT overwritten by component.base
        self.assertAlmostEqual(parsed["base"]["red"], 0.10588235, places=6)
        self.assertAlmostEqual(parsed["component"]["base"]["red"], 0.2, places=6)

    def test_parses_tuples_strings_bools_and_options(self) -> None:
        self.assertIs(agy_bar.parse_ron("true"), True)
        self.assertIs(agy_bar.parse_ron("false"), False)
        self.assertEqual(agy_bar.parse_ron('Some("Inter")'), "Inter")
        self.assertIsNone(agy_bar.parse_ron("None"))
        radii = agy_bar.parse_ron(SAMPLE_COSMIC_RADII_ROUND)
        self.assertEqual(radii["radius_m"], (16.0, 16.0, 16.0, 16.0))

    def test_raises_on_invalid_ron(self) -> None:
        with self.assertRaises(agy_bar.RonParseError):
            agy_bar.parse_ron("((unterminated")


class TestThemeSyncAndOverrides(unittest.TestCase):
    def _populate_cosmic(self, root: Path, *, is_dark: bool = True, radii: str = SAMPLE_COSMIC_RADII_ROUND) -> None:
        _write(root / "cosmic/com.system76.CosmicTheme.Mode/v1/is_dark", "true" if is_dark else "false")
        _write(root / "cosmic/com.system76.CosmicTheme.Dark/v1/background", SAMPLE_COSMIC_DARK_BG)
        _write(root / "cosmic/com.system76.CosmicTheme.Dark/v1/accent", SAMPLE_COSMIC_DARK_ACCENT)
        _write(root / "cosmic/com.system76.CosmicTheme.Dark/v1/corner_radii", radii)
        _write(root / "cosmic/com.system76.CosmicTheme.Light/v1/background", SAMPLE_COSMIC_LIGHT_BG)
        _write(root / "cosmic/com.system76.CosmicTheme.Light/v1/corner_radii", radii)
        _write(root / "cosmic/com.system76.CosmicTk/v1/interface_font", SAMPLE_COSMIC_FONT)

    def test_live_cosmic_dark_sync(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_home = Path(tmp)
            self._populate_cosmic(cfg_home, is_dark=True)
            cfg = agy_bar.load_config(cfg_home / "nonexistent.toml")
            theme = agy_bar.resolve_theme(cfg, config_home=cfg_home)

            self.assertTrue(theme["is_dark"])
            self.assertEqual(theme["background"], "1b1b1bf5")  # 0.96 opacity applied
            self.assertEqual(theme["text"], "e7e7e7ff")
            self.assertEqual(theme["match"], "63d0dfff")
            self.assertEqual(theme["selection"], "434343ff")
            self.assertEqual(theme["border"], "444444ff")
            self.assertEqual(theme["border_radius"], 16)
            self.assertEqual(theme["font"], "IBM Plex Sans")

    def test_cosmic_v2_hex_schema_takes_precedence_over_stale_v1(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_home = Path(tmp)
            # Stale v1 files
            self._populate_cosmic(cfg_home, is_dark=True, radii=SAMPLE_COSMIC_RADII_ROUND)
            # Active v2 files (custom window background + Slightly Round + updated accent)
            _write(cfg_home / "cosmic/com.system76.CosmicTheme.Dark/v2/background", SAMPLE_COSMIC_V2_DARK_BG)
            _write(cfg_home / "cosmic/com.system76.CosmicTheme.Dark/v2/accent", SAMPLE_COSMIC_V2_DARK_ACCENT)
            _write(cfg_home / "cosmic/com.system76.CosmicTheme.Dark/v2/corner_radii", SAMPLE_COSMIC_RADII_SLIGHT)

            cfg = agy_bar.load_config(cfg_home / "missing.toml")
            theme = agy_bar.resolve_theme(cfg, config_home=cfg_home)

            self.assertEqual(theme["background"], "24192bf5")
            self.assertEqual(theme["text"], "f1eaf5ff")
            self.assertEqual(theme["match"], "42b4e6ff")
            self.assertEqual(theme["selection"], "4a3a54ff")
            self.assertEqual(theme["border"], "554460ff")
            self.assertEqual(theme["border_radius"], 8)
            self.assertEqual(theme["font"], "IBM Plex Sans")

    def test_cosmic_interface_density_sync_and_override(self) -> None:
        for density, (exp_h, exp_v) in (
            ("Compact", (10, 6)),
            ("Standard", (14, 8)),
            ("Comfortable", (18, 11)),
        ):
            with tempfile.TemporaryDirectory() as tmp:
                cfg_home = Path(tmp)
                self._populate_cosmic(cfg_home, is_dark=True)
                _write(cfg_home / "cosmic/com.system76.CosmicTk/v1/interface_density", density)
                cfg = agy_bar.load_config(cfg_home / "missing.toml")
                theme = agy_bar.resolve_theme(cfg, config_home=cfg_home)
                self.assertEqual((theme["horizontal_pad"], theme["vertical_pad"]), (exp_h, exp_v))

        # Manual override wins over COSMIC density
        with tempfile.TemporaryDirectory() as tmp:
            cfg_home = Path(tmp)
            self._populate_cosmic(cfg_home, is_dark=True)
            _write(cfg_home / "cosmic/com.system76.CosmicTk/v1/interface_density", "Comfortable")
            toml_path = cfg_home / "config.toml"
            _write(toml_path, "[theme]\nvertical_pad = 4\n")
            cfg = agy_bar.load_config(toml_path)
            theme = agy_bar.resolve_theme(cfg, config_home=cfg_home)
            self.assertEqual(theme["horizontal_pad"], 18)  # still synced
            self.assertEqual(theme["vertical_pad"], 4)     # manually overridden

    def test_cosmic_active_hint_and_window_hint_sync_and_override(self) -> None:
        # active_hint = 0 preserves subtle divider border and width 1
        with tempfile.TemporaryDirectory() as tmp:
            cfg_home = Path(tmp)
            self._populate_cosmic(cfg_home, is_dark=True)
            _write(cfg_home / "cosmic/com.system76.CosmicTheme.Dark/v1/active_hint", "0")
            cfg = agy_bar.load_config(cfg_home / "missing.toml")
            theme = agy_bar.resolve_theme(cfg, config_home=cfg_home)
            self.assertEqual(theme["border_width"], 1)
            self.assertEqual(theme["border"], "444444ff")

        # active_hint = 2 with window_hint = None uses accent color
        with tempfile.TemporaryDirectory() as tmp:
            cfg_home = Path(tmp)
            self._populate_cosmic(cfg_home, is_dark=True)
            _write(cfg_home / "cosmic/com.system76.CosmicTheme.Dark/v2/accent", SAMPLE_COSMIC_V2_DARK_ACCENT)
            _write(cfg_home / "cosmic/com.system76.CosmicTheme.Dark/v2/active_hint", "2")
            _write(cfg_home / "cosmic/com.system76.CosmicTheme.Dark/v2/window_hint", "None")
            cfg = agy_bar.load_config(cfg_home / "missing.toml")
            theme = agy_bar.resolve_theme(cfg, config_home=cfg_home)
            self.assertEqual(theme["border_width"], 2)
            self.assertEqual(theme["border"], "42b4e6ff")

        # active_hint = 5 with custom window_hint caps width at 3 and uses window_hint
        with tempfile.TemporaryDirectory() as tmp:
            cfg_home = Path(tmp)
            self._populate_cosmic(cfg_home, is_dark=True)
            _write(cfg_home / "cosmic/com.system76.CosmicTheme.Dark/v2/active_hint", "5")
            _write(cfg_home / "cosmic/com.system76.CosmicTheme.Dark/v2/window_hint", 'Some("#FF8800FF")')
            cfg = agy_bar.load_config(cfg_home / "missing.toml")
            theme = agy_bar.resolve_theme(cfg, config_home=cfg_home)
            self.assertEqual(theme["border_width"], 3)
            self.assertEqual(theme["border"], "ff8800ff")

        # Manual border_width / border override beats active_hint
        with tempfile.TemporaryDirectory() as tmp:
            cfg_home = Path(tmp)
            self._populate_cosmic(cfg_home, is_dark=True)
            _write(cfg_home / "cosmic/com.system76.CosmicTheme.Dark/v2/active_hint", "3")
            _write(cfg_home / "cosmic/com.system76.CosmicTheme.Dark/v2/window_hint", 'Some("#FF8800FF")')
            toml_path = cfg_home / "config.toml"
            _write(toml_path, '[theme]\nborder_width = 1\nborder = "#333333"\n')
            cfg = agy_bar.load_config(toml_path)
            theme = agy_bar.resolve_theme(cfg, config_home=cfg_home)
            self.assertEqual(theme["border_width"], 1)
            self.assertEqual(theme["border"], "333333ff")

    def test_tracks_cosmic_roundness_presets(self) -> None:
        for radii_ron, expected in (
            (SAMPLE_COSMIC_RADII_ROUND, 16),
            (SAMPLE_COSMIC_RADII_SLIGHT, 8),
            (SAMPLE_COSMIC_RADII_SQUARE, 2),
        ):
            with tempfile.TemporaryDirectory() as tmp:
                cfg_home = Path(tmp)
                self._populate_cosmic(cfg_home, is_dark=True, radii=radii_ron)
                cfg = agy_bar.load_config(cfg_home / "missing.toml")
                theme = agy_bar.resolve_theme(cfg, config_home=cfg_home)
                self.assertEqual(theme["border_radius"], expected)

    def test_tracks_dark_to_light_switch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_home = Path(tmp)
            self._populate_cosmic(cfg_home, is_dark=False)
            cfg = agy_bar.load_config(cfg_home / "missing.toml")
            theme = agy_bar.resolve_theme(cfg, config_home=cfg_home)

            self.assertFalse(theme["is_dark"])
            self.assertEqual(theme["background"], "f2f5faf5")
            self.assertEqual(theme["text"], "14171fff")

    def test_sparse_cosmic_files_fall_back_per_field(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_home = Path(tmp)
            _write(cfg_home / "cosmic/com.system76.CosmicTheme.Mode/v1/is_dark", "true")
            _write(cfg_home / "cosmic/com.system76.CosmicTk/v1/interface_font", SAMPLE_COSMIC_FONT)
            cfg = agy_bar.load_config(cfg_home / "missing.toml")
            theme = agy_bar.resolve_theme(cfg, config_home=cfg_home)

            self.assertEqual(theme["font"], "IBM Plex Sans")
            self.assertEqual(theme["background"], "1b1b1bf5")  # built-in fallback + opacity
            self.assertEqual(theme["border_radius"], 10)  # built-in fallback

    def test_partial_manual_overrides_preserve_live_sync_for_unset_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_home = Path(tmp)
            self._populate_cosmic(cfg_home, is_dark=True)
            toml_path = cfg_home / "agy-bar/config.toml"
            _write(
                toml_path,
                """\
[theme]
mode = "auto"
border_radius = 6
accent = "#ff00aa"
background = "#10203080"
""",
            )
            cfg = agy_bar.load_config(toml_path)
            theme = agy_bar.resolve_theme(cfg, config_home=cfg_home)

            # Overridden fields
            self.assertEqual(theme["border_radius"], 6)
            self.assertEqual(theme["match"], "ff00aaff")
            # Explicit 8-digit background preserves its own alpha (80)
            self.assertEqual(theme["background"], "10203080")
            # Unset fields still synced from COSMIC!
            self.assertEqual(theme["font"], "IBM Plex Sans")
            self.assertEqual(theme["text"], "e7e7e7ff")

    def test_six_digit_background_override_applies_opacity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_home = Path(tmp)
            toml_path = cfg_home / "config.toml"
            _write(
                toml_path,
                """\
[theme]
mode = "dark"
background = "#102030"
background_opacity = 0.5
""",
            )
            cfg = agy_bar.load_config(toml_path)
            theme = agy_bar.resolve_theme(cfg, config_home=cfg_home)
            self.assertEqual(theme["background"], "10203080")

    def test_ini_sanitization_blocks_directive_injection(self) -> None:
        cfg = agy_bar._deep_merge(
            agy_bar.DEFAULT_CONFIG,
            {
                "general": {"prompt_icon": "✦\nlaunch-prefix=evil"},
                "theme": {"mode": "dark", "font": "Inter\n[border]\nradius=999"},
            },
        )
        theme = agy_bar.resolve_theme(cfg, config_home=Path("/nonexistent"))
        ini = agy_bar.render_fuzzel_ini(theme)
        self.assertNotIn("\nlaunch-prefix=", ini)
        section_headers = [line.strip() for line in ini.splitlines() if line.strip().startswith("[")]
        self.assertEqual(section_headers, ["[main]", "[colors]", "[border]"])
        self.assertNotIn("\nradius=999", ini)
        # No '#' in any [colors] value
        in_colors = False
        for line in ini.splitlines():
            if line.startswith("["):
                in_colors = line == "[colors]"
                continue
            if in_colors and "=" in line:
                val = line.split("=", 1)[1]
                self.assertRegex(val, r"^[0-9a-f]{8}$")

    def test_atomic_write_and_malformed_config_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            bad_toml = tmp_dir / "bad.toml"
            bad_toml.write_text("[theme\nbroken = ", encoding="utf-8")
            cfg = agy_bar.load_config(bad_toml)
            self.assertEqual(cfg["general"]["effort"], "low")

            ini_path = agy_bar.write_fuzzel_ini("[main]\nwidth=56\n", cache_dir=tmp_dir)
            self.assertTrue(ini_path.is_file())
            mtime_before = ini_path.stat().st_mtime_ns
            agy_bar.write_fuzzel_ini("[main]\nwidth=56\n", cache_dir=tmp_dir)
            self.assertEqual(ini_path.stat().st_mtime_ns, mtime_before)


if __name__ == "__main__":
    unittest.main()
