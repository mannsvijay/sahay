# DECISIONS — deviations from the PRD and why

Everything here was decided without asking you, as instructed. Each item says what the PRD said, what was built, and why.

## Scope and data

1. **State = Rajasthan** (your choice). 15 Rajasthan schemes plus 45 central schemes = 60 schemes. Rajasthan schemes use the Jan Aadhaar family ID, so `jan_aadhaar` was added to `documents.json`. The bigha conversion for an unknown state defaults to the Rajasthan value. All code is state-agnostic, so adding a second state only means adding JSON files under `schemes/state/`.
2. **MGNREGA → VB-G RAM G.** Research showed that MGNREGA was repealed on 1 July 2026 and replaced by the Viksit Bharat – G RAM G Act, 2025, which guarantees 125 days of work. The scheme is stored as `vb_g_ram_g`, and "mgnrega" / "nrega" / "job card" are kept as search aliases.
3. **Two profile fields added** to PRD 8.1: `owns_pucca_house` (needed for PMAY-G, PMAY-U and PM Surya Ghar) and `has_bank_account` (needed for Jan Dhan). Without them those schemes cannot be matched by rules.
4. **Two optional scheme fields added** to PRD 8.2: `aliases` (spellings like "ayushman card", "kisan samman nidhi", which are used to detect when a user names a scheme) and `description` (en/hi text used for RAG chunks and the Q&A answers).
5. **Unconfirmed details were left out, not guessed.** Amounts that research could not confirm on an official page are not in the benefit text, and `benefit_value_inr` is `null`. Rules that the engine needs but that are only partly confirmed are kept and flagged in DATA_TODO.md. Proxies (BPL card standing in for SECC lists, for example) are listed there too.
6. **`education_level` means "highest level completed".** A class 9–10 student is `primary`, and a class 11–12 student is `secondary`. This makes the pre- and post-matric scholarship rules work, and the intake prompt states it.

## Rule engine

7. **Status precedence.** The PRD defines eligible, almost, unknown and not_eligible but not their order. The order used is: 2 or more failed rules → not_eligible; otherwise any unknown → unknown; otherwise exactly 1 failed rule → almost; otherwise eligible. An "unknown" scheme that already has one failed rule can at best become "almost", so it is not shown as "need more info" and does not drive follow-up questions.
8. **What counts as "one rule".** The top-level `all` group is flattened, and an `any` group counts as one rule. For example, "income ≤ limit for rural OR urban" is one condition shown to the user.
9. **Follow-up scoring is a smooth version of the PRD formula.** The PRD's score(f) counts schemes that are unknown *only* because f is missing. Used alone, it never asks about two fields that unlock a scheme together; for example, PM-KISAN needs both "income tax?" and "government employee?". Sahay therefore ranks fields by `gain(f) = Σ 1/|missing fields|` over the still-possible schemes. This equals the PRD count when each scheme misses one field. Ties are broken by the PRD count, then by how many schemes need the field. Critical fields are always asked first. See `engine/followup.py`, which has tests.
10. **How the follow-up rounds work.** Before any results are shown, Sahay asks only about missing *critical* fields (state, age, annual_income, occupation), one per turn, at most 3. It then shows results. Every results message may end with one optional question that would unlock more schemes. Answering it re-runs matching, so each answer refreshes the cards. A field that has already been asked is never asked again; the user can fix it with the "Did I understand correctly?" editor instead.

## LLM layer

11. **Mock mode is also the safety net.** Every LLM call site passes a deterministic `mock()` function. It is used when `MOCK_LLM=true`, when no API key is set, and when Groq and the fallback both fail after the retries. So the app always answers from the scheme database, even if the LLM is down during a demo.
12. **Intake: the LLM returns raw numbers and code does the maths.** The LLM outputs `income_amount` + `income_period` and `land_amount` + `land_unit`. Code multiplies monthly income by 12 and converts bigha, hectare and other units using `units.json`, as PRD 9.3 requires. LLM fields are validated one by one with Pydantic. Any field the LLM left null is filled by a pattern extractor (`agents/extract_rules.py`), which only reads explicit statements.
13. **Explanations use one batched call.** One small-model call rewrites all the "why you qualify" lines together, which saves quota. Any rewritten line that adds a number not in its template is rejected and the template line is used instead.
14. **The guardrail LLM check runs on Q&A answers only.** Result summaries and "why" lines are built from templates and database fields, so the code check (amounts and scheme names) is enough for them. Sahay's own fixed reply templates count as trusted text, which matters when the refusal message quotes a made-up scheme name. Retry policy: regenerate once, then use a template built only from the database.
15. **The cache stores only hashes and responses.** The SQLite cache key is `sha256(model + messages + json_mode)`; the prompt text itself is never stored. Entries expire after 24 hours (`LLM_CACHE_TTL_HOURS`). Responses can contain text derived from a user's profile, so set `LLM_CACHE=false` if you want nothing at all on disk. In mock mode the cache is off.
16. **Model names live in `.env`, as the PRD requires.** There are two extra variables, `FALLBACK_MODEL_LARGE` and `FALLBACK_MODEL_SMALL`, because the fallback provider uses different model names from Groq.

## RAG

