"""Reusable themed Streamlit UI components for ClauseSense India."""

from __future__ import annotations

import html
from typing import Callable

import streamlit as st

from language.langs import LANGUAGES, get_language
from schemas import ClauseFinding
from theme.loader import get_active_palette


def hero(title: str, subtitle: str, eyebrow: str = "Voice-first legal guidance") -> None:
    """Render the editorial hero block."""
    st.markdown(
        f"""
<div class="cs-hero">
  <div class="cs-hero-eyebrow">{html.escape(eyebrow)}</div>
  <h1 class="cs-hero-title">{html.escape(title)}</h1>
  <p class="cs-hero-sub">{html.escape(subtitle)}</p>
</div>
""",
        unsafe_allow_html=True,
    )


def feature_card(title: str, description: str, badge: str | None = None) -> None:
    """Render a themed feature card."""
    badge_html = (
        f'<div class="cs-chip" style="margin-bottom:10px;">{html.escape(badge)}</div>'
        if badge
        else ""
    )
    st.markdown(
        f"""
<div class="cs-feature-card">
  {badge_html}
  <div class="cs-feature-title">{html.escape(title)}</div>
  <div class="cs-feature-desc">{html.escape(description)}</div>
</div>
""",
        unsafe_allow_html=True,
    )


def activity_row(role: str, text: str, status: str = "") -> None:
    """Render a single conversation/activity row."""
    status_html = (
        f'<span class="cs-chip">{html.escape(status)}</span>' if status else ""
    )
    st.markdown(
        f"""
<div class="cs-activity-row">
  <div>
    <div class="cs-activity-role">{html.escape(role)}</div>
    <div class="cs-activity-text">{html.escape(text)}</div>
  </div>
  {status_html}
</div>
""",
        unsafe_allow_html=True,
    )


def status_pill(label: str) -> None:
    """Render a sidebar or header status pill."""
    st.markdown(
        f"""
<div class="cs-status-pill">
  <span class="cs-status-dot"></span>
  <span>{html.escape(label)}</span>
</div>
""",
        unsafe_allow_html=True,
    )


def coverage_badge(coverage: str) -> None:
    """Render coverage indicator ('law-backed' or 'guided')."""
    label = (
        "Law-backed — Verified legal pack"
        if coverage == "law-backed"
        else "Guided — Intake & general guidance"
    )
    st.markdown(f'<span class="cs-chip">{html.escape(label)}</span>', unsafe_allow_html=True)


def draft_banner(title: str, message: str) -> None:
    """Render an informational banner for unconfirmed drafts or notices."""
    st.markdown(
        f"""
<div class="cs-draft-banner">
  <strong>{html.escape(title)}</strong><br/>
  <span>{html.escape(message)}</span>
</div>
""",
        unsafe_allow_html=True,
    )


def urgent_banner(
    title: str,
    local_message: str,
    english_message: str,
    helplines: list[str] | None = None,
) -> None:
    """Render high-visibility urgent safety banner in user language + English."""
    lines_html = ""
    if helplines:
        items = "".join(f"<li>{html.escape(item)}</li>" for item in helplines)
        lines_html = f"<ul style='margin:8px 0 0 18px;'>{items}</ul>"
    second_para = (
        f"<p style='margin:8px 0 0 0;'><strong>English:</strong> {html.escape(english_message)}</p>"
        if local_message.strip() != english_message.strip()
        else ""
    )
    st.markdown(
        f"""
<div class="cs-urgent-banner" role="alert">
  <div class="cs-urgent-title">{html.escape(title)}</div>
  <p style='margin:0;'>{html.escape(local_message)}</p>
  {second_para}
  {lines_html}
</div>
""",
        unsafe_allow_html=True,
    )


