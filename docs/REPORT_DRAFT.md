# Sahay: A Multilingual, Hallucination-Controlled AI Agent for Government Scheme Discovery

*Project report draft — B.Tech/B.E. final-year project in AI agents.*
*Replace text in [square brackets] with your team's details and your final measured numbers.*

---

**Abstract.** India runs hundreds of welfare schemes, yet many eligible citizens never claim them, because the information is scattered, written in official English, and often sold by middlemen. We present Sahay, a conversational agent that lets a citizen describe their situation in Hindi, English or Hinglish and returns every scheme they are eligible for, with a reason, a document checklist and the official link. Sahay is built as a LangGraph agent. LLMs (Llama 3.3 70B and 3.1 8B on Groq's free tier) extract a structured profile and explain results, while a deterministic rule engine over a verified JSON database makes every eligibility decision. A greedy information-gain policy chooses the fewest follow-up questions, retrieval-augmented generation answers scheme questions from database text only, and a two-layer guardrail checks every rupee amount and scheme name before a reply is shown. On 100 synthetic profiles labelled by an independently written oracle, the engine's results matched 100%. Across 100 question-answer turns, the system produced no invented scheme or amount and refused all 10 questions about non-existent schemes. The average reply time was [X ms with live LLM; 20 ms in mock mode], and the system runs at ₹0 per month. [Add SUS score and extraction accuracy after the user study and the live run.]

**Keywords:** LLM agents, retrieval-augmented generation, hallucination control, rule-based reasoning, e-governance, Indian languages.

---

## Chapter 1 — Introduction and Problem Statement

### 1.1 Background
Central and state governments in India run welfare schemes for income support, pensions, health insurance, housing, scholarships and livelihoods. Each scheme has its own eligibility conditions (age, income, occupation, category, land, residence), its own documents and its own portal. A citizen who wants to know "what can I get?" has to search many websites, most of them in English and in legal language.

### 1.2 Problem statement
Citizens do not know (a) which schemes they qualify for, (b) which documents are needed, or (c) where to apply. Middlemen charge money for information that is free. The goal is to replace hours of searching government websites with a short conversation in the user's own language, without the risk of an AI inventing schemes or amounts.

### 1.3 Objectives (PRD §2)
- G1: The user describes their life in plain Hindi, English or Hinglish and gets every scheme they are eligible for.
- G2: Every result is explainable ("you qualify because…").
- G3: Every scheme comes with a document checklist, application steps and an official link.
- G4: No invented schemes or facts; all answers are grounded in a verified database.
- G5: It works on a cheap phone over a slow connection.

Non-goals: submitting applications, collecting ID numbers, covering every state, and giving legal or financial advice.

### 1.4 Target users
The five personas of the PRD guide the design. Ramesh is a farmer who reads Hindi slowly, which leads to voice input and short Hindi replies. Sunita is a widow, which calls for an empathetic tone and a simple checklist. Priya is a first-generation student, who needs fast English or Hinglish answers. Abdul is retired, which motivates large text and very few questions. Arjun helps neighbours, which leads to a "checking for someone else" mode.

### 1.5 Contributions
1. An agent architecture that separates language understanding (LLM) from eligibility decisions (a deterministic rule engine), which makes results reproducible and auditable.
2. A greedy information-gain follow-up policy, generalised to schemes that need more than one missing answer.
3. A grounding pipeline: name or alias resolution, then retrieval, then generation restricted to sources, then a code and LLM guardrail with a template fallback.
4. A verified dataset of 60 schemes (45 central and 15 Rajasthan) in Hindi and English, with source URLs and verification dates.
5. An evaluation kit: 100 oracle-labelled profiles, 50 extraction messages, out-of-scope and fake-scheme sets, and a bilingual SUS study kit.

### 1.6 Organisation of the report
Chapter 2 reviews related work. Chapter 3 specifies the requirements, Chapter 4 the design, and Chapter 5 the implementation. Chapter 6 describes the testing, Chapter 7 discusses the results, and Chapter 8 concludes.

---

## Chapter 2 — Literature Review

> **Reference check.** Items marked ✔ were checked online (title, authors, venue/identifier) while preparing this draft. Items marked ☐ are standard references whose details should be confirmed on Google Scholar before submission.

### 2.1 LLM agents and tool use
Yao et al. introduced **ReAct**, in which a language model interleaves reasoning traces with actions such as calling a search API. On HotpotQA and FEVER, interacting with external sources reduced hallucination and error propagation compared with chain-of-thought reasoning alone [1 ✔]. Chain-of-thought prompting [2 ☐] showed that intermediate reasoning steps improve multi-step problem solving, and Toolformer [3 ☐] showed that models can learn when to call external tools. Surveys of LLM-based autonomous agents organise such systems into profile, memory, planning and action modules [4 ☐]. Sahay follows this agent pattern but makes the control flow explicit as a state graph (LangGraph): instead of letting the model decide every step, the high-stakes "action" (the eligibility decision) is a deterministic tool.

### 2.2 Retrieval-augmented generation
Lewis et al. proposed **retrieval-augmented generation (RAG)**, which conditions a generator on passages retrieved from a non-parametric memory. It improves factuality on knowledge-intensive tasks and lets the knowledge be updated without retraining [5 ☐]. Later surveys catalogue variants of retrieval, augmentation and generation [6 ☐], and **Self-RAG** adds self-reflection tokens so that the model decides when to retrieve and critiques its own output [7 ☐]. Sahay uses a constrained RAG design. The scheme in question is first resolved by name or alias, so retrieval only selects sections, and the generator is instructed to answer only from those chunks and to say "I don't have this information" otherwise.

### 2.3 Hallucination and its control
Ji et al. survey hallucination in natural language generation and distinguish *intrinsic* hallucination (contradicting the source) from *extrinsic* hallucination (content that cannot be verified from the source). They review metrics and mitigation methods across tasks [8 ✔]. Huang et al. extend the taxonomy to LLMs, separating *factuality* from *faithfulness* hallucination, and discuss detection and mitigation, including retrieval [9 ✔]. For a welfare assistant, an invented amount or scheme can directly mislead a vulnerable user. Sahay therefore combines three controls: (i) no generation in the decision path; (ii) source-restricted generation; and (iii) post-hoc verification, with an exact code check of amounts and names plus an LLM judge, and a deterministic fallback.

### 2.4 Multilingual representations for Indian languages
Sentence-BERT made sentence embeddings practical for semantic search [10 ☐]. The **multilingual E5** models extend the E5 recipe (contrastive pre-training on about a billion multilingual text pairs, then supervised fine-tuning) to many languages, in small, base and large sizes [11 ✔]. Sahay supports `multilingual-e5-small` and, for free hosting with little memory, falls back to hashed character n-gram vectors. These are robust to Hindi written in both Devanagari and Roman script (Hinglish), which word-level models handle poorly.

### 2.5 AI in e-governance and benefit discovery
India's **myScheme** portal (National e-Governance Division) offers form-based eligibility checks across schemes, and several conversational pilots have explored voice access to government information in Indian languages. [Add 1–2 academic papers on chatbots or AI for public-service delivery in India or other developing countries after a Scholar search, for example on "e-governance chatbot India" or "public service conversational agent".] Compared with form-based portals, Sahay accepts free text in three language varieties, asks only the questions that change the result, and explains every decision. Compared with general chatbots, its eligibility decisions are deterministic and auditable.

### 2.6 Usability measurement
The **System Usability Scale** (SUS) by Brooke is a ten-item questionnaire scored from 0 to 100 [12 ☐]. Bangor, Kortum and Miller analysed a large set of SUS studies and proposed adjective ratings, with scores around 70 corresponding to acceptable usability [13 ☐].

### 2.7 Research gap
Existing benefit portals are form-based and English-first. General LLM chatbots are conversational but cannot guarantee correct eligibility decisions. We found little work that combines multilingual conversational intake, deterministic and explainable eligibility, information-efficient questioning and verified grounding in one low-cost system for Indian welfare schemes. Sahay targets this gap.

### References
1. ✔ S. Yao, J. Zhao, D. Yu, N. Du, I. Shafran, K. Narasimhan, Y. Cao. "ReAct: Synergizing Reasoning and Acting in Language Models." *ICLR 2023*. arXiv:2210.03629.
2. ☐ J. Wei et al. "Chain-of-Thought Prompting Elicits Reasoning in Large Language Models." *NeurIPS 2022*. arXiv:2201.11903.
3. ☐ T. Schick et al. "Toolformer: Language Models Can Teach Themselves to Use Tools." *NeurIPS 2023*. arXiv:2302.04761.
4. ☐ L. Wang et al. "A Survey on Large Language Model based Autonomous Agents." *Frontiers of Computer Science*, 2024. arXiv:2308.11432.
5. ☐ P. Lewis et al. "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks." *NeurIPS 2020*. arXiv:2005.11401.
6. ☐ Y. Gao et al. "Retrieval-Augmented Generation for Large Language Models: A Survey." arXiv:2312.10997, 2023.
7. ☐ A. Asai, Z. Wu, Y. Wang, A. Sil, H. Hajishirzi. "Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection." *ICLR 2024*. arXiv:2310.11511.
8. ✔ Z. Ji, N. Lee, R. Frieske, T. Yu, D. Su, Y. Xu, E. Ishii, Y. Bang, A. Madotto, P. Fung. "Survey of Hallucination in Natural Language Generation." *ACM Computing Surveys* 55(12), 2023. doi:10.1145/3571730. arXiv:2202.03629.
9. ✔ L. Huang et al. "A Survey on Hallucination in Large Language Models: Principles, Taxonomy, Challenges, and Open Questions." *ACM Transactions on Information Systems*, 2025. doi:10.1145/3703155. arXiv:2311.05232.
10. ☐ N. Reimers, I. Gurevych. "Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks." *EMNLP-IJCNLP 2019*. arXiv:1908.10084.
11. ✔ L. Wang, N. Yang, X. Huang, L. Yang, R. Majumder, F. Wei. "Multilingual E5 Text Embeddings: A Technical Report." arXiv:2402.05672, 2024 (Microsoft MSR-TR-2024-45).
12. ☐ J. Brooke. "SUS: A 'quick and dirty' usability scale." In *Usability Evaluation in Industry*, Taylor & Francis, 1996.
13. ☐ A. Bangor, P. Kortum, J. Miller. "An Empirical Evaluation of the System Usability Scale." *International Journal of Human–Computer Interaction* 24(6), 2008.
14. Government of India. *Digital Personal Data Protection Act, 2023*.
15. Scheme sources: official portals and PIB releases cited per scheme in `backend/app/data/schemes/*.json` (`source_url`).

---

## Chapter 3 — Requirements

### 3.1 User stories (PRD §4)
US1 describe myself in my own words · US2 see all schemes I qualify for · US3 know why · US4 see "almost eligible" schemes · US5 one combined document list · US6 ask follow-up questions · US7 speak instead of type · US8 download or share the checklist · US9 the admin adds or updates scheme data.

### 3.2 Functional requirements and acceptance criteria (PRD §14)
| ID | Requirement | Acceptance criterion | How it is verified |
|---|---|---|---|
| FR1 | Multilingual input | Handles Hindi, English and Hinglish inputs | `profiles.jsonl` + `extraction.jsonl` (all three languages) |
| FR2 | Profile extraction | ≥ 90% field-level accuracy, no guessed values | `run_eval.py` extraction row |
| FR3 | Follow-up questions | ≤ 3 per round; critical field first | `test_followup_checklist.py`, `test_api.py` |
| FR4 | Eligibility matching | 100% match on 100 test profiles | `run_eval.py` eligibility row |
| FR5 | Explanations | Every eligible card has a "why" line; no numbers absent from the source | explainer number check + guardrail |
| FR6 | Almost eligible | Shows exactly the failed condition | `test_matcher.py` (per scheme) |
| FR7 | Checklist | No duplicates; every scheme's documents included | `test_checklist_dedup_and_order` |
| FR8 | Grounded Q&A | Says "not available" for out-of-data questions | 10 fake-scheme questions |
| FR9 | Official links | 100% of cards have an https apply URL and a verified date | `test_data.py`, `validate_schemes.py` |
| FR10 | Language mirroring | ≥ 95% | `run_eval.py` language row |

### 3.3 Non-functional requirements (PRD §15)
Performance: under 3 s per reply, engine under 50 ms. Cost: ₹0 per month. Availability: health endpoint plus an uptime pinger. Privacy: no ID numbers, in-memory sessions, no trackers, aligned with the DPDP Act 2023. Security: admin token, CORS allowlist, 1,000-character limit, per-IP rate limit. Accessibility: WCAG AA, keyboard navigation, screen-reader labels. Maintainability: schemes editable without code changes; prompts in separate files.

### 3.4 Constraints
Free Groq tier limits (requests and tokens per minute), free hosting with sleeping instances and 512 MB RAM on Render, and a 12-week timeline.

---

## Chapter 4 — System Design

### 4.1 Architecture

```mermaid
flowchart LR
  subgraph Client
    FE["Next.js PWA-style UI<br/>chat · cards · checklist · admin"]
  end
  subgraph Backend["FastAPI backend (Docker)"]
    API[REST API]
    G[LangGraph agent]
    RE[Rule engine<br/>rules.py · matcher.py]
    FU[Follow-up selector]
    RAG[ChromaDB retriever]
    GR[Guardrail]
    LLM[LLM client<br/>router · cache · backoff · fallback]
    SES[(In-memory sessions<br/>30 min TTL)]
    DATA[(schemes/*.json<br/>documents.json · units.json)]
  end
  GROQ[(Groq API<br/>Llama 70B · 8B · Whisper)]
  FB[(Fallback provider<br/>optional)]
  FE -- JSON/HTTPS --> API --> G
  G --> RE & FU & RAG & GR & LLM
  API --> SES
  RE --> DATA
  RAG --> DATA
  LLM --> GROQ
  LLM -.-> FB
```

**Key principle.** The LLM never decides eligibility. Rules are structured JSON checked by Python, so results are reproducible, testable and explainable. The LLM is used only for understanding free text, explaining results in simple language, and answering follow-up questions from retrieved scheme text.

### 4.2 Agent graph
The graph (PRD §7.3) is implemented in `backend/app/agents/graph.py`.

```mermaid
stateDiagram-v2
  [*] --> detect_language
  detect_language --> classify_intent
  classify_intent --> intake: profile_info
  classify_intent --> retrieve: scheme_question
  classify_intent --> build_checklist: checklist_request
  classify_intent --> respond: greeting / out_of_scope
  intake --> select_followup
  select_followup --> ask_followup: critical field missing and asked < 3
  select_followup --> eligibility: enough info
  ask_followup --> respond
  eligibility --> explain
  explain --> guardrail
  retrieve --> answer_question
  answer_question --> guardrail
  guardrail --> respond: passed
  guardrail --> explain: failed (regenerate once, then template)
  guardrail --> answer_question: failed (regenerate once, then template)
  build_checklist --> respond
  respond --> [*]
```

### 4.3 Sequence of a typical conversation

```mermaid
sequenceDiagram
  actor U as Citizen
  participant F as Frontend
  participant A as FastAPI
  participant G as LangGraph
  participant L as Groq LLM
  participant R as Rule engine
  U->>F: "Main 42 saal ki vidhwa hoon … BPL card hai"
  F->>A: POST /api/chat {session_id, message}
  A->>G: run turn (state from session)
  G->>G: detect_language → hinglish (code)
  G->>G: classify_intent → profile_info (rules)
  G->>L: intake (70B, JSON mode)
  L-->>G: {age:42, marital_status:widowed, income_amount:60000, …}
  G->>G: code converts units, validates, merges with pattern extractor
  G->>R: match_all(profile) for follow-up scoring
  R-->>G: unknown schemes depend on 'state'
  G->>L: phrase question (8B)
  G-->>A: "Aap kis rajya mein rehte hain?" + chips
  A-->>F: reply, chips, profile
  U->>F: taps "Rajasthan"
  F->>A: POST /api/chat {message:"RJ"}
  A->>G: intake → select_followup → eligibility
  G->>R: match_all(profile)
  R-->>G: eligible / almost / unknown
  G->>L: explain (8B, one batch)
  G->>G: guardrail (₹ amounts + scheme names vs DB)
  G-->>A: summary, cards with "why", checklist, optional next question
  A-->>F: JSON response
  F-->>U: scheme cards · almost-eligible · checklist link
```

### 4.4 Data design

```mermaid
erDiagram
  SCHEME ||--|{ RULE_GROUP : "eligibility (root)"
  RULE_GROUP ||--o{ RULE_GROUP : "nests (all/any)"
  RULE_GROUP ||--o{ RULE : contains
  SCHEME }o--o{ DOCUMENT : requires
  RULE }o--|| PROFILE_FIELD : "tests"
  SESSION ||--|| PROFILE : holds
  PROFILE ||--|{ PROFILE_FIELD : "has values for"
  SESSION ||--o{ MESSAGE : contains
  SESSION }o--o{ SCHEME : "shown (eligible)"
  SCHEME {
    string id PK
    text name_en_hi
    string level "central|state"
    string state "RJ|null"
    text benefit_en_hi
    int benefit_value_inr "nullable"
    string apply_url
    string source_url
    date last_verified
    string verified_by
  }
  RULE {
    string field
    string op "eq neq in not_in gt gte lt lte is_true is_false"
    json value
  }
  DOCUMENT {
    string id PK
    text name_en_hi
    text tip_en_hi
  }
  PROFILE_FIELD {
    string name PK
    string type "int|bool|enum|float"
  }
  SESSION {
    string session_id PK
    int followups_asked
    datetime last_seen "TTL 30 min"
  }
```

The profile has 22 fields: the 20 in PRD §8.1 plus `owns_pucca_house` and `has_bank_account` (DECISIONS.md #3). Unknown fields stay null. The state field holds an ISO-style code.

**Scheme coverage.** There are 45 central schemes: agriculture 5, health 1, pensions 5, insurance 2, housing 3, women and children 4, food 1, livelihood and labour 12, education 12. There are 15 Rajasthan schemes: MAA Yojana (₹25 lakh health cover), four social-security pensions (old age, Ekal Nari, Vishesh Yogyajan, elderly farmer), Kisan Samman Nidhi top-up, Krishak Sathi accident aid, Lado Protsahan, Kanyadan, the urban employment guarantee, Yuva Sambal, Yuva Swarozgar, Vishesh Yogyajan Swarozgar, Anuprati coaching and the Kalibai scooty scheme.

### 4.5 Rule semantics
Three-valued evaluation (PASS, FAIL, UNKNOWN) over nested `all`/`any` groups. Status precedence: 2 or more fails → not eligible; any unknown → unknown; 1 fail → almost (the failed condition is rendered in the user's language); otherwise eligible.

### 4.6 Follow-up selection
For each missing field *f*, gain(*f*) = Σ over schemes *s* that are still possible and need *f* of 1/|missing(*s*)|. This equals the PRD score when each scheme misses one field. Critical fields (state, age, income, occupation) are asked first, one per turn, at most 3 per round. After the results, one optional question unlocks more schemes.

### 4.7 LLM strategy
| Task | Model tier | Fallback when the LLM is unavailable |
|---|---|---|
| Intake extraction | Large (Llama 3.3 70B) | Pattern extractor |
| Grounded Q&A | Large | Template answer from the scheme record |
| Intent, language | Small (8B), only when code is unsure | Keyword rules / previous language |
| Follow-up phrasing, explanations | Small | Templates from `phrases.json` |
| Guardrail judge | Small | Code check only |
| Speech-to-text | Whisper | Typing |

Rate-limit protection: exponential backoff with jitter (3 retries), SQLite cache, semaphore of 3, about 1,500 tokens per turn, and an optional OpenAI-compatible fallback provider.

### 4.8 API
`POST /api/session`, `POST /api/chat`, `POST /api/voice`, `GET /api/schemes`, `GET /api/schemes/{id}`, `GET /api/checklist/{session_id}`, `GET /api/checklist/{session_id}/pdf`, `GET /api/health`, `POST/PUT /api/admin/schemes`, plus `POST /api/admin/schemes/{id}/verify` and `GET /api/stats`. Interactive documentation is served at `/docs`.

### 4.9 Frontend
The screens are Landing, Chat (message list, chips, mic, inline cards, profile confirmation), the scheme detail drawer, Checklist (checkboxes, PDF, WhatsApp share), About and Admin. All UI text is in `i18n/en.json` and `i18n/hi.json`. The layout is mobile-first at 360 px, with a 16 px base font (18 px in simple mode), WCAG AA colours and 44 px touch targets.

---

## Chapter 5 — Implementation

### 5.1 Technology stack
Python 3.12/3.13, FastAPI, Pydantic v2, LangGraph 1.x, the OpenAI Python SDK pointed at Groq, ChromaDB (embedded), SQLite (cache), fpdf2 with HarfBuzz (PDF), Next.js 16, React 19, Tailwind CSS 4, pytest, Docker, GitHub Actions, Render, Vercel and Hugging Face Spaces.

### 5.2 Module overview
| Module | Responsibility |
|---|---|
| `engine/rules.py` | Three-valued evaluator, rule-unit flattening, tree validation |
| `engine/matcher.py` | Per-scheme status and sorting by benefit value |
| `engine/followup.py` | Information-gain field selection |
| `engine/checklist.py` | Document merge, de-duplication and ordering |
| `agents/extract_rules.py` | Pattern extractor for Hindi, English and Hinglish (numbers, lakh/hazar, bigha, negation) |
| `agents/intake.py` | LLM JSON extraction, unit conversion in code, per-field validation, merge |
| `agents/intent.py`, `language.py` | Code-first classification with LLM fallback |
| `agents/explainer.py` | Template and LLM "why" lines with a number check, result summary |
| `agents/qa.py`, `scheme_lookup.py` | Target resolution, unknown-scheme detection, retrieval, grounded answer |
| `agents/guardrail.py` | Amount and name verification plus the LLM judge |
| `agents/graph.py` | LangGraph wiring and response assembly |
| `llm/client.py`, `router.py`, `cache.py` | Groq client, backoff, semaphore, cache, fallback, mock path |
| `rag/*` | Chunking, embeddings, ChromaDB index |
| `services/*` | Data store, sessions, PDF, text rendering, rate limit, runner |

### 5.3 Notable implementation details
- **Hinglish and Hindi extraction.** The extractor handles Devanagari digits, "1.5 lakh", "80 hazar", monthly-to-annual conversion, gender from verb agreement ("karti hoon" / "करता हूँ"), negation windows ("income tax nahi bharta"), children's ages kept separate from the user's age, and city names mapped to states.
- **Bigha conversion** is state-specific from `units.json` and always shown back for confirmation.
- **Graceful degradation.** Every LLM call carries a deterministic `mock()`, which is used in tests, without a key, and when providers fail.
- **"Someone else" mode** rewrites second-person templates into third person per language.
- **Profile editing** re-runs a variant of the graph that enters at the eligibility node.
- **PDF.** ReportLab mis-placed the Hindi short-i matra, so fpdf2 with HarfBuzz shaping and Noto Sans Devanagari is used (see DECISIONS.md #23).

### 5.4 Data curation
For each scheme the official page (pmkisan.gov.in, pmaymis.gov.in, jansuraksha, PIB backgrounders, myScheme, services.india.gov.in, Vikaspedia and Rajasthan department portals) was consulted. Amounts that could not be confirmed were omitted rather than guessed, and every gap is listed in DATA_TODO.md. Research surfaced several recent changes: MGNREGA replaced by the VB-G RAM G Act (1 July 2026, 125 days), the restructured PM SVANidhi, PM-JAY for all citizens aged 70+, and in Rajasthan the merger of Rajshree into Lado Protsahan (₹1.5 lakh), Chiranjeevi renamed as MAA Yojana (₹25 lakh), and the Kisan Samman Nidhi top-up raised to ₹3,000.

### 5.5 Screenshots
[Insert: landing page (Hindi), the chat with follow-up chips, scheme cards, the detail drawer, almost-eligible list, checklist page and Hindi PDF, and the admin panel.]

---

## Chapter 6 — Testing and Evaluation

### 6.1 Test strategy
- **Unit tests** (pytest, 151 in total): 31 operator cases (at least 3 per operator); group and unknown logic; for every one of the 60 schemes, an automatically constructed satisfying profile must be eligible, and violating each single-field rule must give "almost" with exactly that rule; follow-up scoring; checklist de-duplication; extractor, language and guardrail cases; data integrity; and end-to-end API flows in Hindi, English and Hinglish.
- **Mock mode.** All tests run offline with deterministic LLM responses (CI on every push).

### 6.2 Evaluation datasets
| Set | Size | Construction |
|---|---|---|
| Profiles | 100 | 12 archetypes × 3 languages; complete profiles; labels from the independent oracle |
| Extraction | 50 | Hand-written (17 en, 16 Hinglish, 17 hi); only explicitly stated fields are labelled |
| Hallucination | 100 | 90 generated questions about real schemes + 10 fake schemes |
| Out-of-scope | 20 | Weather, sports, films, coding, etc. |

**Labelling method.** `eval/oracle.py` encodes every scheme as hand-written Python predicates, independent of the JSON rules and the engine, and the engine is compared with it (differential testing).

### 6.3 Results (mock mode, from `backend/eval/results.md`)
| Test | Target | Result |
|---|---|---|
| Rule engine unit tests | 100% pass | 108/108 (all 151 suite tests pass) |
| Eligibility accuracy (100 profiles) | 100% | 100% |
| Extraction accuracy (50 messages) | ≥ 90% | 100% in mock mode (optimistic; see 7.3) · **[live LLM: X%]** |
| Hallucination (100 responses) | 0 invented | 0 invented; 10/10 fake schemes refused |
| Out-of-scope (20) | 100% | 20/20 |
| Language mirroring (150 inputs) | ≥ 95% | 100% |
| Latency (200 requests) | < 3 s | 20 ms average in mock mode · **[live: X s]** |
| Engine speed | < 50 ms | 0.2 ms |
| Usability (SUS) | ≥ 70 | **[after the study]** |
| Baseline vs manual search | Faster, more complete | **[after the study]** |

### 6.4 User study protocol
15–20 participants matching the personas; a counterbalanced within-subjects design (Sahay vs manual web search on tasks 1–2); task time and success; the SUS in English or Hindi; two open questions. The materials are in `user_study/`.

---

## Chapter 7 — Results and Discussion

### 7.1 Correctness of decisions
Because eligibility is computed by code, its accuracy depends only on whether the rules encode the schemes correctly. Agreement with an independently written oracle on 100 diverse profiles shows that the encoding is internally consistent. It cannot prove that the rules match current law. That is handled by source URLs, verification dates, the DATA_TODO review and the admin "mark verified" workflow.

### 7.2 Hallucination control
No invented amounts or scheme names appeared in 100 responses, and all fake schemes were refused. The main reasons are architectural. Decisions are made by code; summaries and "why" lines are generated from templates and checked for numbers; Q&A first resolves the scheme by name; and the guardrail exactly matches every ₹ amount against the sources. The remaining risk lies in claims that are not numbers or names (for example, step order), which the LLM judge only partly covers.

### 7.3 Extraction
The pattern extractor was developed alongside its test set, so its 100% mock-mode score is an upper bound. [Report the live-LLM accuracy here and discuss the error types, for example implicit gender, units and negation.] The hybrid design (LLM first, pattern extractor for gaps, code-side unit conversion) means that a weaker LLM loses fields rather than producing wrong numbers.

### 7.4 Efficiency of questioning
Information-gain selection asks only for the critical fields that are missing before showing results, and then one optional question per turn. In the demo case a single question (the state) is enough to show 12 schemes. [Add the average number of questions per conversation from the user study.]

### 7.5 Cost and performance
All components run on free tiers. Caching, small-model routing and template fallbacks keep LLM calls to about 2–4 per turn and make the system usable even when rate-limited.

### 7.6 Limitations
- Rules use proxies (a BPL card for SECC/NFSA lists; occupation for unorganised-worker status), and some details await human verification.
- Coverage is limited to central schemes and Rajasthan.
- Household-level conditions are reduced to single profile fields.
- The default hashing embeddings are weaker than neural embeddings for paraphrased questions.
- The evaluation profiles are synthetic; real conversations are messier.

### 7.7 Ethical considerations
The system collects no identifiers, stores no conversations, shows a disclaimer on every screen, links to the official sources, and shows "almost eligible" honestly rather than over-promising. Risks include over-trust in an unofficial tool, which is mitigated by the disclaimers and links, and exclusion of non-smartphone users, which future voice and WhatsApp access would partly address.

---

## Chapter 8 — Conclusion and Future Work

Sahay shows that an LLM agent can make welfare information accessible in users' own languages without giving up correctness. The design keeps the decision deterministic, puts the language model only where language is needed, verifies every output, and always has a deterministic fallback. It meets the PRD's accuracy, grounding, latency and cost targets in evaluation [and usability, once the study is done].

**Future work (PRD §5.3 stretch goals and beyond):** a WhatsApp bot interface; a third language (for example Bhojpuri or Bengali); text-to-speech replies for low-literacy users; an analytics dashboard of the most-matched schemes and missing documents; more states; automatic monitoring of source pages for changes; household profiles; e5 or hybrid BM25 retrieval; and a larger extraction set written by people outside the team.

---

### Appendix A — How to reproduce
See README.md sections 3–6. Run `python backend/eval/run_eval.py` to regenerate the evaluation table.

### Appendix B — Team contributions
[A: Data & rules · B: Agents · C: Backend & DevOps · D: Frontend & evaluation — describe each member's work.]
