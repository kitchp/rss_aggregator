# RSS Aggregator

**Newsletter brand-intelligence pipeline with a FastAPI backend and React frontend.**

The RSS Aggregator fetches newsletters from Gmail, processes them through a 10-step AI pipeline powered by OpenAI, and produces a formatted Excel report that can be sent by email or downloaded directly from the web UI.

---

## Table of contents

1. [Architecture](#architecture)
2. [Project structure](#project-structure)
3. [Prerequisites](#prerequisites)
4. [Local setup](#local-setup)
   - [Backend](#backend-setup)
   - [Frontend](#frontend-setup)
5. [Environment variables](#environment-variables)
6. [Running in development](#running-in-development)
7. [Running in production](#running-in-production)
8. [Pipeline steps](#pipeline-steps)
9. [Cloud deployment (Google Cloud Run)](#cloud-deployment)
10. [Contributing](#contributing)

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Browser                              │
│   React + Vite + TypeScript + Tailwind CSS (port 5173)      │
└────────────────────┬────────────────────────────────────────┘
                     │  REST + WebSocket  (/api/*)
┌────────────────────▼────────────────────────────────────────┐
│                  FastAPI backend  (port 8000)                │
│  POST /api/pipeline/run      — start a pipeline job         │
│  GET  /api/pipeline/status   — poll step-by-step progress   │
│  WS   /api/pipeline/logs     — stream live console output   │
│  GET  /api/reports/latest    — report metadata              │
│  GET  /api/reports/download  — file download                │
└────────────────────┬────────────────────────────────────────┘
                     │  subprocess (cwd = project root)
┌────────────────────▼────────────────────────────────────────┐
│            Pipeline scripts  a_*.py … k_*.py                │
│  Gmail API · OpenAI API · local filesystem / GCS            │
└─────────────────────────────────────────────────────────────┘
```

The Vite dev server proxies all `/api/*` requests to the FastAPI backend, so the
frontend never needs to know the backend URL during development.

---

## Project structure

```
RSS Aggregator/
├── backend/                    # FastAPI application
│   ├── main.py                 # App factory, CORS, router registration
│   ├── models.py               # Pydantic request / response schemas
│   ├── requirements.txt        # Backend-only Python dependencies
│   ├── routers/
│   │   ├── pipeline.py         # /api/pipeline/* endpoints + WebSocket
│   │   └── reports.py          # /api/reports/* endpoints
│   └── pipeline/
│       └── orchestrator.py     # Job lifecycle, subprocess runner, log broadcast
│
├── frontend/                   # React application
│   ├── index.html
│   ├── vite.config.ts          # Vite config with /api proxy
│   ├── tailwind.config.js
│   ├── package.json
│   └── src/
│       ├── App.tsx             # Root component, layout
│       ├── types.ts            # Shared TypeScript types
│       ├── api/client.ts       # Typed fetch + WebSocket wrappers
│       ├── hooks/
│       │   ├── usePipelineJob.ts   # Polling hook for job status
│       │   └── useLogStream.ts     # WebSocket hook for live logs
│       └── components/
│           ├── PipelineControls.tsx  # Date range, email options, submit
│           ├── ProgressTracker.tsx   # Step-by-step progress display
│           ├── ConsoleOutput.tsx     # Scrollable live console
│           └── DownloadReport.tsx    # Download button for Excel output
│
├── a_new_email_connection.py   # Step 1  — fetch emails from Gmail
├── b_new_process_emails.py     # Step 2  — clean, translate, detect sponsors
├── c_export_data.py            # Step 3  — filter by date, export to JSON
├── d_brand_summary_builder.py  # Step 4  — parallel brand extraction (OpenAI)
├── e_summary_refinement.py     # Step 5  — filter & enrich brand summaries
├── f_summary_consolidation.py  # Step 6  — generate editorial summaries
├── g_final_summary.py          # Step 7  — cross-newsletter brand summary
├── h_pdf_data_prep.py          # Step 8  — structure data for output
├── i_pdf_gen.py                # PDF generator (optional, called standalone)
├── j_excel_gen.py              # Step 9  — build multi-sheet Excel workbook
├── k_send_email.py             # Step 10 — email report via Gmail API
│
├── gmail_auth.py               # Centralised Gmail OAuth2 handler
├── api_key_utils.py            # OpenAI key loader (Secrets Manager / env / file)
├── gcs_utils.py                # GCS read/write helpers
├── summary_generation.py       # Shared AI summarisation utilities
├── run_pipeline.py             # Optional CLI runner
│
├── tests/                      # Test scripts
│   ├── test_auth.py
│   ├── test_date_range.py
│   ├── test_fallback_logic.py
│   └── QA/
│       └── qa_sponsorship.py
│
├── Dockerfile                  # Multi-stage container build
├── requirements.txt            # Full Python dependency list
├── .gitignore
└── README.md
```

---

## Prerequisites

| Tool | Version |
|------|---------|
| Python | 3.11+ |
| Node.js | 20+ |
| npm  | 10+ |

You also need:

- A **Gmail API** client secret JSON and a valid `token.json` (run `python gmail_auth.py` once locally to authorise).
- An **OpenAI API key**.
- *(Optional)* A **Google Cloud Storage** bucket for cloud deployments.

---

## Local setup

### Backend setup

```bash
# 1. Create and activate a virtual environment
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate

# 2. Install all dependencies (pipeline + backend)
pip install -r requirements.txt
pip install -r backend/requirements.txt

# 3. Copy the example env file and fill in your secrets
cp .env.example .env
```

### Frontend setup

```bash
cd frontend
npm install
```

---

## Environment variables

Create a `.env` file in the project root (never commit this file):

```dotenv
# ── OpenAI ──────────────────────────────────────────────────
OPENAI_API_KEY=sk-...

# ── Gmail OAuth ─────────────────────────────────────────────
# Path to your OAuth client secret JSON
GMAIL_CLIENT_SECRET_FILE=API_secret/gmailrss/client_secret_*.json

# ── Email delivery ──────────────────────────────────────────
# Optional: override default recipients when sending reports
# RECIPIENT_EMAIL=you@example.com

# ── Google Cloud Storage (cloud deployment only) ─────────────
# GCS_BUCKET=your-bucket-name

# ── Cloud Secrets Manager (cloud deployment only) ─────────────
# OPENAI_API_KEY_SECRET_NAME=openai-api-key
# GMAIL_TOKEN_SECRET_NAME=gmail-token
# GMAIL_CLIENT_SECRET_SECRET_NAME=gmail-client-secret

# ── Backend ──────────────────────────────────────────────────
# URL of the React frontend (used for CORS in production)
# FRONTEND_URL=https://your-frontend.example.com
```

For **cloud deployment** the API key and Gmail token can be stored in
Google Cloud Secret Manager instead of the `.env` file — see the
`api_key_utils.py` and `gmail_auth.py` modules for the full lookup order.

---

## Running in development

### Start both servers with one command

```bash
# Terminal 1 — backend (from project root)
source venv/bin/activate
uvicorn backend.main:app --reload --port 8000

# Terminal 2 — frontend
cd frontend
npm run dev
```

Open **http://localhost:5173** in your browser.  
Interactive API docs are available at **http://localhost:8000/api/docs**.

> **Note:** The Vite dev server automatically proxies all `/api/*` requests to
> `localhost:8000`, so no extra CORS or URL configuration is needed.

---

## Running in production

### Build the frontend

```bash
cd frontend
npm run build          # outputs to frontend/dist/
```

Serve `frontend/dist/` with any static host (Nginx, Cloudflare Pages, etc.) and
point `VITE_API_URL` at the backend URL in your build environment:

```bash
VITE_API_URL=https://api.your-domain.com npm run build
```

### Start the backend

```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --workers 1
```

> Use **one worker** — the in-process job store (`_jobs` dict) is not shared
> across workers.  For a multi-worker setup, replace the dict with Redis.

### Docker

```bash
docker build -t rss-aggregator .
docker run -p 8000:8000 \
  -e OPENAI_API_KEY=sk-... \
  -e GMAIL_TOKEN_JSON='...' \
  rss-aggregator
```

---

## Pipeline steps

Each step runs as a child process from the project root so that all relative
file paths (e.g. `emails/`, `summaries/`, `excel_reports/`) resolve correctly.

| # | Script | What it does |
|---|--------|-------------|
| 1 | `a_new_email_connection.py` | Connects to Gmail via OAuth, fetches newsletters from the RSS label for the selected date range, saves raw JSON. |
| 2 | `b_new_process_emails.py` | Parses HTML, detects non-English content and translates it, identifies newsletter sponsors, builds `complete_email_data.csv`. |
| 3 | `c_export_data.py` | Filters the master CSV by the requested date range, exports `filtered_emails.json`. |
| 4 | `d_brand_summary_builder.py` | Runs in parallel (ThreadPoolExecutor) to extract brand mentions from each email using regex + OpenAI.  Produces `level_1_priority_summary`. |
| 5 | `e_summary_refinement.py` | Filters out non-brand mentions, generates one-line brand overviews, produces `level_2_refined_priority_summary`. |
| 6 | `f_summary_consolidation.py` | Generates AI-written editorial summaries for each brand–email pair. |
| 7 | `g_final_summary.py` | Aggregates all mentions per brand across all newsletters into a single final summary. |
| 8 | `h_pdf_data_prep.py` | Reshapes data into the report structure (priority brands / other brands / source list). |
| 9 | `j_excel_gen.py` | Builds the formatted multi-sheet Excel workbook and saves it to `excel_reports/`. |
| 10 *(optional)* | `k_send_email.py` | Attaches the Excel file and sends it via Gmail API. |

Data flows through local directories at the project root:

```
emails/            raw Gmail JSON
filtered_emails/   date-filtered email JSON
summaries/         level 1 → 3 + final summaries
pdf_gen_data/      structured data for output generators
excel_reports/     finished Excel workbooks
```

---

## Cloud deployment

For Google Cloud Run deployment:

1. Store secrets in **Google Cloud Secret Manager**:
   - `openai-api-key` — your OpenAI key
   - `gmail-token` — contents of `token.json`
   - `gmail-client-secret` — your OAuth client secret JSON

2. Create a **GCS bucket** and set `GCS_BUCKET` — the pipeline will read/write
   all intermediate data there instead of the local filesystem.

3. Build and push the Docker image:

   ```bash
   gcloud builds submit --tag gcr.io/PROJECT_ID/rss-aggregator
   gcloud run deploy rss-aggregator \
     --image gcr.io/PROJECT_ID/rss-aggregator \
     --region europe-west1 \
     --set-env-vars GCS_BUCKET=your-bucket,OPENAI_API_KEY_SECRET_NAME=openai-api-key \
     --set-secrets GMAIL_TOKEN_JSON=gmail-token:latest
   ```

---

## Contributing

1. Fork the repo and create a feature branch.
2. Follow the existing code style (Black for Python, TypeScript strict mode).
3. Keep pipeline scripts self-contained — they are called as subprocesses and
   must work when run directly from the project root.
4. Open a pull request with a clear description of the change.
