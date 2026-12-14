# Sahay — *Your right, your help.*

**Live demo:** https://sahay-manns.vercel.app  
**Backend API:** https://sahay-backend-6c23.onrender.com ([health check](https://sahay-backend-6c23.onrender.com/api/health) · [API docs](https://sahay-backend-6c23.onrender.com/docs))  
**Code:** https://github.com/mannsvijay/sahay

Sahay is a multilingual AI agent that tells Indian citizens which government schemes they are eligible for, why, what documents they need and how to apply. Users can type or speak in Hindi, English or Hinglish. It covers **45 central schemes and 15 Rajasthan schemes**, and runs at **₹0** on the free Groq tier with free hosting.

> ⚠️ Sahay is not an official government service. Always confirm details on the official website before applying.

---

## Contents
1. [What is in this folder](#1-what-is-in-this-folder)
2. [How it works (architecture)](#2-how-it-works)
3. [Run it on your computer](#3-run-it-on-your-computer) (Windows and Linux/macOS)
4. [Get a free Groq API key](#4-get-a-free-groq-api-key)
5. [Mock mode vs real mode](#5-mock-mode-vs-real-mode)
6. [Tests and evaluation](#6-tests-and-evaluation)
7. [Deploy for free](#7-deploy-for-free-step-by-step) (Render + Vercel, or Hugging Face)
8. [Add or update schemes](#8-add-or-update-schemes)
9. [Troubleshooting](#9-troubleshooting)
10. [Documents for your project report](#10-documents-for-your-project-report)

---

## 1. What is in this folder

```
sahay/
├── backend/            FastAPI + LangGraph agents + rule engine + RAG (Python)
│   ├── app/            the application (see backend/app/... for each module)
│   │   └── data/       60 scheme JSON files, documents.json, units.json, fonts
│   ├── scripts/        sheet_to_json, json_to_sheet, validate_schemes, ingest_rag, warm_cache
│   ├── tests/          152 pytest tests (all run offline in mock mode)
│   └── eval/           100 test profiles, 50 extraction inputs, OOS + fake-scheme sets, run_eval.py
├── frontend/           Next.js + Tailwind web app (chat, cards, checklist, about, admin)
├── user_study/         SUS questionnaire (EN + HI), tasks, consent form, result templates
├── docs/               REPORT_DRAFT.md, VIVA_PREP.md, DEMO_SCRIPT.md
├── deploy/huggingface/ alternative backend hosting
├── docker-compose.yml  run everything with one command
├── render.yaml         one-click backend deploy on Render
├── DECISIONS.md        every deviation from the PRD, with reasons
└── DATA_TODO.md        which scheme details a human must spot-check
```

## 2. How it works

```mermaid
flowchart TD
    U[User: Hindi / English / Hinglish<br/>text or voice] --> FE[Next.js frontend<br/>chat, cards, checklist]
    FE -- HTTPS JSON --> API[FastAPI /api/chat]
    API --> G{{LangGraph agent graph}}
    G --> L[detect_language<br/>code + LLM fallback]
    L --> I[classify_intent]
    I -->|profile_info| IN[intake<br/>GPT-OSS 120B JSON + pattern extractor]
    IN --> SF[select_followup<br/>greedy information gain]
    SF -->|critical field missing| AF[ask_followup]
    SF -->|enough info| EL[eligibility<br/>RULE ENGINE - pure Python]
    EL --> EX[explain<br/>GPT-OSS 20B, numbers checked]
    I -->|scheme_question| RT[retrieve<br/>ChromaDB]
    RT --> AQ[answer_question<br/>GPT-OSS 120B, sources only]
    EX --> GR[guardrail<br/>code check + LLM check]
    AQ --> GR
    I -->|checklist_request| CL[build_checklist]
    GR --> R[respond]
    AF --> R
    CL --> R
    EL -. reads .-> DB[(schemes/*.json<br/>60 verified records)]
    RT -. reads .-> DB
    IN -. calls .-> GQ[Groq API<br/>cache + backoff + fallback]
    EX -. calls .-> GQ
    AQ -. calls .-> GQ
```

**The key design principle (say this in your viva):** *the LLM never decides eligibility.* Eligibility rules are structured JSON that plain Python code checks, so every result is reproducible, testable and explainable. The LLM is used only to understand free text, explain results in simple words, and answer questions from retrieved scheme text. A guardrail checks every ₹ amount and scheme name in a reply against the database.

## 3. Run it on your computer

You need **Python 3.11+** (3.12 recommended), **Node.js 20.9+** (22 LTS recommended) and **Git**.

### Linux / macOS
```bash
# 1. Get the code (or unzip sahay.zip) and enter the folder
cd sahay
cp .env.example .env            # then edit .env (see section 4); MOCK_LLM=true works without a key

# 2. Backend
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
# open http://localhost:8000/docs to see the API

# 3. Frontend (in a second terminal)
cd sahay/frontend
cp .env.example .env.local      # NEXT_PUBLIC_API_URL=http://localhost:8000
npm install
npm run dev
# open http://localhost:3000
```

### Windows (PowerShell)
1. Install Python from python.org: on the first installer screen, tick **"Add python.exe to PATH"**. Install **Node.js LTS** from nodejs.org and **Git** from git-scm.com.
2. Open **PowerShell** in the `sahay` folder: in File Explorer, open the folder, click the address bar, type `powershell` and press Enter.
3. Run:
```powershell
copy .env.example .env
notepad .env                    # set MOCK_LLM=true for now, or paste your Groq key

cd backend
py -3.12 -m venv .venv
# If the next line says "running scripts is disabled", first run:
#   Set-ExecutionPolicy -Scope CurrentUser RemoteSigned   (answer Y)
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```
4. Open a **second** PowerShell window in `sahay\frontend`:
```powershell
copy .env.example .env.local
npm install
npm run dev
```
5. Open http://localhost:3000 in Chrome or Edge.

### With Docker (any OS)
Install Docker Desktop, then from the `sahay` folder run `docker compose up --build`, and open http://localhost:3000.

## 4. Get a free Groq API key
1. Go to **https://console.groq.com** and sign in (Google or email).
2. In the left menu, click **API Keys**, then **Create API Key**. Give it a name such as `sahay` and click **Submit**.
3. Copy the key; it starts with `gsk_` and is shown only once.
4. Open `sahay/.env` and set:
   ```
   GROQ_API_KEY=gsk_your_key_here
   MOCK_LLM=false
   ```
5. Restart the backend. `http://localhost:8000/api/health` should now show `"mock_llm": false, "llm_configured": true`.

The default models are `openai/gpt-oss-120b` (MODEL_LARGE) and `openai/gpt-oss-20b` (MODEL_SMALL). The Llama models named in the PRD were retired by Groq on 16 Aug 2026 (see DECISIONS.md #35). GPT-OSS models are reasoning models, so Sahay hides their reasoning and gives them extra tokens (`LLM_REASONING_*` settings); you do not need to change these.

Groq's model list changes. If you get "model not found", open the **Models** page in the Groq console and update `MODEL_LARGE`, `MODEL_SMALL` and `MODEL_STT` in `.env`; nothing is hard-coded. Never commit `.env` to GitHub; it is already in `.gitignore`.

**Optional fallback provider.** Any OpenAI-compatible free tier works. Set `FALLBACK_API_KEY`, `FALLBACK_BASE_URL`, `FALLBACK_MODEL_LARGE` and `FALLBACK_MODEL_SMALL` (for example, OpenRouter: base URL `https://openrouter.ai/api/v1` with a free model name from its model list).

## 5. Mock mode vs real mode
| | `MOCK_LLM=true` | `MOCK_LLM=false` + Groq key |
|---|---|---|
| Needs internet / key | No | Yes |
| Understanding text | Pattern extractor (Hindi, English, Hinglish) | GPT-OSS 120B JSON extraction + pattern extractor for gaps |
| Explanations / answers | Templates built from scheme data | LLM rewrites in simple language, then checked by the guardrail |
| Voice | Returns a fixed demo sentence | Groq Whisper |
| Use it for | Tests, CI, offline demo backup | The real demo |

Even in real mode, if Groq is rate-limited or down, Sahay automatically falls back to the mock path, so it still answers from the database.

## 6. Tests and evaluation
```bash
cd backend
source .venv/bin/activate         # Windows: .\.venv\Scripts\Activate.ps1
python scripts/validate_schemes.py     # checks all 60 scheme files
python -m pytest -q                    # 152 tests, offline, mock mode is forced
python eval/run_eval.py                # PRD section 16 table -> eval/results.md
```
Results in mock mode: rule tests pass, eligibility 100% on 100 profiles, 0 invented schemes or amounts on 100 Q&A responses, 10/10 fake schemes refused, 20/20 out-of-scope questions redirected, and an average reply time of about 20 ms. Run `eval/run_eval.py` again with your Groq key to get the real-LLM extraction number for the report (the mock number is optimistic; see DECISIONS.md #32). The Usability and Baseline rows fill in after you run the user study (`user_study/README.md`).

## 7. Deploy for free (step by step)

First push the `sahay` folder to a **GitHub** repository:
```bash
cd sahay
git init && git add . && git commit -m "Sahay v1"
# on github.com: click + (top right) > New repository > name it "sahay" > Create repository, then:
git remote add origin https://github.com/YOUR_NAME/sahay.git
git branch -M main && git push -u origin main
```

### Option A: Backend on Render, frontend on Vercel (recommended)

This is how the live demo is hosted: backend at `https://sahay-backend-6c23.onrender.com`, frontend at `https://sahay-manns.vercel.app`.

**Backend on Render**
1. Go to **https://dashboard.render.com** and sign up with GitHub.
2. Click **New +** (top right) and choose **Blueprint**.
3. Select your `sahay` repository and click **Connect**. Leave **Blueprint Path** empty (it defaults to `render.yaml` in the repo root).
4. It asks for the values marked `sync: false`:
   - `GROQ_API_KEY`: your `gsk_...` key
   - `ALLOWED_ORIGINS`: put `http://localhost:3000` for now (you will change this after deploying the frontend)
5. Click **Apply**. The first build takes 5–10 minutes. When it says **Live**, copy the URL (ours is `https://sahay-backend-6c23.onrender.com`) and open `<URL>/api/health`. It should show `"schemes":60`, `"llm_configured":true` and `"mock_llm":false`.
6. Your admin token was generated automatically. Find it under **sahay-backend → Environment → ADMIN_TOKEN**.

**Frontend on Vercel**
1. Go to **https://vercel.com** and sign up with GitHub.
2. Click **Add New…** and choose **Project**, then **Import** your `sahay` repository.
3. Next to **Root Directory**, click **Edit** and choose `frontend`.
4. **Application Preset** shows Next.js (set by `vercel.json`); leave the build settings as they are. Open **Environment Variables** and add `NEXT_PUBLIC_API_URL` = your Render URL, for example `https://sahay-backend-6c23.onrender.com` (no trailing slash).
5. Click **Deploy**. When it finishes, copy your site URL (ours is `https://sahay-manns.vercel.app`).
6. Go back to Render: **sahay-backend → Environment → ALLOWED_ORIGINS**, set it to your Vercel URL, and click **Save, rebuild, and deploy**. Write it **without a trailing slash** (`https://sahay-manns.vercel.app`, not `https://sahay-manns.vercel.app/`), or the browser blocks every request and the site shows "Could not reach Sahay". To allow local testing too, separate addresses with a comma: `https://sahay-manns.vercel.app,http://localhost:3000`.
7. Open the site, send `Main 45 saal ka kisan hoon, 5 bigha zameen hai, saal ki kamai 80 hazar`, tap **Rajasthan**, and check that scheme cards appear.

**Keep it awake for demos.** Free Render services sleep after about 15 minutes without traffic, and the first request then takes around 30–60 seconds.
1. Create a free account at **https://uptimerobot.com**.
2. Click **+ New monitor**, choose type **HTTP(s)**, set URL = `<your Render URL>/api/health` (ours: `https://sahay-backend-6c23.onrender.com/api/health`) and drag the interval slider to **5 minutes** (the default 15 minutes is too close to Render's sleep timer), then click **Create monitor**.
3. On demo day, also open the site yourself 2 minutes before you present.

### Option B: Backend on a Hugging Face Docker Space
1. Go to **https://huggingface.co**, click your avatar, choose **New Space**, pick SDK **Docker** with the **Blank** template and visibility **Public**, then click **Create Space**.
2. Clone the Space repository it shows you. Into it, copy `backend/app`, `backend/requirements.txt`, `backend/requirements-ml.txt`, `deploy/huggingface/Dockerfile` and `deploy/huggingface/README.md`. Then `git add . && git commit -m sahay && git push`.
3. In the Space, open **Settings → Variables and secrets** and add the secrets `GROQ_API_KEY` and `ADMIN_TOKEN`, plus the variable `ALLOWED_ORIGINS` = your Vercel URL. Optionally, for real multilingual embeddings, add the variable `EMBEDDING_BACKEND=sentence_transformers` and change `ARG WITH_ML=0` to `ARG WITH_ML=1` in the Space's Dockerfile (a Space has enough RAM for it).
4. The API URL is `https://YOUR_NAME-SPACE_NAME.hf.space`. Use it as `NEXT_PUBLIC_API_URL` in Vercel.

## 8. Add or update schemes
**Rule:** every amount, limit and condition must come from the scheme's official page, never from memory or AI output. Record the `source_url` and the date.

- **Edit one scheme:** open `backend/app/data/schemes/central/<id>.json` (or `state/`), change it, update `last_verified` and `verified_by`, then run `python scripts/validate_schemes.py` and `pytest`.
- **Work as a team in a spreadsheet (PRD 8.6):**
  ```bash
  python scripts/json_to_sheet.py schemes.csv      # export all schemes; upload to Google Sheets
  # ...two members verify rows against official sources, then File > Download > CSV...
  python scripts/sheet_to_json.py schemes.csv --dry-run   # check
  python scripts/sheet_to_json.py schemes.csv             # write JSON files
  python scripts/validate_schemes.py
  ```
  `scripts/scheme_template.csv` shows the column format with two example rows. In list cells (documents, steps, category, aliases), separate items with ` | `.
- **Admin panel** (`/admin` on the website): paste the `ADMIN_TOKEN`, click **Load schemes**, pick a scheme, edit the JSON, then click **Save** or **Mark verified**. On free hosts these edits disappear when the service restarts, so copy final changes into the repo.
- **Rule format:** `{"all": [ {"field": "age", "op": "gte", "value": 60}, {"any": [ ... ]} ]}`. The operators are `eq, neq, in, not_in, gt, gte, lt, lte, is_true, is_false`, and the field names are listed in `backend/app/models/schemas.py` (`PROFILE_FIELDS`). A new document id must first be added to `documents.json` with English and Hindi names.
- After editing, restart the backend; the RAG index rebuilds automatically.

## 9. Troubleshooting
| Problem | Fix |
|---|---|
| `pip install` fails building `chromadb` / `uharfbuzz` on Windows | Use Python 3.12 (wheels exist). Update pip first: `python -m pip install -U pip`. If chromadb still fails, remove it from requirements: Sahay automatically uses its built-in search. |
| Frontend shows "Could not reach Sahay" | Is the backend running on port 8000? Check `NEXT_PUBLIC_API_URL` in `frontend/.env.local`, then restart `npm run dev`. On Render, check `ALLOWED_ORIGINS` matches your Vercel URL exactly (https, no trailing slash). |
| GitHub Actions fails at "Validate scheme data" with `last_verified is in the future` | CI runs in UTC. The validator allows one day of grace; make sure `scripts/validate_schemes.py` has `date.today() + timedelta(days=1)`. |
| `/api/health` shows `"mock_llm": true` although you set a key | The key is in the wrong `.env`. It must be `sahay/.env` or `sahay/backend/.env`. Also check that `MOCK_LLM=false`, then restart. |
| Groq error 429 (rate limit) | Sahay retries with backoff and then falls back to templates. Run `python scripts/warm_cache.py` before a demo to pre-cache the demo conversations. |
| "model not found" or `mock_llm` stays true on Render | Update `MODEL_*` in `.env` (and in Render → Environment) from the Groq console's Models page. Check for typos such as `gpt-oss-20bt`. |
| Microphone button missing | Voice needs HTTPS (or localhost) and a browser with MediaRecorder (Chrome or Edge). Allow microphone access when asked. |
| Hindi shows as boxes in the PDF | `backend/app/data/fonts/` must contain the two Noto Sans Devanagari `.ttf` files, and `uharfbuzz` must be installed. |
| First request on Render takes 50 seconds | The free instance was asleep. Set up the UptimeRobot monitor (section 7). |
| Port already in use | `uvicorn app.main:app --port 8001` and update `NEXT_PUBLIC_API_URL`, or close the other program. |

## 10. Documents for your project report
- `docs/REPORT_DRAFT.md`: a full report draft with all 8 chapters, a literature review with checked references, and architecture, sequence and ER diagrams.
- `docs/VIVA_PREP.md`: 40 likely viva questions with answers.
- `docs/DEMO_SCRIPT.md`: the 5-minute demo, with a backup plan.
- `DECISIONS.md` and `DATA_TODO.md`: be ready to discuss both.
- `backend/eval/results.md`: the latest evaluation table (regenerate it with your Groq key).

Licences: code is yours to submit. The Noto Sans Devanagari font is under the SIL Open Font License. The SUS questionnaire is from Brooke (1996) and is free to use with attribution.