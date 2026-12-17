"""Single source of truth for all colors, typography, spacing, radii, and shadows.

No hex literal is permitted anywhere outside this module.
"""

from __future__ import annotations

from typing import Final

LIGHT: Final[dict[str, str]] = {
    "name": "light",
    "bg": "#F4EEE4",
    "bg_gradient": "linear-gradient(135deg,#F7F2E9 0%,#F1E9DC 100%)",
    "sidebar": "#1F4A3D",
    "sidebar2": "#1A4033",
    "card": "#FBF8F2",
    "card_hover": "#FFFFFF",
    "input_bg": "#FBF8F2",
    "primary": "#1F4A3D",
    "primary_hover": "#173B30",
    "soft": "#E3EBE4",
    "accent_line": "#1F4A3D",  # Light-mode counterpart to dark accent_line for top/section rules
    "text": "#1E3A32",
    "body": "#3F4A45",
    "muted": "#6B7570",
    "sb_text": "#F1EDE3",
    "sb_muted": "#A9BDB3",
    "border": "#E5DDCF",
    "border_strong": "#D6CCBA",
    "nav_active": "rgba(255,255,255,0.12)",
    "nav_hover": "rgba(255,255,255,0.07)",
    "success": "#3FAE6A",
    "warning": "#C99A3B",
    "error": "#B5483A",
    "info": "#3B6F8C",
    "on_primary": "#FFFFFF",
    "urgent_bg": "rgba(181,72,58,0.10)",  # Soft tint derived from error token for urgent banner fill
    "draft_bg": "rgba(201,154,59,0.10)",  # Soft tint derived from warning token for draft banner fill
    "info_bg": "rgba(59,111,140,0.10)",  # Soft tint derived from info token for notice fill
    "shadow_sm": "0 2px 8px rgba(30,58,50,0.06)",  # Warm forest-ink elevation shadow (small)
    "shadow_md": "0 8px 24px rgba(30,58,50,0.08)",  # Warm forest-ink elevation shadow (medium)
}

DARK: Final[dict[str, str]] = {
    "name": "dark",
    "bg": "#0D1512",
    "bg_gradient": "radial-gradient(ellipse at top right,#1A2420 0%,#0B1210 60%)",
    "sidebar": "#0F1E19",
    "sidebar2": "#0C1814",
    "card": "#131C19",
    "card_hover": "#18241F",
    "input_bg": "#111A17",
    "primary": "#C9A063",
    "primary_hover": "#D8B278",
    "soft": "#1F3A31",
    "accent_line": "#B8935A",
    "text": "#F0E8D8",
    "body": "#CFC8B8",
    "muted": "#8E9890",
    "sb_text": "#EDE6D6",
    "sb_muted": "#8FA39A",
    "border": "#26332E",
    "border_strong": "#33443D",
    "nav_active": "#1C3329",
    "nav_hover": "#162821",
    "success": "#3FAE6A",
    "warning": "#D4A24A",
    "error": "#D1604F",
    "info": "#5B93B3",
    "on_primary": "#1A1408",
    "urgent_bg": "rgba(209,96,79,0.14)",  # Soft tint derived from dark error token for urgent banner fill
    "draft_bg": "rgba(212,162,74,0.12)",  # Soft tint derived from dark warning token for draft banner fill
    "info_bg": "rgba(91,147,179,0.14)",  # Soft tint derived from dark info token for notice fill
    "shadow_sm": "0 2px 10px rgba(0,0,0,0.28)",  # Deep nocturnal elevation shadow (small)
    "shadow_md": "0 10px 28px rgba(0,0,0,0.38)",  # Deep nocturnal elevation shadow (medium)
}

TYPOGRAPHY: Final[dict[str, str]] = {
    "google_fonts_url": (
        "https://fonts.googleapis.com/css2?"
        "family=Newsreader:ital,opsz,wght@0,6..72,400..600;1,6..72,400..600"
        "&family=Inter:wght@400;500;600"
        "&family=JetBrains+Mono:wght@400;500&display=swap"
    ),
    "font_serif": "'Newsreader','Source Serif 4',Georgia,serif",
    "font_sans": "'Inter',system-ui,sans-serif",
    "font_mono": "'JetBrains Mono',monospace",
    "hero_size": "64px",
    "hero_line": "1.05",
    "hero_weight": "500",
    "hero_tracking": "-0.02em",
    "hero_sub_size": "22px",
    "hero_sub_line": "1.5",
    "hero_sub_weight": "400",
    "logo_size": "28px",
    "logo_weight": "500",
    "h2_size": "28px",
    "h2_weight": "500",
    "h3_size": "22px",
    "h3_weight": "500",
    "card_desc_size": "15px",
    "card_desc_weight": "400",
    "nav_size": "16px",
    "nav_weight": "400",
    "input_size": "17px",
    "input_weight": "400",
    "chip_size": "14px",
    "chip_weight": "400",
    "caption_size": "13px",
    "caption_weight": "400",
}

RADII: Final[dict[str, str]] = {
    "xs": "8px",
    "sm": "12px",
    "md": "18px",
    "lg": "24px",
    "pill": "999px",
}

SPACING: Final[dict[str, str]] = {
    "4": "4px",
    "8": "8px",
    "12": "12px",
    "16": "16px",
    "24": "24px",
    "32": "32px",
    "48": "48px",
    "64": "64px",
}

LAYOUT: Final[dict[str, str]] = {
    "sidebar_width": "260px",
    "content_max": "1180px",
    "content_pad_x": "56px",
    "card_gap": "24px",
}

MOTION: Final[dict[str, str]] = {
    "ease": "cubic-bezier(.2,.7,.2,1)",
    "t_fast": "150ms",
    "t_med": "220ms",
}

THEMES: Final[dict[str, dict[str, str]]] = {
    "light": LIGHT,
    "dark": DARK,
}


def get_palette(theme_name: str = "light") -> dict[str, str]:
    """Return a copy of the requested theme palette dict (defaults to light)."""
    return dict(THEMES.get(theme_name.lower(), LIGHT))
