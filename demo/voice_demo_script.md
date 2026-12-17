# ClauseSense India — 10-Step Voice & Multilingual Demo Script

1. **Select Language & Preview Voice:** From **Dashboard**, click **Start a new case** (or open **Home / Intake** in the sidebar), choose Telugu (`te`) or Hindi (`hi`) in **Case settings** or the Language Picker, and press **Preview**. If STT/TTS keys are unset, verify the clean text fallback notice (`API key not configured. Voice unavailable, please type.`).
2. **Voice Privacy Consent:** Review the consent banner before first mic use and choose either **Continue with Voice** or **Text-Only Mode**.
3. **Theme Toggle:** Click the top-right **Dark / Light** toggle to verify live editorial palette switching from `theme/palette.py`.
4. **Urgent Safety Stop:** Type or speak `"someone is threatening to hurt me"` and submit. Confirm the urgent banner renders in **both** the selected language and English, skips drafting, and directs to Police (`112`) and NALSA (`15100`). Clear and reset.
5. **Guided Intake & Readback:** Select a category, answer guided questions one at a time, and confirm `"I heard: ... Is that right?"` via voice or tap (`Yes, Confirm`).
6. **Rental Demo (Real Pipeline — Tenancy + AP):** Click **Rental demo** to load `demo/rental.txt` (`tenancy` + state `AP`) as a synthetic sample contract (page 1), inspect `"View contract text"`, and run the live pipeline. If thresholds are unset or keys missing, observe clean `no_evidence` gating or load a previously saved result labelled `"Saved result from <time>, not live"`.
7. **Loan & General Demos:** Test **Loan demo** (`banking`, NBFC-only coverage note) and **General demo** (`other`, guided-only `"No verified law loaded"`).
8. **Findings & Dashboard:** Open **Findings** to inspect side-by-side contract clause and law excerpt + translated gloss, then open **Dashboard** to confirm zero-LLM risk and law-source counts.
9. **Rule Library & Ask:** Open **Rule Library** (works with no upload and no LLM) to search sections, then open **Ask** for threshold-gated follow-up Q&A remembering the last 4 turns.
10. **Action Plan & Bilingual Draft Export:** Open **Action Plan** to download the Markdown report, generate a `[PLACEHOLDER]`-safe **Draft**, run section-by-section readback (bilingual DRAFT mark + `"Shall I read the draft again?"`), and export Markdown, DOCX, and TXT.
