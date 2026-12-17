# ClauseSense India

Voice-first multilingual legal problem guide built with **Python 3.11+** and **Streamlit**.

> **Disclaimer:** Not legal advice. Consult a lawyer or your District Legal Services Authority (NALSA Helpline: `15100`).

---

## Architecture Overview

- **Theme & UI (`theme/`):** Editorial light & dark themes driven strictly by `theme/palette.py` as the single source of truth (`.streamlit/config.toml` for light base; runtime CSS injection via `theme/loader.py` for dark mode).
- **13 Indian Languages (`language/`):** Registry of `en`, `hi`, `te`, `ta`, `kn`, `ml`, `mr`, `gu`, `bn`, `pa`, `or`, `as`, `ur` with Unicode script detection, normalization, glossary terms, `<=2`-sentence speakable chunking, and non-blocking Sarvam translation.
- **Voice Pipeline (`voice/`):** Memory-only `soundfile` audio I/O (raw audio never touches disk), Sarvam -> text-only STT/TTS fallback, localized voice commands, and non-overlapping turn-taking with `"I heard: ... Is that right?"` readback confirmation.
- **Media, Intake & Safety (`media/`, `intake/`, `safety/`):** In-memory PDF/DOCX/TXT/image validation and parsing, OCR support, local PII redaction (phone, email, PAN, Aadhaar) before any server call, clause segmentation, guided 5-question wizard, and pre-LLM urgent safety stop across all 13 scripts.
- **Knowledge & Retrieval (`knowledge/`, `packs/`, `laws/`):** Category packs, section-aware 170-word PDF chunking (`30` overlap, never crossing sections), `all-MiniLM-L6-v2` embeddings cached by SHA-256 hash, jurisdiction-first filtering (`AP` = central + AP; `Other` = central), per-pack similarity threshold gate, and zero-LLM Rule Library.
- **Grounded Answer Engine (`answer/`, `pipeline.py`):** Strict fallback router (`gemini-3.5-flash-lite` -> `gemini-3.8-flash` -> `gemma-4-26b-a4b-it` -> Groq `openai/gpt-oss-120b`), code-level whitespace-normalized citation substring verification, optional verifier LLM pass, sequential clause analysis (max 30 clauses), Dashboard counts, Action Plan, and 4-turn Ask Q&A.
- **Drafts, Evaluation & Demo (`documents/`, `eval/`, `demo/`):** Local template autofill keeping missing fields as `[PLACEHOLDER]`, bilingual `DRAFT` marks across Markdown / DOCX / Plaintext exports, section-by-section TTS readback, zero-LLM retrieval threshold evaluation, and real-pipeline demo buttons with saved-result fallback.

---

## How to Run

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
# Optional extras (OCR, pdfplumber fallback, mic widget):
pip install -r requirements-extras.txt
copy .env.example .env
streamlit run app.py
```

### Environment Variables (`.env.example`)
All keys live in `.env` (never committed, never entered in the UI). Missing keys degrade cleanly to text/guided mode:
- `GEMINI_API_KEY`
- `GROQ_API_KEY`
- `SARVAM_API_KEY`

### Run Offline Retrieval Evaluation (Zero LLM Calls)

```powershell
python -m eval.run_eval
```

### Run Test Suite

```powershell
pytest tests/ -q
```

---

## Extending ClauseSense

- **Add a New Category Pack (new folder only, no code change):**
  Create `packs/<new_pack_id>/` containing `pack.json`, `procedure.json`, and `template.md`. Place any referenced PDFs inside `laws/`. `knowledge/packs.py` (`load_all_packs()`) discovers new pack folders automatically.
- **Add a New Language (registry entry only):**
  Add an entry to `LANGUAGES` in `language/langs.py` (with `code`, `name`, `native_name`, `script`, `voice_locale`, `stt`, `tts`, `preview_text`) and optional script/prompt entries in `language/detect.py`, `voice/commands.py`, `voice/readback.py`, `safety/urgent.py`, and `documents/fill.py`.

---

## Demo Walkthrough

See [demo/voice_demo_script.md](demo/voice_demo_script.md) for the complete 10-step voice and multilingual walkthrough.

---

## AI-Use Disclosure

ClauseSense India uses external LLM and Indian-language speech/translation APIs (`GEMINI_API_KEY`, `GROQ_API_KEY`, `SARVAM_API_KEY`) only when configured by the operator. User identifiers (phone, email, PAN, Aadhaar) are masked locally before any server call. All statutory citations are strictly gated by similarity thresholds and code-verified against retrieved text from `laws/`. Automated outputs are drafts and guidance only — **Not legal advice. Consult a lawyer.**
