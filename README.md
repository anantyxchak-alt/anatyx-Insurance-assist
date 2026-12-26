# Anatyx — Insurance Bill Coverage Assistant

Anatyx helps patients, hospital billing desks, insurance advisors, and corporate HR teams understand health insurance bills **before** they get surprised at discharge or settlement.

> **Demo Disclaimer:** This repository uses **synthetic sample data only**. Do not upload real patient documents without completing legal/DPDP Act 2023 review, enterprise zero-retention vendor agreements, and India-region hosting. Results are estimates only — not an insurer claim decision, legal advice, or medical advice.

---

## Architecture at a Glance

- **Frontend (`/frontend`):** Next.js 15 (App Router) + React 19 + TypeScript + Tailwind CSS
  - Main hub (`/`) + **4 dedicated persona pages**:
    - `/patients` — Patient & Family
    - `/hospitals` — Hospital Billing Desk
    - `/agents` — Insurance Agent / Advisor
    - `/employers` — Corporate HR & Group Health Benefits
  - Full interactive flow: `/check` (upload + 1-click Guest Demo Mode) → `/check/[id]/review` (Step 3 human confirmation) → `/check/[id]/results` (verdicts + citation drawer + math trace + delete data) → `/check/[id]/letter` (query/appeal letter studio)
  - `/privacy` — Interactive live PII redaction preview & DPDP checklist
- **Backend (`/backend`):** Python + FastAPI + Pydantic
  - **Deterministic Rules Engine (`app/core/rules_engine.py`):** Exact `Decimal` math for exclusions, room-rent daily caps, proportionate deductions, ICU caps, deductibles, co-pay, and sum insured caps. AI **never** computes rupees.
  - **PII Masking Middleware (`app/core/pii_masker.py`):** Redacts Indian PAN, Aadhaar, phone numbers, email, DOB, policy IDs, UHID, and names *before* calling Gemini.
  - **Hybrid Clause Search (`app/core/clause_search.py`):** Combines keyword/BM25 (`tsvector` in Postgres) + semantic vectors (`pgvector` + Gemini `text-embedding-004`) via Reciprocal Rank Fusion (RRF). Includes a zero-dependency local fallback for instant demo mode.
  - **Gemini API Client (`app/core/gemini_client.py`):** Structured JSON output extraction, Vision OCR fallback for scanned bills, embeddings, and letter drafting.
- **Sample Data (`/sample_data`):** Pure-Python generator producing:
  - 1 realistic synthetic policy wording PDF (6 pages, 12 clauses)
  - 1 matching policy schedule PDF
  - 5 synthetic hospital bill PDFs (including the worked ₹70,000 example, clean bill, co-pay/deductible, ambiguous/`needs_checking`, and ICU + proportionate + fixed implant)
  - Hand-worked JSON ground truth & structured clause bank

---

## Quickstart

### 1. Generate Synthetic PDFs & Ground Truth (zero external deps)
```bash
python3 sample_data/generate_samples.py
```

### 2. Run Backend Tests & Golden QA Scorecard (zero external deps)
```bash
python3 -m unittest discover -s backend/tests -v
python3 backend/eval/run_eval.py
```

### 3. Run the FastAPI Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Optional: add GEMINI_API_KEY & DATABASE_URL
uvicorn app.main:app --reload --port 8000
```
Open API docs: http://localhost:8000/docs

### 4. Run the Next.js Frontend
Requires Node.js 20+:
```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```
Open app: http://localhost:3000

### 5. Full Stack via Docker (with PostgreSQL 16 + `pgvector`)
```bash
docker compose up --build
```

---

## Project Structure

```text
anatyx/
├── sample_data/
│   ├── generate_samples.py
│   ├── policies/          # Synthetic wording + schedule PDFs
│   ├── bills/             # 5 synthetic hospital bill PDFs
│   └── golden/            # Ground-truth JSON + clause bank
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/          # rules_engine, pii_masker, clause_search, gemini_client, ocr_pipeline, letter_generator
│   │   ├── db/            # schema_pgvector.sql + local demo store
│   │   └── models/        # Pydantic schemas
│   ├── eval/run_eval.py
│   ├── tests/test_core.py
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/app/           # /, /patients, /hospitals, /agents, /employers, /check/*, /privacy
│   ├── src/components/    # Navbar, Footer, DisclaimerBanner, CitationDrawer, PersonaPilotForm
│   └── src/lib/           # API client, types, demo fallback data
└── docker-compose.yml
```