def language_picker(
    selected_code: str = "en",
    key: str = "lang_picker",
    on_preview: Callable[[str], None] | None = None,
    on_change: Callable[..., None] | None = None,
    on_change_args: tuple[object, ...] = (),
) -> str:
    """Render the 13-language selector with a TTS Preview button."""
    codes = list(LANGUAGES.keys())
    idx = codes.index(selected_code) if selected_code in codes else 0

    col_sel, col_btn = st.columns([3, 1])
    with col_sel:
        if key in st.session_state:
            chosen = st.selectbox(
                "Language / भाषा / భాష",
                options=codes,
                format_func=lambda c: (
                    f"{LANGUAGES[c]['native_name']} — {LANGUAGES[c]['name']} ({LANGUAGES[c]['script']})"
                ),
                key=key,
                on_change=on_change,
                args=on_change_args,
            )
        else:
            chosen = st.selectbox(
                "Language / भाषा / భాష",
                options=codes,
                index=idx,
                format_func=lambda c: (
                    f"{LANGUAGES[c]['native_name']} — {LANGUAGES[c]['name']} ({LANGUAGES[c]['script']})"
                ),
                key=key,
                on_change=on_change,
                args=on_change_args,
            )
    with col_btn:
        st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
        if st.button("Preview", key=f"{key}_preview", use_container_width=True):
            if on_preview is not None:
                on_preview(chosen)
            else:
                spec = get_language(chosen)
                st.info(f"Preview ready for {spec['name']} ({spec['voice_locale']}).")
    return chosen


def mic_button(
    label: str = "Tap to Speak",
    disabled: bool = False,
    key: str = "mic_btn",
    helper_text: str = "Record your issue in your language, or upload audio below.",
) -> bool:
    """Render the prominent voice-first microphone trigger button."""
    st.markdown(
        f"""
<div class="cs-mic-wrap">
  <div style="font-size:28px;">🎙️</div>
  <div class="cs-mic-label">{html.escape(label)}</div>
  <div class="cs-caption">{html.escape(helper_text)}</div>
</div>
""",
        unsafe_allow_html=True,
    )
    return st.button(
        f"🎙️ {label}",
        key=key,
        disabled=disabled,
        use_container_width=True,
    )


def listen_button(
    text: str,
    lang: str = "en",
    key: str = "listen_btn",
    label: str = "Listen",
    on_listen: Callable[[str, str], None] | None = None,
) -> bool:
    """Render a Listen button that triggers TTS playback or clean fallback."""
    clicked = st.button(f"🔊 {label}", key=key, type="secondary")
    if clicked and on_listen is not None:
        on_listen(text, lang)
    return clicked


def risk_badge(risk_level: str, status: str = "ok") -> None:
    """Render a risk badge styled strictly with theme/palette.py tokens."""
    palette = get_active_palette()
    if status == "no_evidence":
        cls = "cs-level-badge cs-level-muted"
        text = "No evidence"
        border_col = palette["info"]
    elif status == "guided":
        cls = "cs-level-badge cs-level-muted"
        text = "Guided"
        border_col = palette["info"]
    elif risk_level == "high":
        cls = "cs-level-badge cs-level-high"
        text = "High risk"
        border_col = palette["error"]
    elif risk_level in ("review", "medium"):
        cls = "cs-level-badge cs-level-review"
        text = "Review"
        border_col = palette["warning"]
    elif risk_level == "low":
        cls = "cs-level-badge cs-level-low"
        text = "Low risk"
        border_col = palette["success"]
    else:
        cls = "cs-level-badge cs-level-muted"
        text = "Unclassified"
        border_col = palette["border_strong"]

    st.markdown(
        f'<span class="{cls}" style="border-color:{html.escape(border_col)};">{html.escape(text)}</span>',
        unsafe_allow_html=True,
    )


