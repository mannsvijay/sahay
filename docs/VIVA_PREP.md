# Viva preparation — 40 likely questions with answers

Answers are short so you can say them in about 30 seconds. File references point to where you can show the code.

## A. Problem and design

**1. What problem does Sahay solve?**
Eligible people miss welfare schemes because the information is spread over many portals, mostly in English, in official language, and middlemen charge for it. Sahay lets a citizen describe their life in Hindi, English or Hinglish and returns every scheme they qualify for, why, the documents and the official link, at ₹0 cost.

**2. What is the single most important design decision?**
The LLM never decides eligibility. Rules are JSON (`app/data/schemes/*`) evaluated by Python (`engine/rules.py`, `engine/matcher.py`). That makes results reproducible, unit-testable and explainable, and it removes the main source of hallucination. The LLM only understands text, explains results and answers questions from retrieved data.

**3. Why not just ask an LLM "which schemes am I eligible for"?**
It would mix up thresholds, invent schemes, and give different answers on different runs; it also cannot be audited. Benefits involve money and people may act on the answer, so the decision has to be deterministic and traceable to an official rule.

**4. Why is this an "agent" and not a chatbot?**
It keeps state (the profile and what it has asked), decides its next action (ask a question, run the engine, retrieve, answer, refuse), uses tools (rule engine, vector search, checklist builder, PDF) and verifies its own output with a guardrail before replying. LangGraph makes those decisions explicit as nodes and conditional edges (`agents/graph.py`).

**5. Walk me through one message.**
detect_language → classify_intent → (profile_info) intake extracts fields → select_followup picks the most useful missing field → if a critical field is missing it asks it, otherwise eligibility runs the rule engine → explain writes "why" lines → guardrail checks numbers and names → respond builds cards, the checklist and an optional next question.

**6. What is in the graph state?**
`SahayState` in `agents/state.py`: session id, messages, language, intent, profile, missing fields, follow-up counter, results, retrieved docs, the draft and final reply, and the guardrail flag, plus a few additions (pending field, chips, notes, why lines). Only the profile, history and a few counters persist between turns, in memory, for 30 minutes.

## B. Rule engine and follow-ups

**7. How are rules represented?**
Leaves `{field, op, value}` with 10 operators (eq, neq, in, not_in, gt, gte, lt, lte, is_true, is_false), combined with nestable `all`/`any` groups. Example: the Rajasthan old-age pension requires state = RJ, *any*(woman aged 55+, others aged 58+), and annual family income ≤ ₹48,000.

**8. How do you handle missing information?**
Three-valued logic: each rule is PASS, FAIL or UNKNOWN when the field is null. An `all` group fails if any child fails; an `any` group passes if any child passes. The intake never guesses, so unknowns are real unknowns.

**9. Define eligible, almost and unknown.**
Eligible: all rules pass. Almost: exactly one top-level rule fails and nothing is unknown; that rule is shown, e.g. "Age must be at least 60". Unknown: some rule needs a missing field. Two or more failures: not eligible, hidden. The order of precedence is documented in DECISIONS.md #7.

**10. Explain the smart follow-up algorithm.**
It is greedy information gain. For each missing field f: gain(f) = Σ over still-possible unknown schemes that need f of 1/(number of fields that scheme is missing). We ask the field with the highest gain. When every scheme misses only one field, this is exactly the PRD's "number of schemes unknown only because of f". Critical fields (state, age, income, occupation) come first. Typically 1–3 questions instead of a 22-field form.

**11. Why did you modify the PRD's scoring formula?**
With the pure "only because of f" count, a scheme that needs two answers, like PM-KISAN (income tax? government job?), gives zero credit to both fields, so they are never asked. Fractional credit fixes that and reduces to the PRD formula in the simple case. A unit test covers it (`tests/test_followup_checklist.py`).

**12. Is greedy optimal?**
No. Choosing the question order that minimises the expected number of questions is NP-hard in general (it is decision-tree construction). Greedy information gain is the standard approximation and works well here because the gains are quick to recompute (the engine runs in about 0.2 ms).

**13. How fast is the engine and why does it matter?**
About 0.2 ms for 60 schemes (`eval/results.md`). The follow-up selector re-runs it to score fields, and every answer re-matches, so it must be cheap. The PRD target is under 50 ms.

## C. LLM, RAG and hallucination control

