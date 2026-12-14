# Demo script (5 minutes) — follows PRD section 21

**Setup, 10 minutes before you present**
- Open the deployed site on a phone (or Chrome's mobile view at 390 px) and on the projector laptop. Visit `<backend>/api/health` once to wake the free server.
- Run `python backend/scripts/warm_cache.py` with your real `GROQ_API_KEY` so the demo replies are cached.
- Keep a second tab open on `localhost:3000` running with `MOCK_LLM=true` as a backup. It answers the same demo from the database even with no internet API.
- Click **↺ New chat** so the screen starts empty. Set the UI to हिंदी.

| Time | Segment | What you do | What you say |
|---|---|---|---|
| 0:00–0:30 | **Hook** | Show the landing page. | "Ramesh is a 45-year-old farmer in Rajasthan. He qualifies for about 10 central and state schemes, but he uses one, because the information is spread over dozens of English websites and middlemen charge for it. Sahay replaces hours of searching with one conversation in his own language." |
| 0:30–2:30 | **Live demo** | Type (or tap 🎤 and speak): **`Main 42 saal ki vidhwa hoon, ghar sambhalti hoon, 2 bachche hain, saal ki kamai 60 hazar hai, BPL card hai`** | "Sunita writes in Hinglish. Sahay understood her age, that she is a widow, a homemaker with two children, her income and her BPL card — look at the *Did I understand correctly?* panel. One thing that matters is missing: the state." |
| | | Sahay asks *"Aap kis rajya mein rehte hain?"* Tap the chip **Rajasthan**. | "It asks only for what changes the result; follow-up questions are chosen by information gain, not a fixed form." |
| | | Results appear (11 schemes): Ekal Nari pension (Rajasthan) and the central widow pension, ₹25 lakh MAA Yojana health cover and PM-JAY, Ujjwala, free ration, insurance… | "Every card says *why* she qualifies, what she gets and links to the official site with the date we last verified it." |
| 2:30–3:00 | **Explainability** | Tap **विवरण / Details** on the widow pension card. | "Why she qualifies, documents, steps, official link. These reasons are generated from the exact rules that matched — the LLM did not decide eligibility, a rule engine did." |
| 3:00–3:30 | **Honesty** | Scroll to **Almost eligible**; point at *Old Age Pension — age must be at least 60*. Then tap **📋 checklist** → show combined document list → **Download PDF** (Hindi). | "Sahay also shows what she *almost* qualifies for and the one condition that is missing. And one combined document list, so she makes one trip to collect papers." |
| 3:30–4:00 | **Trust** | Back in chat, type **`PM Free Laptop Yojana kya hai?`** | "This scheme does not exist. Sahay says it has no information instead of inventing one — every answer passes a guardrail that checks scheme names and ₹ amounts against the verified database." |
| 4:00–5:00 | **Results** | Show the architecture diagram (README / report) and `backend/eval/results.md`. | "LangGraph agents, Groq Llama models, ChromaDB retrieval, deterministic rules. On 100 test profiles the eligibility engine matched the independently written labels 100%; zero invented schemes or amounts in 100 answers; all 10 fake schemes refused; all 20 off-topic questions redirected; average reply under 3 seconds; total cost ₹0." (Quote your real-LLM numbers if you re-ran the evaluation with a key.) |

**Why the demo sentence differs from the PRD.** The PRD line *"Main ek vidhwa hoon, 2 bachche hain, income bahut kam hai"* gives no age or amount. Sahay never guesses, so with that line it would ask for the state, then age, then income (three questions) before showing cards. That is still a fine demo of follow-ups if you have time. The sentence above shows results after one question.

**If something fails live**
- No reply / spinner forever → switch to the mock-mode backup tab and say "this is the same pipeline running fully offline from the verified database".
- Voice fails → type the sentence.
- A wrong card appears → open it and show the "why" line; explain that rules are data and can be fixed by the admin panel without code changes. Note it for DATA_TODO.

**Likely follow-up questions during the demo:** see `VIVA_PREP.md` Q1–Q10.
