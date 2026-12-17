"""Calm layout layer: spacing, nav, focus rings, text scale, high contrast.

Tokens only (no hex literals). Injected AFTER theme.css.build_css.
Keep the CSS block free of blank lines (Streamlit CommonMark rule).
"""

from __future__ import annotations

from theme.palette import RADII, SPACING

TEXT_SCALES: dict[str, float] = {"100%": 1.0, "125%": 1.25, "150%": 1.5}


def build_calm_css(text_scale: float = 1.0, high_contrast: bool = False) -> str:
    """Return calm editorial CSS refinements using palette tokens only."""
    r, sp = RADII, SPACING
    contrast_rule = ""
    if high_contrast:
        contrast_rule = (
            '\n[data-testid="stMain"] p,[data-testid="stMain"] label,[data-testid="stMain"] li,'
            '[data-testid="stMain"] [data-testid="stCaptionContainer"] p{color:var(--text) !important;}'
            '\n[data-testid="stMain"] div[data-testid="stVerticalBlockBorderWrapper"],'
            '[data-testid="stMain"] [data-testid="stMetric"],'
            '[data-testid="stMain"] [data-testid="stExpander"]{border-color:var(--text) !important;}'
        )
    return f"""<style>
[data-testid="stMain"] [data-testid="stMainBlockContainer"] {{ padding-top: {sp['32']}; zoom: {text_scale}; }}
[data-testid="stMain"] [data-testid="stVerticalBlock"] {{ gap: {sp['24']}; }}
[data-testid="stMain"] [data-testid="stMarkdownContainer"] p,
[data-testid="stMain"] [data-testid="stMarkdownContainer"] li {{ font-size: 17px; line-height: 1.65; max-width: 72ch; }}
[data-testid="stMain"] [data-testid="stCaptionContainer"] p {{ font-size: 14px; line-height: 1.5; }}
[data-testid="stMain"] div[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stCaptionContainer"] p {{ color: var(--body) !important; }}
.cs-hero {{ border-bottom: none !important; padding: {sp['16']} 0 {sp['32']} 0 !important; margin-bottom: {sp['32']} !important; }}
.cs-hero-title {{ font-size: 56px !important; line-height: 1.1 !important; }}
.cs-hero-sub {{ font-size: 20px !important; max-width: 640px !important; }}
.cs-topbar-title {{ font-size: 22px; font-weight: 500; color: var(--text); margin: 0; }}
[data-testid="stMain"] div[data-testid="stVerticalBlockBorderWrapper"] {{ background: var(--card); border: 1px solid var(--border); border-radius: {r['md']}; padding: {sp['24']} {sp['32']}; box-shadow: var(--shadow-sm); }}
[data-testid="stMain"] [data-testid="stMetric"] {{ background: var(--card); border: 1px solid var(--border); border-radius: {r['md']}; padding: {sp['24']}; box-shadow: var(--shadow-sm); transition: border-color var(--t-med) var(--ease), transform var(--t-med) var(--ease); }}
[data-testid="stMain"] [data-testid="stMetric"]:hover {{ border-color: var(--primary); transform: translateY(-2px); }}
[data-testid="stMetricValue"] {{ font-family: var(--font-serif) !important; font-size: 40px !important; color: var(--text) !important; }}
[data-testid="stMetricLabel"] p {{ font-size: 15px !important; color: var(--muted) !important; }}
[data-testid="stMain"] button[data-testid^="stBaseButton"],
[data-testid="stMain"] [data-testid="stPopover"] button {{ min-height: 48px; white-space: nowrap; }}
[data-testid="stMain"] [data-testid="stPopover"] button {{ background-color: var(--card) !important; color: var(--text) !important; border: 1px solid var(--border-strong) !important; border-radius: {r['pill']} !important; padding: {sp['8']} {sp['12']} !important; font-family: var(--font-serif) !important; font-size: 15px !important; }}
[data-testid="stMain"] [data-testid="stPopover"] button p,
[data-testid="stMain"] [data-testid="stPopover"] button span,
[data-testid="stMain"] [data-testid="stPopover"] button svg {{ color: var(--text) !important; fill: var(--text) !important; }}
[data-testid="stMain"] [data-testid="stPopover"] button:hover {{ background-color: var(--card-hover) !important; border-color: var(--primary) !important; }}
div[data-baseweb="popover"] > div,
[data-testid="stPopoverBody"],
[data-testid="stPopoverBody"] > div,
[data-testid="stPopoverBody"] > div > div {{ background-color: var(--card) !important; color: var(--text) !important; }}
[data-testid="stPopoverBody"] {{ border: 1px solid var(--border-strong) !important; border-radius: {r['md']} !important; max-width: calc(100vw - 32px) !important; }}
[data-testid="stPopoverBody"] p,
[data-testid="stPopoverBody"] label,
[data-testid="stPopoverBody"] span {{ color: var(--text) !important; font-family: var(--font-serif) !important; }}
[data-testid="stPopoverBody"] [data-testid="stCaptionContainer"] p {{ color: var(--body) !important; }}
[data-testid="stPopoverBody"] div[data-baseweb="select"] > div {{ background-color: var(--input-bg) !important; border: 1px solid var(--border-strong) !important; border-radius: {r['sm']} !important; color: var(--text) !important; }}
[data-testid="stPopoverBody"] div[data-baseweb="select"] span,
[data-testid="stPopoverBody"] div[data-baseweb="select"] svg {{ color: var(--text) !important; fill: var(--text) !important; }}
[data-testid="stMain"] [data-testid="stExpander"] summary {{ min-height: 48px; }}
[data-testid="stMain"] [data-testid="stTabs"] button[role="tab"] {{ min-height: 48px; font-size: 16px; }}
section[data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] {{ gap: {sp['4']}; }}
section[data-testid="stSidebar"] [data-testid="stRadio"] label {{ width: 100%; min-height: 48px; padding: 0 {sp['16']}; border-radius: {r['sm']}; border-left: 3px solid transparent; align-items: center; cursor: pointer; transition: background var(--t-fast) var(--ease); }}
section[data-testid="stSidebar"] [data-testid="stRadio"] label > div:first-child {{ display: none; }}
section[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {{ background: var(--nav-hover); }}
section[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {{ background: var(--nav-active); border-left-color: var(--accent-line); }}
section[data-testid="stSidebar"] [data-testid="stRadio"] label p {{ font-size: 16px; }}
[data-testid="stMain"] :is(button, input, textarea, summary, a, [role="tab"]):focus-visible,
[data-testid="stMain"] div[data-baseweb="select"]:focus-within > div {{ outline: 3px solid var(--accent-line) !important; outline-offset: 2px !important; }}
section[data-testid="stSidebar"] *:focus-visible,
section[data-testid="stSidebar"] label:has(input:focus-visible) {{ outline: 3px solid var(--sb-text) !important; outline-offset: 2px !important; }}
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation-duration: .01ms !important; transition-duration: .01ms !important; scroll-behavior: auto !important; }}
}}{contrast_rule}
</style>"""
