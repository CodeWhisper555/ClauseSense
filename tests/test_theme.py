"""Tests for theme palette, CSS injection, config.toml alignment, and hex hygiene."""

from __future__ import annotations

from contextlib import nullcontext
import re
from pathlib import Path

import pytest

from schemas import ClauseFinding
from theme import components as comp
from theme.calm import TEXT_SCALES, build_calm_css
from theme.css import build_css
from theme.loader import inject_current_theme
from theme.palette import DARK, LIGHT, RADII, SPACING, TYPOGRAPHY, get_palette

ROOT = Path(__file__).resolve().parent.parent
HEX_RE = re.compile(r"#[0-9A-Fa-f]{6}")
KEY_RE = re.compile(r"(AIza|gsk_|sk-)[A-Za-z0-9]")


def test_light_and_dark_palettes_complete_and_distinct() -> None:
    required_keys = {
        "bg",
        "bg_gradient",
        "sidebar",
        "sidebar2",
        "card",
        "card_hover",
        "input_bg",
        "primary",
        "primary_hover",
        "soft",
        "text",
        "body",
        "muted",
        "sb_text",
        "sb_muted",
        "border",
        "border_strong",
        "nav_active",
        "nav_hover",
        "success",
        "warning",
        "error",
        "info",
        "on_primary",
    }
    assert required_keys.issubset(LIGHT.keys())
    assert required_keys.issubset(DARK.keys())
    assert LIGHT["bg"] != DARK["bg"]
    assert LIGHT["primary"] != DARK["primary"]
    assert get_palette("dark")["bg"] == DARK["bg"]
    assert get_palette("light")["bg"] == LIGHT["bg"]


def test_css_and_tokens_render_cleanly() -> None:
    css_light = build_css(LIGHT)
    css_dark = build_css(DARK)
    assert css_light.startswith("<style>")
    assert css_light.endswith("</style>")
    assert "\n\n" not in css_light
    assert "\n\n" not in css_dark
    assert LIGHT["bg"] in css_light
    assert DARK["bg"] in css_dark
    assert "Newsreader" in css_light
    assert "cs-hero" in css_light
    assert "cs-urgent-banner" in css_light
    assert "cs-mic-wrap" in css_light
    assert TYPOGRAPHY["hero_size"] == "64px"
    assert RADII["pill"] == "999px"
    assert SPACING["24"] == "24px"


def test_config_toml_matches_light_palette() -> None:
    toml_text = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert 'base = "light"' in toml_text
    assert 'font = "serif"' in toml_text
    for key in ("primaryColor", "backgroundColor", "secondaryBackgroundColor", "textColor"):
        assert key in toml_text
    assert LIGHT["primary"] in toml_text
    assert LIGHT["bg"] in toml_text
    assert LIGHT["card"] in toml_text
    assert LIGHT["text"] in toml_text


def test_no_hex_literals_outside_palette_and_no_secret_tokens() -> None:
    palette_path = (ROOT / "theme" / "palette.py").resolve()
    for py_file in ROOT.rglob("*.py"):
        if ".venv" in py_file.parts or "venv" in py_file.parts:
            continue
        content = py_file.read_text(encoding="utf-8")
        assert not KEY_RE.search(content), f"Secret-like literal found in {py_file}"
        if py_file.resolve() != palette_path:
            matches = HEX_RE.findall(content)
            assert not matches, f"Hex literal(s) {matches} found outside theme/palette.py in {py_file}"


def test_rendered_components_pull_colors_from_palette(monkeypatch: pytest.MonkeyPatch) -> None:
    for theme_name, palette in (("light", LIGHT), ("dark", DARK)):
        captured_html: list[str] = []

        class _DummyCol:
            def __enter__(self) -> "_DummyCol":
                return self

            def __exit__(self, *args: object) -> None:
                return None

        monkeypatch.setattr(comp.st, "session_state", {"theme": theme_name}, raising=False)
        monkeypatch.setattr(
            comp.st,
            "markdown",
            lambda body, **kwargs: captured_html.append(str(body)),
        )
        monkeypatch.setattr(comp.st, "button", lambda *args, **kwargs: False)
        monkeypatch.setattr(comp.st, "columns", lambda spec: [_DummyCol() for _ in spec])
        monkeypatch.setattr(comp.st, "expander", lambda *args, **kwargs: nullcontext())
        monkeypatch.setattr(comp.st, "info", lambda *args, **kwargs: None)
        monkeypatch.setattr(comp.st, "warning", lambda *args, **kwargs: None)

        comp.hero("Title", "Subtitle")
        comp.feature_card("Card", "Description", badge="Badge")
        comp.activity_row("Role", "Text", status="Active")
        comp.status_pill("Ready")
        comp.coverage_badge("law-backed")
        comp.draft_banner("Draft", "Message")
        comp.urgent_banner("Urgent", "Local", "English", ["112"])
        comp.risk_badge("high", status="ok")
        comp.listen_button("Hello", lang="en")

        sample_finding = ClauseFinding(
            clause_index=1,
            clause_page=2,
            clause_text="Sample clause",
            clause_type="security_deposit",
            risk_level="high",
            explanation="Worth reviewing",
            rule_doc="synth.pdf",
            rule_section="Section 1",
            rule_excerpt="Sample rule excerpt",
            suggested_question="Ask landlord?",
            jurisdiction="central",
            status="ok",
            verified=True,
        )
        comp.finding_row(sample_finding)
        comp.finding_expand(sample_finding, lang="te")

        palette_hexes = {v.upper() for v in palette.values() if HEX_RE.fullmatch(v)}
        rendered_blob = "\n".join(captured_html)
        found_hexes = {h.upper() for h in HEX_RE.findall(rendered_blob)}
        assert found_hexes.issubset(palette_hexes)
        assert len(found_hexes) > 0


def test_calm_css_and_theme_loader(monkeypatch: pytest.MonkeyPatch) -> None:
    assert TEXT_SCALES == {"100%": 1.0, "125%": 1.25, "150%": 1.5}
    for contrast in (False, True):
        calm_css = build_calm_css(text_scale=1.25, high_contrast=contrast)
        assert calm_css.startswith("<style>")
        assert calm_css.endswith("</style>")
        assert "\n\n" not in calm_css
        assert not HEX_RE.search(calm_css)
        assert "zoom: 1.25;" in calm_css
        assert "prefers-reduced-motion: reduce" in calm_css

    injected: list[str] = []
    monkeypatch.setattr(
        "theme.loader.st.session_state",
        {"theme": "light", "text_scale_label": "150%", "high_contrast": True},
        raising=False,
    )
    monkeypatch.setattr(
        "theme.loader.st.markdown",
        lambda body, **kwargs: injected.append(str(body)),
    )
    palette = inject_current_theme()
    assert palette["bg"] == LIGHT["bg"]
    assert len(injected) == 2
    assert "zoom: 1.5;" in injected[1]