17. **The default embeddings are hashed n-grams, not e5.** `intfloat/multilingual-e5-small` with sentence-transformers needs PyTorch and about 500 MB of RAM. That is more than Render's free 512 MB instance, and the model cannot be downloaded in offline tests. The default `EMBEDDING_BACKEND=hash` uses deterministic hashed character n-grams, which work across Devanagari, Roman Hindi and English. Setting `EMBEDDING_BACKEND=sentence_transformers` (plus `pip install -r requirements-ml.txt`) switches to e5; the Hugging Face Space option has enough RAM for it. The Q&A can't guess anyway: the target scheme is first found by name or alias, and retrieval only narrows down the section.
18. **ChromaDB runs embedded and in memory.** The index is rebuilt at startup in under a second (480 chunks), and Sahay passes its own embeddings so Chroma never downloads a model. If chromadb fails to import, a pure-Python cosine search with the same behaviour is used. `scripts/ingest_rag.py --persist DIR` writes a persistent copy if you want to inspect it.

## API and backend

19. **Extra API surface:**
    - `ChatRequest` has optional `simple_mode`, `for_someone_else`, `language_hint` and `profile_patch` fields. `profile_patch` powers the "Did I understand correctly?" editor and re-runs matching without a new message.
    - `ChatResponse` adds `intent`, `chips`, `followup_field`, `profile_display`, `notes`, `disclaimer` and `guardrail_passed`.
    - `POST /api/admin/schemes/{id}/verify?verified_by=NAME` stamps today's date.
    - `GET /api/stats` returns anonymous counters only.
    - If an unknown or expired session id is sent to `/api/chat`, a new session is created rather than returning an error.
20. **Analytics are never written to disk.** The PRD allows anonymous counts on disk, but they are kept in memory and exposed at `/api/stats`. Nothing about users touches the disk.
21. **Admin edits write the JSON files.** On free hosts (Render, Hugging Face) the filesystem is reset on every redeploy, so treat admin edits as temporary. Make permanent changes in the repo (or export with `json_to_sheet.py`, edit, and re-import with `sheet_to_json.py`) and push.
22. **The rate limit is in memory:** 30 requests per minute per IP, keyed on the first `X-Forwarded-For` address when behind a proxy. That is fine for a single instance.
23. **Checklist PDF uses fpdf2 instead of ReportLab or WeasyPrint.** ReportLab rendered Hindi with the short-i matra (ि) in the wrong place, which was checked visually. WeasyPrint needs Pango system libraries. fpdf2 with `uharfbuzz` shapes Devanagari correctly and is pure pip. The bundled font is Noto Sans Devanagari (SIL OFL, see `app/data/fonts/FONT_LICENSE.txt`).
24. **Hinglish replies use English scheme text.** Scheme names, benefits and steps exist in English and Hindi only, so Hinglish users get Sahay's own sentences in Roman Hindi, with scheme details in English (the more familiar script for them).
25. **Rajasthan rules that needed a Sahay assumption:** Lado Protsahan is only for girls born on or after 1 Aug 2024, but the profile only knows "daughter under 10". Kanyadan treats the profile as the bride (unmarried, 18–40), with 40 as a Sahay assumption. MAA Yojana's free category uses a BPL/ration card or small/marginal farmer as the proxy. The pension age rule is women 55+ and everyone else 58+. All of these are listed in DATA_TODO.md.
26. **"Checking for someone else" mode** rewrites second-person templates into third person with small per-language substitution lists in `phrases.json`. Switching the mode mid-chat starts a fresh profile.

## Frontend

27. **Versions:** Next.js 16, React 19 and Tailwind CSS 4 (the current releases at build time). TypeScript is pinned to 5.x because Next's type check needs the TS 5 compiler API.
28. **The Hindi web font is loaded with a `<link>` at runtime, not `next/font`.** `next/font/google` downloads fonts at build time, which fails in offline CI. The CSS stack falls back to system Devanagari fonts (Nirmala UI, Mangal, Noto) if the link is blocked.
29. **The UI language toggle** switches all UI text, which lives in `i18n/en.json` and `i18n/hi.json`. It also sends a `language_hint` that is used only when a message is too short to detect, such as "45" or "RJ". Sahay otherwise mirrors the language of each message, as FR10 requires.
30. **Session id, chat history and checklist ticks** are kept in `sessionStorage` inside try/catch, so they survive a page change but not a closed tab. No cookies or trackers are used.

## Testing and evaluation

31. **Eligibility labels come from an independent oracle, not from labelling 100 × 60 cases by hand.** `eval/oracle.py` has hand-written Python predicates for every scheme, written from the scheme descriptions without using the rule engine or the JSON rule trees. Comparing the engine against the oracle is a differential test. Three profiles were also checked by hand (p001, p002, p007). The engine and the oracle agree on all 100 profiles. A team member should still hand-check 10–20 profiles before the viva.
32. **Mock-mode extraction accuracy is optimistic.** The 50 extraction messages and the pattern extractor were written in the same session, and two labels were corrected while tuning (BSc student → `higher_secondary`, which the intake prompt specifies; and "thela lagata hoon" implies male). Treat 100% as a smoke test. The number to report is from a run with a real Groq key, ideally after adding messages written by other people.
33. **The demo message was changed** (see `docs/DEMO_SCRIPT.md`). The PRD demo line has no age or income ("income bahut kam hai"). Sahay never guesses, so it would ask two more questions before showing results. The script uses a version that states age and income, so Sahay asks only for the state, as the PRD demo describes.
34. **Python 3.13 locally, 3.12 in Docker.** All tests pass on 3.13; the Docker image uses 3.12 for wider wheel availability.