**14. Which models do you use and why two sizes?**
Llama 3.3 70B for extraction and grounded Q&A, where accuracy matters, and Llama 3.1 8B for intent, language, follow-up phrasing, explanations and the guardrail, where speed matters and it saves the free quota. Names come from `.env` (`llm/router.py`).

**15. How do you stay inside the free Groq tier?**
A SQLite response cache keyed by a hash, exponential backoff with jitter on 429 (3 retries, honouring Retry-After), a concurrency semaphore of 3, about 1,500 tokens per turn with history trimmed to 6 messages, small-model routing, one batched explanation call, deterministic code for language and intent where possible, an optional fallback provider, and pre-cached demo conversations.

**16. What happens if Groq is down during the demo?**
Every LLM call site has a deterministic fallback. After the retries and the fallback provider fail, the agent uses pattern-based extraction and template replies built from the database, so it still works with lower fluency. That is the same code path as `MOCK_LLM=true`.

**17. How does the intake avoid wrong numbers?**
The LLM returns the number and the unit as spoken (`income_amount` + `income_period`, `land_amount` + `land_unit`); code converts them (×12 for monthly, bigha → acres by state from `units.json`). Each field is validated separately with Pydantic, so one bad value does not break the profile. The bigha conversion is shown back to the user to confirm.

**18. What is RAG and how is it used here?**
Retrieval-Augmented Generation (Lewis et al., 2020): retrieve relevant text, then generate an answer conditioned only on it. Each scheme is split into overview, eligibility, documents and steps chunks in English and Hindi (480 chunks) in ChromaDB. A question first resolves the scheme by name or alias, retrieves its chunks, and the 70B model answers only from them.

**19. Why are hashed n-gram embeddings the default instead of e5?**
multilingual-e5 needs PyTorch and about 500 MB RAM, which is more than Render's free 512 MB, and it cannot download in offline tests. Hashed character n-grams are deterministic, handle Devanagari and Roman Hindi, and the scheme is usually identified by name before retrieval anyway. On a Hugging Face Space you can switch to e5 with one env variable (`rag/embeddings.py`).

**20. Describe the guardrail.**
Two layers (`agents/guardrail.py`). The code check extracts every ₹ amount and every scheme-like name ("X Yojana") from the reply and requires each to exist in the source records. The LLM check asks the 8B model "Does this reply contain claims not supported by these sources? YES/NO". On failure the generator runs once more; if it fails again, a template answer built only from database fields is used.

**21. How do you handle a question about a scheme that does not exist?**
`scheme_lookup.unknown_scheme_name` spots "<name> Yojana/Scheme" phrases that match no known name or alias, and Sahay replies that it has no information and points to myscheme.gov.in. The evaluation has 10 fake schemes; all 10 are refused.

**22. Can the explanation LLM sneak in a number?**
Each rewritten "why" line is compared with its template: if it contains any number not present in the template, it is discarded. The whole reply then still passes the guardrail.

**23. What are the limitations of your hallucination control?**
The code check covers amounts and scheme names, not every factual claim (for example, a wrong step order). The LLM check is probabilistic. That is why Q&A answers are short, always end with the official link, and the disclaimer is on every screen.

## D. Data

**24. Where does the scheme data come from and how do you keep it correct?**
Official sources (pmkisan.gov.in, PIB, ministry portals, myScheme, Rajasthan department portals, etc.), each recorded in `source_url` with `last_verified`. Unconfirmed amounts were left out rather than guessed and listed in DATA_TODO.md. Updates go through the spreadsheet workflow (json_to_sheet → verify → sheet_to_json → validate_schemes) or the admin panel, and CI validates every push.

**25. Give an example of a rule that changed recently.**
MGNREGA was replaced by the VB-G RAM G Act from 1 July 2026, with 125 days instead of 100. PM SVANidhi was restructured to ₹15,000 / ₹25,000 / ₹50,000 tranches with lending until March 2030. PM-JAY was extended to everyone aged 70+ regardless of income. In Rajasthan, Rajshree Yojana was merged into Lado Protsahan (₹1.5 lakh), Chiranjeevi became the MAA Yojana, and the Kisan Samman Nidhi top-up rose to ₹3,000. This is why `last_verified` dates matter.

**26. Which simplifications or proxies are in the rules?**
A BPL or ration card stands in for SECC/NFSA lists. "Unorganised worker" is inferred from occupation. Scholarships do not check marks. Small or marginal farmer means up to 4.94 acres. These are documented in DATA_TODO.md, and the cards say to confirm on the portal.