def finding_row(
    finding: ClauseFinding,
    on_listen: Callable[[str, str], None] | None = None,
    lang: str = "en",
    key_prefix: str = "fnd",
) -> None:
    """Render a Findings table row with risk badge, jurisdiction, and Listen button."""
    palette = get_active_palette()
    col_info, col_risk, col_jur, col_btn = st.columns([3.2, 1.1, 1.0, 1.1])
    with col_info:
        if finding.status == "no_evidence":
            headline = (
                f"Clause {finding.clause_index} (p.{finding.clause_page or '?'}) — "
                "Not enough evidence, not the same as safe"
            )
        elif finding.status == "guided":
            headline = (
                f"Clause {finding.clause_index} (p.{finding.clause_page or '?'}) — "
                "No verified law loaded"
            )
        else:
            headline = (
                f"Clause {finding.clause_index} (p.{finding.clause_page or '?'}) · "
                f"{finding.clause_type}: {finding.explanation[:140]}"
            )
        st.markdown(
            f'<div class="cs-activity-row" style="border-color:{html.escape(palette["border"])};">'
            f'<div class="cs-activity-text">{html.escape(headline)}</div>'
            f"</div>",
            unsafe_allow_html=True,
        )
    with col_risk:
        risk_badge(finding.risk_level, status=finding.status)
    with col_jur:
        jur_label = finding.jurisdiction or "—"
        st.markdown(
            f'<span class="cs-chip" style="background:{html.escape(palette["soft"])};">'
            f"{html.escape(jur_label)}</span>",
            unsafe_allow_html=True,
        )
    with col_btn:
        listen_text = finding.explanation or "Not enough evidence, not the same as safe"
        listen_button(
            text=listen_text,
            lang=lang,
            key=f"{key_prefix}_listen_{finding.clause_index}",
            label="Listen",
            on_listen=on_listen,
        )


def finding_expand(finding: ClauseFinding, lang: str = "en") -> None:
    """Render expandable Finding detail showing clause beside rule excerpt + provenance."""
    palette = get_active_palette()
    label = f"Clause {finding.clause_index} details (Page {finding.clause_page or '?'})"
    with st.expander(label, expanded=False):
        if finding.status == "no_evidence":
            st.info("Not enough evidence, not the same as safe")
            st.markdown(f"**Contract clause (Page {finding.clause_page or '?'}):** {finding.clause_text}")
            return
        if finding.status == "guided":
            st.warning("No verified law loaded")
            st.markdown(f"**Contract clause (Page {finding.clause_page or '?'}):** {finding.clause_text}")
            return

        gloss_html = (
            f"<p class='cs-caption'><strong>Translated gloss ({html.escape(lang)}):</strong> "
            f"{html.escape(finding.citation_gloss)}</p>"
            if finding.citation_gloss
            else ""
        )
        st.markdown(
            f"""
<div class="cs-finding-grid">
  <div class="cs-finding-box" style="background:{html.escape(palette['card'])};border-color:{html.escape(palette['border'])};">
    <div class="cs-activity-role">Contract Clause · Page {html.escape(str(finding.clause_page or '?'))}</div>
    <div class="cs-activity-text">{html.escape(finding.clause_text)}</div>
  </div>
  <div class="cs-finding-box" style="background:{html.escape(palette['card'])};border-color:{html.escape(palette['border'])};">
    <div class="cs-activity-role">Law Excerpt · {html.escape(finding.rule_doc)} · {html.escape(finding.rule_section)}</div>
    <div class="cs-activity-text">{html.escape(finding.rule_excerpt)}</div>
    {gloss_html}
  </div>
</div>
""",
            unsafe_allow_html=True,
        )
        st.markdown(f"**Explanation:** {finding.explanation}")
        st.markdown(
            f"**Contract page:** {finding.clause_page} | "
            f"**Citation:** `{finding.rule_doc}`, `{finding.rule_section}` | "
            f"**Jurisdiction:** {finding.jurisdiction or 'Not specified'}"
        )
        st.markdown(
            f"**Source:** {finding.source_url or 'Not verified'} | "
            f"**Last verified:** {finding.last_verified or 'Not verified'} | "
            f"**Applicability:** {finding.applicability_note or 'Not specified'} | "
            f"**Model:** `{finding.model_used or 'N/A'}`"
        )
        if finding.suggested_question:
            st.markdown(f"**Suggested question:** {finding.suggested_question}")
