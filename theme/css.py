"""CSS builder for ClauseSense India using tokens solely from theme/palette.py."""

from __future__ import annotations

from theme.palette import LAYOUT, MOTION, RADII, SPACING, TYPOGRAPHY


def build_css(theme_dict: dict[str, str]) -> str:
    """Build complete <style> CSS string from the given theme token dictionary.

    Starts directly with <style> and avoids blank lines inside the block so
    Streamlit's CommonMark parser always renders it as a single raw HTML style tag.
    """
    t = theme_dict
    ty = TYPOGRAPHY
    r = RADII
    sp = SPACING
    ly = LAYOUT
    mo = MOTION

    raw_css = f"""<style>
@import url('{ty['google_fonts_url']}');
:root {{
  --font-serif: {ty['font_serif']};
  --font-sans: {ty['font_sans']};
  --font-mono: {ty['font_mono']};
  --bg: {t['bg']};
  --bg-gradient: {t['bg_gradient']};
  --sidebar: {t['sidebar']};
  --sidebar2: {t['sidebar2']};
  --card: {t['card']};
  --card-hover: {t['card_hover']};
  --input-bg: {t['input_bg']};
  --primary: {t['primary']};
  --primary-hover: {t['primary_hover']};
  --soft: {t['soft']};
  --accent-line: {t['accent_line']};
  --text: {t['text']};
  --body: {t['body']};
  --muted: {t['muted']};
  --sb-text: {t['sb_text']};
  --sb-muted: {t['sb_muted']};
  --border: {t['border']};
  --border-strong: {t['border_strong']};
  --nav-active: {t['nav_active']};
  --nav-hover: {t['nav_hover']};
  --success: {t['success']};
  --warning: {t['warning']};
  --error: {t['error']};
  --info: {t['info']};
  --on-primary: {t['on_primary']};
  --urgent-bg: {t['urgent_bg']};
  --draft-bg: {t['draft_bg']};
  --info-bg: {t['info_bg']};
  --shadow-sm: {t['shadow_sm']};
  --shadow-md: {t['shadow_md']};
  --ease: {mo['ease']};
  --t-fast: {mo['t_fast']};
  --t-med: {mo['t_med']};
}}
html, body, [class*="css"], .stApp {{
  font-family: var(--font-serif) !important;
  color: var(--body);
}}
code, pre, .mono {{
  font-family: var(--font-mono) !important;
  background-color: var(--soft) !important;
  color: var(--text) !important;
}}
.stApp, [data-testid="stAppViewContainer"] {{
  background: var(--bg-gradient) !important;
  background-color: var(--bg) !important;
  color: var(--body) !important;
}}
header[data-testid="stHeader"] {{
  background: transparent !important;
  color: var(--text) !important;
}}
[data-testid="stMain"] [data-testid="stMainBlockContainer"],
section.main > div.block-container {{
  max-width: {ly['content_max']};
  padding-left: {ly['content_pad_x']};
  padding-right: {ly['content_pad_x']};
  padding-top: {sp['48']};
  padding-bottom: {sp['64']};
}}
@media (max-width: 900px) {{
  [data-testid="stMain"] [data-testid="stMainBlockContainer"],
  section.main > div.block-container {{
    padding-left: {sp['24']};
    padding-right: {sp['24']};
  }}
}}
[data-testid="stMain"] p,
[data-testid="stMain"] label,
[data-testid="stMain"] [data-testid="stWidgetLabel"] p,
[data-testid="stMain"] [data-testid="stMarkdownContainer"] p,
[data-testid="stMain"] [data-testid="stMarkdownContainer"] li,
[data-testid="stMain"] [data-testid="stCaptionContainer"] {{
  font-family: var(--font-serif) !important;
  color: var(--body) !important;
}}
[data-testid="stMain"] [data-testid="stCaptionContainer"] p {{
  color: var(--muted) !important;
}}
section[data-testid="stSidebar"] {{
  width: {ly['sidebar_width']} !important;
  min-width: {ly['sidebar_width']} !important;
  background: linear-gradient(180deg, var(--sidebar) 0%, var(--sidebar2) 100%) !important;
  border-right: 1px solid var(--border);
}}
section[data-testid="stSidebar"],
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] div,
section[data-testid="stSidebar"] button {{
  color: var(--sb-text) !important;
  font-family: var(--font-serif) !important;
}}
section[data-testid="stSidebar"] span:not([data-testid="stIconMaterial"]):not(.material-symbols-rounded) {{
  color: var(--sb-text) !important;
  font-family: var(--font-serif) !important;
}}
[data-testid="stIconMaterial"],
.material-symbols-rounded {{
  font-family: 'Material Symbols Rounded' !important;
  color: var(--text) !important;
}}
section[data-testid="stSidebar"] [data-testid="stIconMaterial"],
section[data-testid="stSidebar"] .material-symbols-rounded {{
  color: var(--sb-text) !important;
}}
section[data-testid="stSidebar"] .cs-sb-muted {{
  color: var(--sb-muted) !important;
  font-size: {ty['caption_size']};
}}
section[data-testid="stSidebar"] div[data-baseweb="select"] > div {{
  background-color: var(--sidebar2) !important;
  border-color: var(--nav-active) !important;
  color: var(--sb-text) !important;
}}
.cs-logo {{
  font-family: var(--font-serif);
  font-size: {ty['logo_size']};
  font-weight: {ty['logo_weight']};
  color: var(--sb-text) !important;
  letter-spacing: -0.01em;
  margin-bottom: {sp['4']};
}}
.cs-nav-item {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: {sp['12']} {sp['16']};
  margin-bottom: {sp['4']};
  border-radius: {r['sm']};
  font-size: {ty['nav_size']};
  font-weight: {ty['nav_weight']};
  color: var(--sb-text);
  transition: background var(--t-fast) var(--ease);
}}
.cs-nav-item:hover {{
  background: var(--nav-hover);
}}
.cs-nav-item.active {{
  background: var(--nav-active);
  border-left: 3px solid var(--accent-line);
}}
.cs-nav-badge {{
  font-size: {ty['caption_size']};
  color: var(--sb-muted);
}}
.cs-sb-footer {{
  margin-top: {sp['24']};
  padding-top: {sp['16']};
  border-top: 1px solid var(--nav-active);
  font-size: {ty['caption_size']};
  color: var(--sb-muted) !important;
}}
h1, h2, h3 {{
  font-family: var(--font-serif) !important;
  color: var(--text) !important;
}}
h2 {{
  font-size: {ty['h2_size']} !important;
  font-weight: {ty['h2_weight']} !important;
}}
h3 {{
  font-size: {ty['h3_size']} !important;
  font-weight: {ty['h3_weight']} !important;
}}
.cs-hero {{
  padding: {sp['24']} 0 {sp['24']} 0;
  border-bottom: 1px solid var(--border);
  margin-bottom: {sp['24']};
}}
.cs-hero-eyebrow {{
  font-size: {ty['caption_size']};
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--muted);
  margin-bottom: {sp['8']};
}}
.cs-hero-title {{
  font-family: var(--font-serif);
  font-size: {ty['hero_size']};
  line-height: {ty['hero_line']};
  font-weight: {ty['hero_weight']};
  letter-spacing: {ty['hero_tracking']};
  color: var(--text) !important;
  margin: 0 0 {sp['12']} 0;
}}
@media (max-width: 768px) {{
  .cs-hero-title {{
    font-size: 40px;
  }}
}}
.cs-hero-sub {{
  font-family: var(--font-serif);
  font-size: {ty['hero_sub_size']};
  line-height: {ty['hero_sub_line']};
  font-weight: {ty['hero_sub_weight']};
  color: var(--body) !important;
  max-width: 760px;
  margin: 0;
}}
.cs-ask_panel {{
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: {r['lg']};
  padding: {sp['24']};
  box-shadow: var(--shadow-md);
  margin-bottom: {sp['24']};
}}
[data-testid="stMain"] .stTextInput input,
[data-testid="stMain"] .stTextArea textarea,
[data-testid="stMain"] div[data-baseweb="input"] > div,
[data-testid="stMain"] div[data-baseweb="textarea"] > div,
[data-testid="stMain"] div[data-baseweb="select"] > div {{
  background-color: var(--input-bg) !important;
  color: var(--text) !important;
  border-color: var(--border-strong) !important;
  border-radius: {r['sm']} !important;
  font-family: var(--font-serif) !important;
  font-size: {ty['input_size']} !important;
  font-weight: {ty['input_weight']} !important;
}}
[data-testid="stMain"] .stTextInput input::placeholder,
[data-testid="stMain"] .stTextArea textarea::placeholder {{
  color: var(--muted) !important;
  opacity: 0.9 !important;
}}
[data-testid="stMain"] div[data-baseweb="select"] span,
[data-testid="stMain"] div[data-baseweb="select"] svg {{
  color: var(--text) !important;
  fill: var(--text) !important;
}}
div[data-baseweb="popover"] ul,
div[data-baseweb="popover"] li,
div[data-baseweb="menu"] {{
  background-color: var(--card) !important;
  color: var(--text) !important;
}}
div[data-baseweb="popover"] li:hover {{
  background-color: var(--soft) !important;
}}
[data-testid="stMain"] button[data-testid="stBaseButton-primary"],
[data-testid="stMain"] .stDownloadButton > button {{
  background-color: var(--primary) !important;
  color: var(--on-primary) !important;
  border: 1px solid var(--primary) !important;
  border-radius: {r['pill']} !important;
  padding: {sp['8']} {sp['24']} !important;
  font-family: var(--font-serif) !important;
  font-size: {ty['nav_size']} !important;
}}
[data-testid="stMain"] button[data-testid="stBaseButton-primary"] p,
[data-testid="stMain"] button[data-testid="stBaseButton-primary"] span,
[data-testid="stMain"] .stDownloadButton > button p {{
  color: var(--on-primary) !important;
}}
[data-testid="stMain"] button[data-testid="stBaseButton-primary"]:hover,
[data-testid="stMain"] .stDownloadButton > button:hover {{
  background-color: var(--primary-hover) !important;
  border-color: var(--primary-hover) !important;
}}
[data-testid="stMain"] button[data-testid="stBaseButton-secondary"] {{
  background-color: var(--card) !important;
  color: var(--text) !important;
  border: 1px solid var(--border-strong) !important;
  border-radius: {r['pill']} !important;
  padding: {sp['8']} {sp['24']} !important;
  font-family: var(--font-serif) !important;
  font-size: {ty['nav_size']} !important;
}}
[data-testid="stMain"] button[data-testid="stBaseButton-secondary"] p,
[data-testid="stMain"] button[data-testid="stBaseButton-secondary"] span {{
  color: var(--text) !important;
}}
[data-testid="stMain"] button[data-testid="stBaseButton-secondary"]:hover {{
  background-color: var(--card-hover) !important;
  border-color: var(--primary) !important;
}}
[data-testid="stMain"] [data-testid="stExpander"] {{
  background-color: var(--card) !important;
  border: 1px solid var(--border) !important;
  border-radius: {r['sm']} !important;
}}
[data-testid="stMain"] [data-testid="stExpander"] summary p {{
  color: var(--text) !important;
}}
.cs-feature-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: {ly['card_gap']};
  margin-bottom: {sp['24']};
}}
.cs-feature-card {{
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: {r['md']};
  padding: {sp['24']};
  box-shadow: var(--shadow-sm);
  transition: background var(--t-med) var(--ease), border-color var(--t-med) var(--ease), transform var(--t-med) var(--ease);
}}
.cs-feature-card:hover {{
  background: var(--card-hover);
  border-color: var(--border-strong);
  transform: translateY(-2px);
}}
.cs-feature-title {{
  font-size: {ty['h3_size']};
  font-weight: {ty['h3_weight']};
  color: var(--text);
  margin-bottom: {sp['8']};
}}
.cs-feature-desc {{
  font-size: {ty['card_desc_size']};
  font-weight: {ty['card_desc_weight']};
  color: var(--body);
  line-height: 1.5;
}}
.cs-chip {{
  display: inline-flex;
  align-items: center;
  gap: {sp['8']};
  padding: {sp['4']} {sp['12']};
  border-radius: {r['pill']};
  background: var(--soft);
  border: 1px solid var(--border);
  color: var(--text);
  font-size: {ty['chip_size']};
  font-weight: {ty['chip_weight']};
}}
.cs-activity-row {{
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: {sp['16']};
  padding: {sp['12']} {sp['16']};
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: {r['sm']};
  margin-bottom: {sp['8']};
}}
.cs-activity-role {{
  font-size: {ty['caption_size']};
  font-weight: 600;
  color: var(--muted);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}}
.cs-activity-text {{
  font-size: {ty['card_desc_size']};
  color: var(--text);
}}
.cs-status-pill {{
  display: inline-flex;
  align-items: center;
  gap: {sp['8']};
  padding: {sp['8']} {sp['12']};
  border-radius: {r['pill']};
  background: var(--nav-active);
  border: 1px solid var(--border-strong);
  font-size: {ty['caption_size']};
  color: var(--sb-text);
  line-height: 1.3;
}}
.cs-status-dot {{
  width: 8px;
  height: 8px;
  border-radius: {r['pill']};
  background: var(--success);
  flex-shrink: 0;
}}
.cs-draft-banner {{
  background: var(--draft-bg);
  border: 1px solid var(--warning);
  border-left: 4px solid var(--warning);
  border-radius: {r['sm']};
  padding: {sp['16']} {sp['24']};
  margin: {sp['16']} 0;
  color: var(--text);
}}
.cs-urgent-banner {{
  background: var(--urgent-bg);
  border: 2px solid var(--error);
  border-left: 6px solid var(--error);
  border-radius: {r['md']};
  padding: {sp['24']};
  margin: {sp['16']} 0;
  color: var(--text);
  box-shadow: var(--shadow-md);
}}
.cs-urgent-title {{
  font-size: {ty['h3_size']};
  font-weight: 600;
  color: var(--error);
  margin-bottom: {sp['8']};
}}
.cs-mic-wrap {{
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: {sp['16']};
  background: var(--soft);
  border: 1px solid var(--border-strong);
  border-radius: {r['lg']};
  text-align: center;
  margin-bottom: {sp['8']};
}}
.cs-mic-label {{
  font-size: {ty['h3_size']};
  color: var(--text);
  margin-top: {sp['8']};
}}
.cs-listen-btn {{
  display: inline-flex;
  align-items: center;
  gap: {sp['8']};
  padding: {sp['8']} {sp['16']};
  background: var(--soft);
  border: 1px solid var(--border-strong);
  border-radius: {r['pill']};
  color: var(--text);
  font-size: {ty['chip_size']};
}}
.cs-caption {{
  font-size: {ty['caption_size']};
  font-weight: {ty['caption_weight']};
  color: var(--muted);
}}
.cs-level-badge {{
  display: inline-flex;
  align-items: center;
  padding: {sp['4']} {sp['12']};
  border-radius: {r['pill']};
  font-size: {ty['chip_size']};
  font-weight: 500;
  border: 1px solid var(--border);
}}
.cs-level-high {{
  background: var(--urgent-bg);
  color: var(--error);
  border-color: var(--error);
}}
.cs-level-review {{
  background: var(--draft-bg);
  color: var(--warning);
  border-color: var(--warning);
}}
.cs-level-low {{
  background: var(--soft);
  color: var(--success);
  border-color: var(--success);
}}
.cs-level-muted {{
  background: var(--info-bg);
  color: var(--info);
  border-color: var(--info);
}}
.cs-finding-grid {{
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: {sp['16']};
  margin-top: {sp['12']};
}}
@media (max-width: 800px) {{
  .cs-finding-grid {{
    grid-template-columns: 1fr;
  }}
}}
.cs-finding-box {{
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: {r['sm']};
  padding: {sp['16']};
}}
</style>"""
    return raw_css
