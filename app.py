"""ClauseSense India — Phase 4 App (Intake, Findings, Dashboard, Ask, Rule Library, Action Plan, Case Answer)."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from answer.ask import ask_followup
from answer.classify import confirm_classification, suggest_category
from answer.clauses import (
    NO_EVIDENCE_LABEL,
    analyze_contract_clauses,
    build_action_plan,
    compute_dashboard_metrics,
)
from config import (
    APP_NAME,
    APP_TAGLINE,
    CATEGORIES,
    DISCLAIMER_TEXT,
    LLM_FALLBACK_CHAIN,
    MAX_CLAUSE_ANALYSIS_COUNT,
    STATUS_PILL_TEXT,
    VOICE_UNAVAILABLE_MESSAGE,
    get_configured_voice_provider,
)
from documents.export import export_docx, export_markdown, export_plaintext
from documents.fill import UrgentDraftBlocked, fill_draft
from documents.translate_doc import parse_read_again_reply, translate_draft_for_readback
from intake.intake_router import route_text_input, route_voice_input, try_speak
from intake.redact import redact_pii
from intake.segment import ClauseSegment, segment_pages
from intake.wizard import (
    confirm_current_readback,
    finalize_wizard_submission,
    get_active_question,
    init_wizard_state,
    reset_wizard,
    retry_current_readback,
    submit_wizard_step,
)
from knowledge.index import build_or_load_index, is_index_cached, load_or_extract_chunks
from knowledge.library import list_library_documents, list_pack_sections, search_library
from knowledge.packs import load_all_packs, load_pack, missing_document_notice
from knowledge.procedure import get_procedure_summary
from language.langs import LANGUAGES, get_language
from media.doc_parse import parse_document
from media.ocr import ocr_image
from media.validate import IMAGE_EXTENSIONS
from pipeline import clear_analysis_state, load_saved_demo_result, run_case, save_demo_result
from safety.urgent import check_urgent_safety, spoken_urgent_notice
from schemas import Case, ClauseFinding, PackConfig, PipelineResult, VoiceTurn, WizardAnswers
from theme.calm import TEXT_SCALES
from theme.components import (
    activity_row,
    coverage_badge,
    draft_banner,
    feature_card,
    finding_expand,
    finding_row,
    hero,
    language_picker,
    listen_button,
    mic_button,
    status_pill,
    urgent_banner,
)
from theme.loader import ensure_theme_state, inject_current_theme, toggle_theme
from voice.session import (
    begin_listening,
    init_voice_session,
    stop_all_audio,
    trigger_urgent_stop,
)

DEMO_DIR = Path(__file__).resolve().parent / "demo"

NAV_PAGES: tuple[str, ...] = (
    "Dashboard",
    "Home / Intake",
    "Findings",
    "Ask",
    "Rule Library",
    "Action Plan",
    "Case Answer",
)


def _init_app_state() -> None:
    ensure_theme_state()
    init_voice_session(st.session_state)
    defaults: dict[str, object] = {
        "active_page": "Dashboard",
        "selected_lang": "en",
        "selected_state": "Other",
        "selected_model": "Auto",
        "case": Case(category="tenancy"),
        "complaint_draft_text": "",
        "uploaded_doc_summary": None,
        "uploaded_contract_text": "",
        "uploaded_clauses": [],
        "clause_findings": [],
        "unassessed_clauses": [],
        "ask_history": [],
        "ask_last_result": None,
        "urgent_result": None,
        "urgent_acknowledged": False,
        "verifier_enabled": True,
        "redaction_enabled": True,
        "show_mic_capture": False,
        "case_pipeline_result": None,
        "case_classification": None,
        "active_demo_name": None,
        "demo_saved_fallback": None,
        "demo_is_saved_not_live": False,
        "active_audio_bytes": None,
        "audio_autoplay_pending": False,
        "generated_draft": None,
        "draft_readback_idx": 0,
        "draft_readback_repeat_prompt": False,
        "sidebar_nav_radio": "Dashboard",
        "text_scale_label": "100%",
        "high_contrast": False,
        "complaint_textarea": "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v
    init_wizard_state(st.session_state, category=st.session_state.case.category)
    # Keep widget keys aligned with canonical domain state if unrendered/pruned
    st.session_state.setdefault("sidebar_cat_select", st.session_state.get("wizard_category", "tenancy"))
    st.session_state.setdefault("category_select", st.session_state.get("wizard_category", "tenancy"))
    st.session_state.setdefault("sidebar_state_select", st.session_state.get("selected_state", "Other"))
    st.session_state.setdefault("sidebar_lang_select", st.session_state.get("selected_lang", "en"))
    st.session_state.setdefault("home_lang_picker", st.session_state.get("selected_lang", "en"))


def _get_active_pack(pack_id: str) -> PackConfig | None:
    try:
        return load_pack(pack_id)
    except (FileNotFoundError, ValueError):
        return None


def _sync_nav_change() -> None:
    st.session_state.active_page = str(
        st.session_state.get("sidebar_nav_radio", "Dashboard")
    )


def _go_to(page: str) -> None:
    st.session_state.active_page = page
    st.session_state.sidebar_nav_radio = page


def _sync_category_change(source_key: str) -> None:
    chosen = str(st.session_state.get(source_key, "tenancy"))
    if chosen != st.session_state.get("wizard_category"):
        st.session_state.case.category = chosen
        reset_wizard(st.session_state, chosen)
        clear_analysis_state(st.session_state)
        if source_key != "sidebar_cat_select":
            st.session_state.sidebar_cat_select = chosen
        if source_key != "category_select":
            st.session_state.category_select = chosen


def _sync_language_change(source_key: str) -> None:
    chosen = str(st.session_state.get(source_key, "en"))
    if chosen != st.session_state.get("selected_lang"):
        st.session_state.selected_lang = chosen
        st.session_state.case.language = chosen
        clear_analysis_state(st.session_state)
        if source_key != "sidebar_lang_select":
            st.session_state.sidebar_lang_select = chosen
        if source_key != "home_lang_picker":
            st.session_state.home_lang_picker = chosen


def _load_saved_demo_callback(saved_fb: dict[str, object]) -> None:
    st.session_state.case_pipeline_result = PipelineResult.model_validate(
        saved_fb["pipeline_result"]
    )
    st.session_state.clause_findings = [
        ClauseFinding.model_validate(f) for f in (saved_fb.get("findings") or [])
    ]
    st.session_state.demo_is_saved_not_live = True


def _run_demo_pipeline(demo_name: str, pack_id: str, state: str = "Other") -> None:
    demo_path = DEMO_DIR / f"{demo_name}.txt"
    if not demo_path.is_file():
        st.warning(f"Demo file not found: {demo_name}.txt")
        return
    raw_text = demo_path.read_text(encoding="utf-8").strip()
    safe_text, _ = redact_pii(raw_text)

    st.session_state.active_demo_name = demo_name
    st.session_state.demo_is_saved_not_live = False
    st.session_state.demo_saved_fallback = None
    st.session_state.complaint_draft_text = safe_text
    st.session_state.complaint_textarea = safe_text
    st.session_state.selected_state = state
    st.session_state.sidebar_state_select = state
    st.session_state.case.category = pack_id
    st.session_state.case.complaint_text = safe_text
    st.session_state.case.redacted_text = safe_text
    reset_wizard(st.session_state, pack_id)
    clear_analysis_state(st.session_state)
    st.session_state.sidebar_cat_select = pack_id
    st.session_state.category_select = pack_id

    seg = segment_pages([(1, safe_text)])
    clauses = (
        seg.clauses
        if seg.ok and seg.clauses
        else [
            ClauseSegment(
                index=1,
                page=1,
                heading="Synthetic sample contract",
                text=safe_text,
                word_count=len(safe_text.split()),
            )
        ]
    )
    st.session_state.uploaded_contract_text = f"[Page 1]\n{safe_text}"
    st.session_state.uploaded_clauses = clauses
    st.session_state.unassessed_clauses = clauses[MAX_CLAUSE_ANALYSIS_COUNT:]

    pack = _get_active_pack(pack_id)
    primary_issue = clauses[0].text if clauses else safe_text
    demo_case = Case(
        category=pack_id,
        language=st.session_state.selected_lang,
        complaint_text=primary_issue,
        redacted_text=primary_issue,
    )
    answers = WizardAnswers(category=pack_id, completed=True, confirmed=True)
    st.session_state.case.wizard_answers = answers

    pipe_res = run_case(
        case=demo_case,
        answers=answers,
        state=state,
        verifier_enabled=bool(st.session_state.verifier_enabled),
        classification_confirmed=True,
        preferred_model=st.session_state.selected_model,
    )
    findings = (
        analyze_contract_clauses(
            clauses=clauses,
            pack_config=pack,
            state=state,
            lang=st.session_state.selected_lang,
            verifier_enabled=bool(st.session_state.verifier_enabled),
            preferred_model=st.session_state.selected_model,
        )
        if pack is not None
        else []
    )
    st.session_state.case_pipeline_result = pipe_res
    st.session_state.clause_findings = findings

    if pipe_res.status in ("ok", "guided"):
        save_demo_result(demo_name, pipe_res, findings=findings)
    else:
        saved = load_saved_demo_result(demo_name)
        if saved is not None:
            st.session_state.demo_saved_fallback = saved


def _handle_tts_preview(lang_code: str) -> None:
    spec = get_language(lang_code)
    _handle_tts_preview_text(spec["preview_text"], lang_code)


def _handle_tts_preview_text(text: str, lang_code: str) -> None:
    audio_bytes, fallback_notice = try_speak(
        text,
        lang=lang_code,
        voice_enabled=bool(st.session_state.voice_enabled),
    )
    if audio_bytes:
        st.session_state.active_audio_bytes = audio_bytes
        st.session_state.audio_autoplay_pending = True
        st.session_state.last_voice_notice = ""
    else:
        st.session_state.active_audio_bytes = None
        st.session_state.audio_autoplay_pending = False
        st.session_state.last_voice_notice = fallback_notice or VOICE_UNAVAILABLE_MESSAGE


def _render_global_audio(audio_slot: object) -> None:
    """Render audio player globally across all screens; autoplays when triggered."""
    audio_bytes = st.session_state.get("active_audio_bytes")
    autoplay = bool(st.session_state.get("audio_autoplay_pending", False))
    notice = str(st.session_state.get("last_voice_notice") or "")

    with audio_slot.container():  # type: ignore[attr-defined]
        if audio_bytes:
            st.audio(audio_bytes, format="audio/wav", autoplay=autoplay)
            st.session_state.audio_autoplay_pending = False
        elif notice:
            st.warning(notice)


def _run_urgent_check(text: str, lang_code: str) -> bool:
    result = check_urgent_safety(text, lang=lang_code)
    if result.triggered:
        trigger_urgent_stop(st.session_state)
        st.session_state.urgent_result = result
        st.session_state.urgent_acknowledged = False
        st.session_state.case.urgent_triggered = True
        st.session_state.case.urgent_keywords = result.matched_keywords
        return True
    return False


def _ingest_uploaded_bytes(filename: str, raw_data: bytes) -> bool:
    ext = Path(filename).suffix.lower()
    parsed = (
        ocr_image(filename, raw_data)
        if ext in IMAGE_EXTENSIONS
        else parse_document(filename, raw_data)
    )
    if not parsed.readable:
        st.error(parsed.error or "No readable text found")
        return False

    if st.session_state.redaction_enabled:
        safe_doc_text, counts = redact_pii(parsed.formatted_text)
        safe_pages = [(p, redact_pii(txt)[0]) for p, txt in parsed.pages]
    else:
        safe_doc_text = parsed.formatted_text
        counts = {"aadhaar": 0, "phone": 0, "email": 0, "pan": 0}
        safe_pages = parsed.pages

    seg_result = segment_pages(safe_pages)
    if not seg_result.ok:
        st.error(seg_result.error or "No readable text found")
        return False

    st.session_state.uploaded_contract_text = safe_doc_text
    st.session_state.uploaded_clauses = seg_result.clauses
    st.session_state.clause_findings = []
    st.session_state.unassessed_clauses = seg_result.clauses[MAX_CLAUSE_ANALYSIS_COUNT:]
    st.session_state.uploaded_doc_summary = {
        "filename": filename,
        "pages": len(parsed.pages),
        "redaction_counts": counts,
        "clauses": len(seg_result.clauses),
    }
    if seg_result.notice:
        st.info(seg_result.notice)
    st.success(f"Parsed {len(parsed.pages)} page(s) and {len(seg_result.clauses)} clause segment(s).")
    return True


def _render_sidebar(active_pack: PackConfig | None = None) -> None:
    with st.sidebar:
        st.markdown(f'<div class="cs-logo">{APP_NAME}</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="cs-sb-muted" style="margin-bottom:24px;">{APP_TAGLINE}</div>',
            unsafe_allow_html=True,
        )
        chosen_page = st.radio(
            "Navigation",
            options=list(NAV_PAGES),
            key="sidebar_nav_radio",
            on_change=_sync_nav_change,
            label_visibility="collapsed",
        )
        st.session_state.active_page = chosen_page
        st.markdown("<div style='height:32px;'></div>", unsafe_allow_html=True)
        status_pill(STATUS_PILL_TEXT)
        footer_note = f" {active_pack.coverage_note}" if active_pack and active_pack.coverage_note else ""
        st.markdown(
            f'<div class="cs-sb-footer">{DISCLAIMER_TEXT}{footer_note}</div>',
            unsafe_allow_html=True,
        )


def _render_case_settings(active_pack: PackConfig | None) -> PackConfig | None:
    st.markdown("**Case Settings**")

    # Contract type (changing clears findings & chat)
    all_packs = load_all_packs()
    cat_keys = list(all_packs.keys()) or list(CATEGORIES.keys())
    sb_cat = st.selectbox(
        "Contract / Problem Type",
        options=cat_keys,
        format_func=lambda k: all_packs[k].label if k in all_packs else str(CATEGORIES.get(k, {}).get("label", k)),
        key="sidebar_cat_select",
        on_change=_sync_category_change,
        args=("sidebar_cat_select",),
    )
    active_pack = _get_active_pack(sb_cat) or active_pack

    # State selector ONLY if uses_state_law (changing clears findings & chat)
    if active_pack is not None and active_pack.uses_state_law:
        state_opts = ["Other", "AP"]
        sb_state = st.selectbox(
            "State / Jurisdiction",
            options=state_opts,
            key="sidebar_state_select",
        )
        if sb_state != st.session_state.selected_state:
            st.session_state.selected_state = sb_state
            clear_analysis_state(st.session_state)
            st.rerun()
    else:
        st.session_state.selected_state = "Other"

    # Language picker (changing clears findings & chat)
    lang_codes = list(LANGUAGES.keys())
    st.selectbox(
        "Language",
        options=lang_codes,
        format_func=lambda c: f"{LANGUAGES[c]['native_name']} ({c})",
        key="sidebar_lang_select",
        on_change=_sync_language_change,
        args=("sidebar_lang_select",),
    )

    # Model selector (Auto or specific model) — NO API key input
    model_opts = ["Auto"] + [m for _, m in LLM_FALLBACK_CHAIN]
    m_idx = (
        model_opts.index(st.session_state.selected_model)
        if st.session_state.selected_model in model_opts
        else 0
    )
    st.session_state.selected_model = st.selectbox(
        "Model",
        options=model_opts,
        index=m_idx,
        key="sidebar_model_select",
    )

    st.session_state.verifier_enabled = st.toggle(
        "Citation verifier",
        value=bool(st.session_state.verifier_enabled),
        key="sidebar_verifier_toggle",
    )
    st.session_state.redaction_enabled = st.toggle(
        "Auto PII redaction",
        value=bool(st.session_state.redaction_enabled),
        key="sidebar_redaction_toggle",
    )
    st.session_state.voice_enabled = st.toggle(
        "Voice on / off",
        value=bool(st.session_state.voice_enabled),
        key="sidebar_voice_toggle",
    )

    if active_pack is not None:
        if active_pack.coverage_level == "guided":
            st.warning(f"No verified law loaded\n\n{active_pack.coverage_note}")
            for missing_file in active_pack.missing_documents:
                st.caption(missing_document_notice(missing_file))
        elif active_pack.coverage_note:
            st.caption(active_pack.coverage_note)

    return active_pack


def _render_topbar(active_pack: PackConfig | None) -> PackConfig | None:
    c_title, c_a11y, c_set, c_theme = st.columns(
        [2.35, 1.9, 1.65, 1.4], vertical_alignment="center"
    )
    with c_title:
        st.markdown(
            f'<div class="cs-topbar-title">{st.session_state.active_page}</div>',
            unsafe_allow_html=True,
        )
        coverage_badge(active_pack.coverage_level if active_pack else "guided")
    with c_a11y:
        with st.popover("Aa  Accessibility", use_container_width=True):
            st.radio(
                "Text size",
                list(TEXT_SCALES),
                key="text_scale_label",
                horizontal=True,
            )
            st.toggle("High contrast", key="high_contrast")
            st.caption("Reduced motion follows your device setting.")
    with c_set:
        with st.popover("Case settings", use_container_width=True):
            active_pack = _render_case_settings(active_pack)
    with c_theme:
        is_dark = st.session_state.theme == "dark"
        st.button(
            "☀️ Light" if is_dark else "🌙 Dark",
            key="theme_toggle_btn",
            use_container_width=True,
            on_click=toggle_theme,
        )
    return active_pack


def _render_global_banners() -> None:
    if not st.session_state.wizard_submitted or st.session_state.clause_findings:
        draft_banner(
            "DRAFT — Intake & Review In Progress",
            "Outputs are unconfirmed draft guidance until reviewed with a qualified lawyer.",
        )

    urgent_res = st.session_state.get("urgent_result")
    if urgent_res is not None and urgent_res.triggered and not st.session_state.urgent_acknowledged:
        urgent_banner(
            title="URGENT SAFETY STOP — Contact Police (112) or Legal Aid (15100) First",
            local_message=urgent_res.local_message,
            english_message=urgent_res.english_message,
            helplines=urgent_res.helplines,
        )
        listen_button(
            text=spoken_urgent_notice(urgent_res, lang=st.session_state.selected_lang),
            lang=st.session_state.selected_lang,
            key="urgent_listen_btn",
            label="Listen to Helpline Notice",
            on_listen=_handle_tts_preview_text,
        )
        u1, u2, _ = st.columns([1.6, 1.5, 3])
        with u1:
            if st.button("I am safe — Continue", key="urgent_continue_btn"):
                st.session_state.urgent_acknowledged = True
                st.session_state.voice_state = "waiting"
                st.rerun()
        with u2:
            if st.button("Clear & Reset", key="urgent_reset_btn", type="secondary"):
                st.session_state.urgent_result = None
                st.session_state.complaint_draft_text = ""
                stop_all_audio(st.session_state)
                st.rerun()


def _render_home(active_pack: PackConfig | None) -> None:
    language_picker(
        selected_code=st.session_state.selected_lang,
        key="home_lang_picker",
        on_preview=_handle_tts_preview,
        on_change=_sync_language_change,
        on_change_args=("home_lang_picker",),
    )

    if st.session_state.voice_consent_choice == "unset":
        provider_name = get_configured_voice_provider() or "Sarvam (when configured)"
        draft_banner(
            "Voice Privacy & Consent",
            f"Voice is processed by {provider_name}. Audio stays in memory only and is never saved to disk. Continue?",
        )
        c1, c2, _ = st.columns([1.4, 1.4, 3])
        with c1:
            if st.button("Continue with Voice", key="consent_voice_btn", use_container_width=True):
                st.session_state.voice_consent_granted = True
                st.session_state.voice_consent_choice = "voice"
                st.rerun()
        with c2:
            if st.button("Text-Only Mode", key="consent_text_btn", type="secondary", use_container_width=True):
                st.session_state.voice_consent_granted = False
                st.session_state.voice_consent_choice = "text_only"
                st.session_state.voice_enabled = False
                st.rerun()

    hero(
        title="Understand your legal problem, in your own language.",
        subtitle=(
            "Speak or type what happened. ClauseSense guides you step by step, "
            "masks personal identifiers before any server call, and checks urgent "
            "safety first."
        ),
        eyebrow="ClauseSense India · Guided Legal Intake",
    )

    cat_keys = list(CATEGORIES.keys())
    st.selectbox(
        "Step 1 — Choose your problem category",
        options=cat_keys,
        format_func=lambda k: str(CATEGORIES[k]["label"]),
        key="category_select",
        on_change=_sync_category_change,
        args=("category_select",),
    )

    if active_pack is not None and active_pack.coverage_level == "guided":
        st.caption(f"Guided pack: {active_pack.coverage_note}")

    with st.container(border=True):
        col_mic, col_txt = st.columns([1, 2.2])

        with col_mic:
            mic_disabled = not bool(st.session_state.voice_enabled) or (
                st.session_state.voice_consent_choice == "text_only"
            )
            if mic_button(
                label="Speak Your Complaint",
                disabled=mic_disabled,
                key="home_mic_btn",
                helper_text=(
                    "Text-only mode active."
                    if mic_disabled
                    else f"Turn state: {st.session_state.voice_state}"
                ),
            ):
                if st.session_state.voice_consent_choice == "unset":
                    st.warning("Please choose 'Continue with Voice' or 'Text-Only Mode' above first.")
                else:
                    begin_listening(st.session_state)
                    st.session_state.show_mic_capture = True

            if st.session_state.show_mic_capture and not mic_disabled:
                if hasattr(st, "audio_input"):
                    audio_file = st.audio_input("Record voice note (in-memory only)", key="mic_audio_input")
                else:
                    audio_file = None
                    st.info("In-browser microphone capture requires Streamlit >=1.40; please type below.")
                if audio_file is not None:
                    raw_bytes = audio_file.getvalue()
                    routed = route_voice_input(
                        raw_bytes,
                        lang=st.session_state.selected_lang,
                        voice_enabled=bool(st.session_state.voice_enabled),
                    )
                    stop_all_audio(st.session_state)
                    if routed.ok and routed.transcript is not None:
                        st.session_state.complaint_draft_text = routed.transcript.text
                        st.success("Voice transcribed and PII redacted in memory.")
                    else:
                        st.warning(routed.notice or VOICE_UNAVAILABLE_MESSAGE)

        with col_txt:
            complaint_val = st.text_area(
                "Describe what happened (any of the 13 supported languages)",
                height=145,
                placeholder="Example: My landlord has not returned my security deposit after I vacated...",
                key="complaint_textarea",
            )
            st.session_state.complaint_draft_text = complaint_val

            d1, d2, d3 = st.columns(3)
            with d1:
                st.button(
                    "Rental demo",
                    key="demo_rental_btn",
                    type="secondary",
                    use_container_width=True,
                    on_click=_run_demo_pipeline,
                    args=("rental", "tenancy", "AP"),
                )
            with d2:
                st.button(
                    "Loan demo",
                    key="demo_loan_btn",
                    type="secondary",
                    use_container_width=True,
                    on_click=_run_demo_pipeline,
                    args=("loan", "banking", "Other"),
                )
            with d3:
                st.button(
                    "Consumer demo",
                    key="demo_consumer_btn",
                    type="secondary",
                    use_container_width=True,
                    on_click=_run_demo_pipeline,
                    args=("consumer", "consumer", "Other"),
                )

            d4, d5, d6 = st.columns(3)
            with d4:
                st.button(
                    "Contract demo",
                    key="demo_contract_btn",
                    type="secondary",
                    use_container_width=True,
                    on_click=_run_demo_pipeline,
                    args=("contract", "contracts", "Other"),
                )
            with d5:
                st.button(
                    "Criminal demo",
                    key="demo_criminal_btn",
                    type="secondary",
                    use_container_width=True,
                    on_click=_run_demo_pipeline,
                    args=("criminal", "criminal", "Other"),
                )
            with d6:
                st.button(
                    "General demo",
                    key="demo_general_btn",
                    type="secondary",
                    use_container_width=True,
                    on_click=_run_demo_pipeline,
                    args=("general", "other", "Other"),
                )

            if st.session_state.get("active_demo_name"):
                st.caption("Synthetic sample contract (loaded as Page 1 and run through the live pipeline).")
                with st.expander("View contract text", expanded=False):
                    st.text(st.session_state.uploaded_contract_text or st.session_state.complaint_draft_text)

                demo_pipe = st.session_state.get("case_pipeline_result")
                if demo_pipe is not None:
                    if st.session_state.get("demo_is_saved_not_live") and st.session_state.get("demo_saved_fallback"):
                        saved_ts = st.session_state.demo_saved_fallback["saved_at"]
                        st.warning(f"Saved result from {saved_ts}, not live")
                    st.markdown(f"**Pipeline status:** `{demo_pipe.status}` · **Coverage:** `{demo_pipe.coverage}`")
                    if demo_pipe.answer and demo_pipe.answer.summary:
                        st.markdown(demo_pipe.answer.summary)
                    elif demo_pipe.reason:
                        st.info(demo_pipe.reason)

                saved_fb = st.session_state.get("demo_saved_fallback")
                if saved_fb is not None and not st.session_state.get("demo_is_saved_not_live"):
                    saved_ts = saved_fb.get("saved_at", "unknown time")
                    st.button(
                        f"Load saved result (Saved result from {saved_ts}, not live)",
                        key="load_saved_demo_btn",
                        type="secondary",
                        on_click=_load_saved_demo_callback,
                        args=(saved_fb,),
                    )

            if st.button("Start / Update Complaint Intake", key="submit_complaint_btn"):
                if _run_urgent_check(complaint_val, st.session_state.selected_lang):
                    st.rerun()
                routed_txt = route_text_input(complaint_val, lang=st.session_state.selected_lang)
                if routed_txt.ok and routed_txt.transcript is not None:
                    st.session_state.case.complaint_text = complaint_val
                    st.session_state.case.redacted_text = routed_txt.transcript.text
                    st.session_state.case.voice_turns.append(
                        VoiceTurn(
                            turn_index=len(st.session_state.case.voice_turns),
                            role="user",
                            text=routed_txt.transcript.text,
                            lang=routed_txt.transcript.lang,
                            state="confirmed",
                            confirmed=True,
                            transcript=routed_txt.transcript,
                        )
                    )
                    st.success("Complaint captured (PII masked before processing). Continue with the guided questions below.")
                else:
                    st.warning(routed_txt.notice or "Please describe your issue.")

    with st.expander("Optional: Upload a contract, notice, or photo (PDF, DOCX, TXT, JPG/PNG/WEBP)", expanded=False):
        uploaded = st.file_uploader(
            "Choose a file (processed in memory)",
            type=["pdf", "docx", "txt", "jpg", "jpeg", "png", "webp"],
            key="home_file_uploader",
        )
        if uploaded is not None:
            if _ingest_uploaded_bytes(uploaded.name, uploaded.getvalue()):
                st.text_area(
                    "Page-numbered extracted text (PII masked)",
                    value=st.session_state.uploaded_contract_text,
                    height=180,
                    key="parsed_doc_preview",
                )

    st.subheader("Step 2 — Guided Intake Questions")
    active_q = get_active_question(st.session_state, lang=st.session_state.selected_lang)

    if active_q is not None and not st.session_state.wizard_submitted:
        activity_row(
            role=f"Question {active_q['id'].upper()}",
            text=active_q["spoken_prompt"],
            status=active_q["locale"],
        )
        listen_button(
            text=active_q["spoken_prompt"],
            lang=st.session_state.selected_lang,
            key=f"listen_{active_q['id']}",
            label="Listen to Question",
            on_listen=_handle_tts_preview_text,
        )

        pending = str(st.session_state.get("pending_readback", ""))
        if pending:
            draft_banner(
                "Readback Confirmation",
                f'I heard: "{pending}". Is that right?',
            )
            rc1, rc2, _ = st.columns([1.2, 1.2, 3])
            with rc1:
                if st.button("Yes, Confirm", key="rb_confirm_btn", use_container_width=True):
                    confirm_current_readback(st.session_state, lang=st.session_state.selected_lang)
                    st.rerun()
            with rc2:
                if st.button("No, Re-enter", key="rb_retry_btn", type="secondary", use_container_width=True):
                    retry_current_readback(st.session_state, lang=st.session_state.selected_lang)
                    st.rerun()

        wiz_input = st.text_input(
            "Your answer (or type 'next', 'back', 'repeat', 'submit')",
            key=f"wiz_input_{active_q['id']}",
        )
        w1, w2, w3 = st.columns([1.5, 1, 1])
        with w1:
            if st.button("Send Answer", key="wiz_send_btn", use_container_width=True):
                if _run_urgent_check(wiz_input, st.session_state.selected_lang):
                    st.rerun()
                res = submit_wizard_step(
                    st.session_state,
                    wiz_input,
                    lang=st.session_state.selected_lang,
                    require_readback=True,
                )
                if res["status"] == "empty":
                    st.warning(str(res["message"]))
                else:
                    st.rerun()
        with w2:
            if st.button("Back", key="wiz_back_btn", type="secondary", use_container_width=True):
                submit_wizard_step(st.session_state, "back", lang=st.session_state.selected_lang)
                st.rerun()
        with w3:
            if st.button("Skip / Next", key="wiz_next_btn", type="secondary", use_container_width=True):
                submit_wizard_step(st.session_state, "next", lang=st.session_state.selected_lang)
                st.rerun()

    elif not st.session_state.wizard_submitted:
        draft_banner(
            "Confirm Intake Submission",
            "All guided questions are complete. Please confirm before saving your structured intake.",
        )
        if st.button("Confirm & Finish Intake", key="wiz_final_confirm_btn"):
            answers = finalize_wizard_submission(
                st.session_state,
                confirmed=True,
                free_text=st.session_state.case.redacted_text,
            )
            st.session_state.case.wizard_answers = answers
            st.rerun()
    else:
        st.success("Intake confirmed and saved in session. Open **Case Answer** or **Findings** from the sidebar.")
        st.json(st.session_state.case.wizard_answers.model_dump())
        if st.button("Start Another Intake", key="wiz_restart_btn", type="secondary"):
            clear_analysis_state(st.session_state)
            reset_wizard(st.session_state, st.session_state.wizard_category)
            st.rerun()

    st.markdown("<div style='height:24px;'></div>", unsafe_allow_html=True)
    c_left, c_mid, c_right = st.columns(3)
    with c_left:
        feature_card(
            "13 Indian Languages",
            "Tap or speak across 13 Indian languages with readback confirmation and clean text fallback.",
            badge="Voice + Text",
        )
    with c_mid:
        feature_card(
            "Clause-by-Clause Review",
            "Upload a contract on Home or Findings to get threshold-gated citations, Dashboard counts, and an Action Plan.",
            badge="Verified RAG",
        )
    with c_right:
        feature_card(
            "Urgent Safety First",
            "Threats, violence, arrest, self-harm, or imminent hearings halt drafting and direct to Police (112) & NALSA (15100).",
            badge="Safety Gate",
        )


def _render_findings(active_pack: PackConfig | None) -> None:
    hero(
        title="Findings",
        subtitle=(
            "Sequential clause-by-clause review (max 30 clauses). High and review items "
            "require both a contract page and a verified law citation."
        ),
        eyebrow="ClauseSense India · Contract Review",
    )

    if active_pack is None:
        st.error("Active category pack could not be loaded.")
        return

    urgent_res = st.session_state.get("urgent_result")
    if urgent_res is not None and urgent_res.triggered and not st.session_state.urgent_acknowledged:
        st.error("Urgent safety trigger active — contact Police (112) or NALSA (15100) before reviewing clauses.")
        return

    clauses: list[ClauseSegment] = list(st.session_state.get("uploaded_clauses") or [])
    if not clauses:
        st.info("Upload a contract (PDF, DOCX, TXT, or image) to run sequential clause analysis.")
        up_file = st.file_uploader(
            "Upload contract for Findings",
            type=["pdf", "docx", "txt", "jpg", "jpeg", "png", "webp"],
            key="findings_file_uploader",
        )
        if up_file is not None and _ingest_uploaded_bytes(up_file.name, up_file.getvalue()):
            st.rerun()
        return

    st.caption(f"{len(clauses)} clause(s) segmented (up to {MAX_CLAUSE_ANALYSIS_COUNT} analyzed sequentially).")
    if st.button("Analyze Clauses", key="run_clauses_btn"):
        progress_bar = st.progress(0.0, text="Starting clause analysis...")

        def _on_progress(cur: int, total: int) -> None:
            pct = cur / max(total, 1)
            progress_bar.progress(pct, text=f"Analyzing clause {cur} of {total}...")

        findings = analyze_contract_clauses(
            clauses=clauses,
            pack_config=active_pack,
            state=st.session_state.selected_state,
            lang=st.session_state.selected_lang,
            verifier_enabled=bool(st.session_state.verifier_enabled),
            progress_callback=_on_progress,
            preferred_model=st.session_state.selected_model,
        )
        st.session_state.clause_findings = findings
        st.session_state.unassessed_clauses = clauses[MAX_CLAUSE_ANALYSIS_COUNT:]
        st.rerun()

    findings = list(st.session_state.get("clause_findings") or [])
    if not findings:
        st.caption("Click **Analyze Clauses** to inspect each clause against the active pack.")
        return

    for fnd in findings:
        finding_row(
            fnd,
            on_listen=_handle_tts_preview_text,
            lang=st.session_state.selected_lang,
            key_prefix="fnd_row",
        )
        finding_expand(fnd, lang=st.session_state.selected_lang)


def _render_dashboard(active_pack: PackConfig | None) -> None:
    hero(
        title="Dashboard",
        subtitle="Risk and statutory-source counts computed strictly in code (zero LLM calls).",
        eyebrow="ClauseSense India · Summary Metrics",
    )
    if not (st.session_state.get("clause_findings")):
        with st.container(border=True):
            st.markdown("### Start your first case")
            st.caption("Tell us what happened, or upload a contract for a clause-by-clause review.")
            c1, c2 = st.columns(2)
            c1.button(
                "Start a new case",
                type="primary",
                key="dash_start",
                on_click=_go_to,
                args=("Home / Intake",),
                use_container_width=True,
            )
            c2.button(
                "Upload a contract",
                key="dash_upload",
                on_click=_go_to,
                args=("Findings",),
                use_container_width=True,
            )
        return

    findings = list(st.session_state.get("clause_findings") or [])
    clauses = list(st.session_state.get("uploaded_clauses") or [])
    metrics = compute_dashboard_metrics(findings, total_clauses=len(clauses) or len(findings))

    risk_counts = metrics["risk_counts"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("High risk", int(risk_counts["high"]))  # type: ignore[index]
    c2.metric("Review", int(risk_counts["review"]))  # type: ignore[index]
    c3.metric("Low risk", int(risk_counts["low"]))  # type: ignore[index]
    c4.metric("No evidence", int(risk_counts["no_evidence"]))  # type: ignore[index]

    guided_count = int(risk_counts["guided"])  # type: ignore[index]
    if guided_count > 0:
        st.caption(f"Guided items: {guided_count} (No verified law loaded)")
    st.caption(
        f"Note: `no_evidence` means **{NO_EVIDENCE_LABEL}**; "
        "guided items mean **No verified law loaded**."
    )
    if active_pack is not None and active_pack.coverage_level == "guided":
        draft_banner("No verified law loaded", active_pack.coverage_note)

    st.subheader("Counts by Law Source")
    source_counts = metrics["source_counts"]
    if not source_counts:
        st.caption("No clause findings recorded yet. Run analysis on the **Findings** screen.")
    else:
        for src_name, count in source_counts.items():  # type: ignore[attr-defined]
            activity_row(role="Source", text=str(src_name), status=f"{count} clause(s)")


def _render_ask(active_pack: PackConfig | None) -> None:
    hero(
        title="Ask",
        subtitle=(
            "Threshold-gated follow-up Q&A over your uploaded contract and retrieved law "
            "passages. Remembers your last 4 turns."
        ),
        eyebrow="ClauseSense India · Grounded Follow-Up",
    )
    if active_pack is None:
        st.error("Active category pack could not be loaded.")
        return

    contract_chunks = [
        {"page": c.page, "text": c.text}
        for c in (st.session_state.get("uploaded_clauses") or [])
    ]

    history = list(st.session_state.get("ask_history") or [])
    for turn in history[-4:]:
        cites = f" Citations: {', '.join(turn.citations)}" if turn.citations else ""
        model_tag = f"Model: {turn.model_used}" if turn.model_used else ""
        activity_row(role=turn.role, text=f"{turn.text}{cites}", status=model_tag)

    spoken_audio = None
    if st.session_state.voice_enabled and hasattr(st, "audio_input"):
        spoken_audio = st.audio_input("Optional: speak your follow-up question", key="ask_audio_input")

    q_text = st.text_input(
        "Ask a follow-up question",
        placeholder="Example: What does my contract say about security deposit return?",
        key="ask_question_input",
    )
    if st.button("Ask Question", key="ask_submit_btn"):
        audio_bytes = spoken_audio.getvalue() if spoken_audio is not None else None
        res = ask_followup(
            question=q_text,
            pack_id=active_pack.pack_id,
            contract_chunks=contract_chunks,
            history=history,
            state=st.session_state.selected_state,
            lang=st.session_state.selected_lang,
            verifier_enabled=bool(st.session_state.verifier_enabled),
            voice_enabled=bool(st.session_state.voice_enabled),
            audio_bytes=audio_bytes,
            preferred_model=st.session_state.selected_model,
        )
        st.session_state.ask_history = res["history"]
        st.session_state.ask_last_result = res
        if res.get("audio_bytes"):
            st.session_state.active_audio_bytes = res["audio_bytes"]
            st.session_state.audio_autoplay_pending = True
        st.rerun()

    last_ask = st.session_state.get("ask_last_result")
    if last_ask is not None:
        st.markdown(f"**Status:** `{last_ask['status']}` | **Model:** `{last_ask.get('model_used') or 'N/A'}`")
        if last_ask.get("answer"):
            st.markdown(str(last_ask["answer"]))
            listen_button(
                text=str(last_ask["answer"]),
                lang=st.session_state.selected_lang,
                key="ask_listen_btn",
                label="Listen to Answer",
                on_listen=_handle_tts_preview_text,
            )
        if last_ask.get("voice_notice"):
            st.warning(str(last_ask["voice_notice"]))
        if last_ask.get("citations"):
            st.markdown(f"**Citations:** {', '.join(last_ask['citations'])}")
        ctx_list = last_ask.get("retrieved_context") or []
        if ctx_list:
            with st.expander("Retrieved Context", expanded=False):
                for ch in ctx_list:
                    activity_row(
                        role=f"{ch.doc} · p.{ch.page} · {ch.jurisdiction}",
                        text=f"{ch.section} — {ch.text[:240]}",
                        status="Retrieved",
                    )


def _render_rule_library() -> None:
    hero(
        title="Rule Library",
        subtitle=(
            "Browse category packs, statutory sources, jurisdiction coverage, and "
            "section-indexed legal texts — no document upload or LLM required."
        ),
        eyebrow="ClauseSense India · Verified Law Registry",
    )

    pack_keys = list(CATEGORIES.keys())
    cur_pack = st.session_state.wizard_category
    pack_idx = pack_keys.index(cur_pack) if cur_pack in pack_keys else 0
    selected_pack_id = st.selectbox(
        "Category Pack",
        options=pack_keys,
        index=pack_idx,
        format_func=lambda k: str(CATEGORIES[k]["label"]),
        key="library_pack_select",
    )

    pack = _get_active_pack(selected_pack_id)
    if pack is None:
        st.error(f"Could not load pack configuration for '{selected_pack_id}'.")
        return

    coverage_badge(pack.coverage_level)
    if pack.coverage_level == "guided":
        draft_banner("No verified law loaded", pack.coverage_note)
    else:
        st.info(pack.coverage_note)

    st.subheader("Referenced Documents")
    doc_rows = list_library_documents(selected_pack_id)
    if not doc_rows:
        st.caption("No statutory PDFs are assigned to this pack.")
    else:
        for row in doc_rows:
            if not row["exists"]:
                st.warning(str(row["missing_message"]))
            activity_row(
                role=f"{row['jurisdiction']} · {row['file']}",
                text=(
                    f"{row['doc_name']} | Source: {row['source_url']} | "
                    f"Last verified: {row['last_verified']} | "
                    f"Note: {row['applicability_note']}"
                ),
                status="Loaded" if row["exists"] else "Missing",
            )

    proc = get_procedure_summary(selected_pack_id)
    with st.expander("Procedural Guidance (from procedure.json)", expanded=False):
        if not proc["has_verified_procedure"]:
            st.info(str(proc["gap_notice"]))
        else:
            st.json(proc)

    st.subheader("Indexed Sections & Full-Text Search")
    col_q, col_j = st.columns([3, 1])
    with col_q:
        search_q = st.text_input(
            "Search sections or text",
            placeholder="Search by keyword (e.g., deposit, notice, NBFC, interest)...",
            key="library_search_input",
        )
    with col_j:
        jur_filter = st.selectbox(
            "Jurisdiction",
            options=["All", "central", "AP"],
            key="library_jur_filter",
        )

    has_loaded_docs = any(bool(r["exists"]) for r in doc_rows)
    if not has_loaded_docs:
        st.caption("No indexed sections available because no PDFs are loaded for this pack.")
        return

    with st.spinner("Loading section text..."):
        chunks = load_or_extract_chunks(selected_pack_id)

    idx_cached = is_index_cached(selected_pack_id)
    idx_col1, idx_col2 = st.columns([2.2, 1.4])
    with idx_col1:
        st.caption(
            f"Embeddings index status: {'Cached on disk' if idx_cached else 'Not embedded yet (section browser ready)'}."
        )
    with idx_col2:
        if st.button("Build Embeddings Index", key="build_embed_idx_btn", type="secondary", use_container_width=True):
            with st.spinner("Building all-MiniLM-L6-v2 embeddings index..."):
                built = build_or_load_index(selected_pack_id)
                st.success(f"Index ready ({len(built.chunks)} chunks).")

    if search_q.strip() or jur_filter != "All":
        matched_chunks = search_library(
            selected_pack_id,
            query=search_q,
            jurisdiction_filter=jur_filter,
        )
        st.caption(f"Showing {min(len(matched_chunks), 30)} of {len(matched_chunks)} matching chunk(s).")
        for ch in matched_chunks[:30]:
            activity_row(
                role=f"{ch.doc} · Page {ch.page} · {ch.jurisdiction}",
                text=(
                    f"{ch.section} — {ch.text[:280]} "
                    f"(Source: {ch.source_url or 'Not verified'} | "
                    f"Last verified: {ch.last_verified or 'Not verified'} | "
                    f"Note: {ch.applicability_note or 'Not specified'})"
                ),
                status=f"{ch.word_count}w",
            )
    else:
        sections = list_pack_sections(selected_pack_id)
        st.caption(f"{len(sections)} indexed section(s) across {len(chunks)} chunk(s).")
        for sec in sections[:30]:
            activity_row(
                role=f"{sec['doc']} · Page {sec['page']} · {sec['jurisdiction']}",
                text=(
                    f"{sec['section']} — {sec['preview']} "
                    f"(Source: {sec['source_url']} | Last verified: {sec['last_verified']} | "
                    f"Note: {sec['applicability_note']})"
                ),
                status="Indexed",
            )


def _render_action_plan(active_pack: PackConfig | None) -> None:
    hero(
        title="Action Plan",
        subtitle=(
            "Prioritized next-step checklist (High then Review), missing contract topics, "
            "and Markdown download — built locally with zero LLM calls."
        ),
        eyebrow="ClauseSense India · Action Plan",
    )
    if active_pack is None:
        st.error("Active category pack could not be loaded.")
        return

    urgent_res = st.session_state.get("urgent_result")
    if urgent_res is not None and urgent_res.triggered and not st.session_state.urgent_acknowledged:
        st.error("Urgent safety trigger active — drafting and action plan skipped. Contact Police (112) or NALSA (15100) FIRST.")
        return

    findings = list(st.session_state.get("clause_findings") or [])
    full_text = str(st.session_state.get("uploaded_contract_text") or st.session_state.get("complaint_draft_text") or "")
    unassessed = list(st.session_state.get("unassessed_clauses") or [])

    plan = build_action_plan(
        findings=findings,
        pack_config=active_pack,
        full_contract_text=full_text,
        unassessed_clauses=unassessed,
        lang=st.session_state.selected_lang,
    )

    col_dl, col_listen, _ = st.columns([1.6, 1.4, 2])
    with col_dl:
        st.download_button(
            "Download Action Plan (.md)",
            data=str(plan["markdown"]),
            file_name=f"clausesense_{active_pack.pack_id}_action_plan.md",
            mime="text/markdown",
            key="download_action_plan_btn",
            use_container_width=True,
        )
    with col_listen:
        listen_button(
            text=str(plan["spoken_text"]),
            lang=st.session_state.selected_lang,
            key="action_plan_listen_btn",
            label="Listen to Plan",
            on_listen=_handle_tts_preview_text,
        )

    st.subheader("Priority Items (High then Review)")
    ordered = plan["ordered_items"]
    if not ordered:
        st.caption("No verified high or review findings yet.")
    else:
        for fnd in ordered:
            activity_row(
                role=f"{fnd.risk_level.upper()} · Clause {fnd.clause_index} (p.{fnd.clause_page or '?'})",
                text=f"{fnd.explanation} | Question: {fnd.suggested_question or 'Consult a lawyer.'}",
                status=f"{fnd.rule_doc}, {fnd.rule_section}",
            )

    st.subheader("Topics Not Detected")
    missing_topics = plan["topics_not_detected"]
    if not missing_topics:
        st.caption("All checklist topics were matched in the text.")
    else:
        for t in missing_topics:
            st.markdown(f"- `{t}`")

    st.subheader("Unassessed Clauses")
    unassessed_list = plan["unassessed_clauses"]
    if not unassessed_list:
        st.caption("None.")
    else:
        for u in unassessed_list:
            activity_row(role=f"Page {u['page']}", text=str(u["preview"]), status="Unassessed")

    _render_draft_section(active_pack)


def _render_draft_section(active_pack: PackConfig | None) -> None:
    if active_pack is None:
        return
    st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)
    st.subheader("Draft Notice / Complaint & Export")

    urgent_res = st.session_state.get("urgent_result")
    if urgent_res is not None and urgent_res.triggered and not st.session_state.urgent_acknowledged:
        st.error("Urgent safety stop active — drafting skipped. Contact Police (112) or NALSA (15100) FIRST.")
        return

    col_g1, col_g2 = st.columns([2, 1])
    with col_g1:
        sender_name = st.text_input("Your name (leave blank to keep [SENDER_NAME])", key="draft_sender_input")
    with col_g2:
        tidy_opt = st.checkbox("Polish facts with LLM (optional)", value=False, key="draft_tidy_chk")

    if st.button("Generate Draft", key="generate_draft_btn"):
        pipe_res = st.session_state.get("case_pipeline_result")
        cites = pipe_res.citations if pipe_res is not None else []
        try:
            draft = fill_draft(
                pack_id=active_pack.pack_id,
                answers=st.session_state.case.wizard_answers,
                lang=st.session_state.selected_lang,
                complaint_text=st.session_state.case.redacted_text or st.session_state.complaint_draft_text,
                sender_name=sender_name,
                citations=cites,
                tidy_with_llm=tidy_opt,
            )
            st.session_state.generated_draft = draft
            st.session_state.draft_readback_idx = 0
            st.session_state.draft_readback_repeat_prompt = False
            st.rerun()
        except UrgentDraftBlocked as exc:
            st.error(str(exc))

    draft = st.session_state.get("generated_draft")
    if draft is None:
        return

    draft_banner("Bilingual DRAFT Mark", draft.body.splitlines()[2] if len(draft.body.splitlines()) > 2 else "DRAFT")
    st.text_area("Draft Preview (missing fields stay [PLACEHOLDER])", value=draft.body, height=260, key="draft_preview_area")

    # Section-by-section TTS readback
    readback = translate_draft_for_readback(draft, target_lang=st.session_state.selected_lang)
    sections = readback["sections"]
    cur_idx = min(int(st.session_state.get("draft_readback_idx", 0)), max(len(sections) - 1, 0))

    st.markdown("**Section-by-Section Readback**")
    if sections:
        sec = sections[cur_idx]
        activity_row(
            role=f"Section {cur_idx + 1}/{len(sections)} · {sec['title']}",
            text=str(sec["text"]),
            status="DRAFT Mark" if sec["is_draft_mark"] else st.session_state.selected_lang,
        )
        rb1, rb2, rb3 = st.columns([1.2, 1.2, 1.2])
        with rb1:
            listen_button(
                text=str(sec["text"]),
                lang=st.session_state.selected_lang,
                key=f"draft_sec_listen_{cur_idx}",
                label="Speak Section",
                on_listen=_handle_tts_preview_text,
            )
        with rb2:
            if cur_idx + 1 < len(sections):
                if st.button("Next Section", key="draft_next_sec_btn", use_container_width=True):
                    st.session_state.draft_readback_idx = cur_idx + 1
                    st.rerun()
            else:
                if st.button("Finish Readback", key="draft_finish_rb_btn", use_container_width=True):
                    st.session_state.draft_readback_repeat_prompt = True
                    st.rerun()
        with rb3:
            if st.button("Restart Readback", key="draft_restart_rb_btn", type="secondary", use_container_width=True):
                st.session_state.draft_readback_idx = 0
                st.session_state.draft_readback_repeat_prompt = False
                st.rerun()

    if st.session_state.get("draft_readback_repeat_prompt"):
        st.info(str(readback["repeat_prompt"]))
        rp_reply = st.text_input("Reply yes or no (voice or text)", key="draft_repeat_reply_input")
        if st.button("Confirm Reply", key="draft_repeat_reply_btn"):
            decision = parse_read_again_reply(rp_reply, lang=st.session_state.selected_lang)
            if decision == "confirm":
                st.session_state.draft_readback_idx = 0
                st.session_state.draft_readback_repeat_prompt = False
                st.rerun()
            elif decision == "retry":
                st.session_state.draft_readback_repeat_prompt = False
                st.success("Draft readback finished.")

    # Exports (Markdown, DOCX, Plaintext) — every export carries bilingual DRAFT mark
    ex1, ex2, ex3 = st.columns(3)
    with ex1:
        st.download_button(
            "Download Markdown (.md)",
            data=export_markdown(draft, lang=st.session_state.selected_lang),
            file_name=f"clausesense_{active_pack.pack_id}_draft.md",
            mime="text/markdown",
            key="dl_draft_md",
            use_container_width=True,
        )
    with ex2:
        st.download_button(
            "Download Word (.docx)",
            data=export_docx(draft, lang=st.session_state.selected_lang),
            file_name=f"clausesense_{active_pack.pack_id}_draft.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            key="dl_draft_docx",
            use_container_width=True,
        )
    with ex3:
        st.download_button(
            "Download Plaintext (.txt)",
            data=export_plaintext(draft, lang=st.session_state.selected_lang),
            file_name=f"clausesense_{active_pack.pack_id}_draft.txt",
            mime="text/plain",
            key="dl_draft_txt",
            use_container_width=True,
        )


def _render_case_answer() -> None:
    hero(
        title="Case Answer",
        subtitle="Classification-confirmed, threshold-gated answer with verified statutory citations.",
        eyebrow="ClauseSense India · Case Guidance",
    )

    jurisdiction_choice = st.session_state.selected_state
    col_a, col_b = st.columns([1.5, 1.5])
    with col_a:
        if st.button("Suggest & Verify Category", key="case_suggest_btn", use_container_width=True):
            cls_res = suggest_category(
                st.session_state.case.redacted_text
                or st.session_state.case.complaint_text
                or st.session_state.complaint_draft_text,
            )
            st.session_state.case_classification = cls_res
            st.session_state.case_pipeline_result = None
            st.rerun()
    with col_b:
        if st.button("Run Case Answer", key="case_run_btn", use_container_width=True):
            cls_obj = st.session_state.get("case_classification")
            is_conf = bool(cls_obj.confirmed) if cls_obj is not None else True
            res = run_case(
                case=st.session_state.case,
                answers=st.session_state.case.wizard_answers,
                state=jurisdiction_choice,
                verifier_enabled=bool(st.session_state.verifier_enabled),
                classification_confirmed=is_conf,
                classification_result=cls_obj,
            )
            st.session_state.case_pipeline_result = res
            st.rerun()

    cls_obj = st.session_state.get("case_classification")
    if cls_obj is not None:
        if not cls_obj.supported:
            st.warning(
                f"Classification unavailable or unsupported ({cls_obj.reason}). "
                "Please use the selected category or consult legal aid (NALSA 15100)."
            )
        elif not cls_obj.confirmed:
            cat_label = str(
                CATEGORIES.get(cls_obj.suggested_category, {}).get("label", cls_obj.suggested_category)
            )
            draft_banner(
                "Confirm Suggested Category",
                f"Suggested category: {cat_label}. {cls_obj.reason}",
            )
            if st.button("Confirm Category & Generate Answer", key="confirm_cat_btn"):
                confirmed_cls = confirm_classification(cls_obj, confirmed=True)
                st.session_state.case_classification = confirmed_cls
                st.session_state.case_pipeline_result = run_case(
                    case=st.session_state.case,
                    answers=st.session_state.case.wizard_answers,
                    state=jurisdiction_choice,
                    verifier_enabled=bool(st.session_state.verifier_enabled),
                    classification_confirmed=True,
                    classification_result=confirmed_cls,
                )
                st.rerun()

    pipe_res = st.session_state.get("case_pipeline_result")
    if pipe_res is not None:
        cat_label = str(CATEGORIES.get(pipe_res.category, {}).get("label", pipe_res.category))
        activity_row(role="Classification", text=cat_label, status=pipe_res.status)
        coverage_badge(pipe_res.coverage)

        if pipe_res.answer is not None and pipe_res.answer.summary:
            st.markdown(pipe_res.answer.summary)
            listen_button(
                text=pipe_res.answer.summary,
                lang=st.session_state.selected_lang,
                key="case_answer_listen_btn",
                label="Listen to Answer",
                on_listen=_handle_tts_preview_text,
            )
        elif pipe_res.reason:
            st.info(pipe_res.reason)

        if pipe_res.citations:
            st.markdown("**Verified Citations**")
            for cit in pipe_res.citations:
                activity_row(
                    role=f"{cit.doc} · p.{cit.page or '?'} · {cit.jurisdiction}",
                    text=f"{cit.section} — {cit.excerpt} (Source: {cit.source_url or 'Not verified'})",
                    status="Verified",
                )
        else:
            st.caption("Citations: None (no_evidence or guided pack).")


def main() -> None:
    st.set_page_config(
        page_title=APP_NAME,
        page_icon="⚖️",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _init_app_state()
    inject_current_theme()

    active_pack = _get_active_pack(st.session_state.wizard_category)
    if active_pack is not None:
        st.session_state.case.coverage = active_pack.coverage_level

    _render_sidebar(active_pack)
    active_pack = _render_topbar(active_pack)
    _render_global_banners()
    audio_slot = st.empty()

    page = st.session_state.active_page
    if page == "Findings":
        _render_findings(active_pack)
    elif page == "Dashboard":
        _render_dashboard(active_pack)
    elif page == "Ask":
        _render_ask(active_pack)
    elif page == "Rule Library":
        _render_rule_library()
    elif page == "Action Plan":
        _render_action_plan(active_pack)
    elif page == "Case Answer":
        _render_case_answer()
        _render_draft_section(active_pack)
    else:
        _render_home(active_pack)

    _render_global_audio(audio_slot)


if __name__ == "__main__":
    main()