**27. Why JSON files and not a database?**
There are 60 records that change rarely; JSON in git gives free version history, review through pull requests, schema validation in CI, and no hosting cost. A database would add a paid or sleeping service without real benefit at this scale.

## E. Evaluation

**28. How did you get ground-truth labels for 100 profiles?**
`eval/oracle.py` re-implements every scheme as a hand-written Python predicate from its description, without using the engine or the JSON rules. Engine and oracle agree on all 100 profiles; this is differential testing. We also hand-checked sample profiles (p001, p002, p007).

**29. Isn't 100% on your own test set suspicious?**
For the rule engine it is expected: it is deterministic and the test checks that the encoded rules match an independent reading of the schemes. It does not prove the rules match the law; that is what DATA_TODO and human verification are for. For extraction, the mock-mode 100% is optimistic because the patterns and the test set were written together; the reportable number is the run with a real LLM.

**30. What does the hallucination test measure?**
100 Q&A responses: 90 questions about real schemes (documents, how to apply, benefit, who can apply, in three languages) and 10 fake schemes. We count invented ₹ amounts or scheme names (target 0), check that fake schemes are refused, and check that answers cite the official link.

**31. How will you run the usability study?**
15–20 users matching the personas, counterbalanced Sahay-vs-manual-search on the same tasks, time and success recorded, then the 10-item SUS in English or Hindi (target ≥ 70; Bangor et al. treat about 68 as average). The kit is in `user_study/`, and `sus_score.py` plus `run_eval.py` compute the numbers.

**32. What is SUS and how is it scored?**
The System Usability Scale (Brooke, 1996) has 10 Likert items. Odd items score (answer − 1), even items score (5 − answer), and the sum × 2.5 gives a value from 0 to 100.

## F. Engineering, privacy and deployment

**33. How do you protect privacy?**
No Aadhaar, PAN or bank numbers are ever asked. Sessions live in memory for 30 minutes; nothing about users is written to disk; analytics are anonymous in-memory counters; there are no third-party trackers or cookies. The cache stores only hashed keys and model outputs with a 24-hour TTL and can be turned off. This follows DPDP Act 2023 principles such as purpose limitation and data minimisation.

**34. What security measures are there?**
An admin token on write endpoints, a CORS allowlist, a 1,000-character input limit, a per-IP rate limit (30 per minute), Pydantic validation of every scheme before saving, a non-root Docker user, and security headers on the frontend. Assistant text is rendered without `innerHTML`.

**35. How does it work on a cheap phone and a slow network?**
A mobile-first layout, readable at 360 px, 16 px base font (18 px in simple mode), tap chips instead of typing, and a small bundle (about 200 KB of gzipped JS for the whole app; the PRD target is under 500 KB per page). Replies are short, and voice input helps low-literacy users.

**36. How is accessibility handled?**
WCAG AA contrast (white on #0e6b63), 44 px touch targets, keyboard navigation with a skip link and visible focus, a focus-trapped dialog closed with Esc, `aria-live` for new messages, labelled inputs, and `lang` attributes on Hindi text.

**37. How is it deployed for ₹0?**
The backend runs as a Docker web service on Render's free plan (or a Hugging Face Docker Space), the frontend on Vercel's free tier, the LLM on Groq's free tier, and an UptimeRobot ping on `/api/health` limits cold starts. CI on GitHub Actions runs validation, 151 tests and the evaluation in mock mode on every push.

**38. How did you test without spending API quota?**
`MOCK_LLM=true` makes every LLM call return a deterministic answer, so the whole pipeline (graph, engine, RAG, guardrail, API, PDF) runs offline in tests and CI. Real-model runs are only for the final evaluation and the demo.

## G. Reflection

**39. What would you improve next?**
WhatsApp bot and text-to-speech (the stretch goals), more states, live verification alerts when a source page changes, household-level profiles, e5 embeddings with hybrid BM25, an LLM-graded faithfulness metric, and a larger externally written extraction test set.

**40. What did you learn?**
Reliability comes from architecture, not prompting: putting deterministic code where correctness matters and the LLM where language matters, verifying outputs, and always having a fallback. Data curation was as much work as the code, and rules change (MGNREGA → VB-G RAM G during the project), so verification dates and a maintainable data workflow are part of the product.
