# MathSummer

Web app that ingests math problems (Bulgarian, 2nd grade) from the `data/` folder,
classifies them into categories using an LLM, and generates **new, similar**
problems on demand — downloadable as a Word (.docx) worksheet with a separate answer key.

The LLM is **Azure OpenAI** (a vision-capable chat deployment, e.g. `gpt-4o`).

## How it works

```
data/ (jpg, pdf, docx)
   │  ① Ingest        — vision for photos/scans, text parsing for docx/text-PDFs
   ▼
problem bank  (backend/store/problems.json)
   │  ② Discover      — LLM proposes a category taxonomy (FIRST RUN ONLY)
   ▼                    → saved to backend/config/categories.json
category set  (reused as a fixed vocabulary on later runs)
   │  ③ Classify      — each problem tagged with a category from the saved set
   ▼
   ④ Generate         — user picks N + per-category counts (X, Y, Z…)
                        → LLM creates variants (changed numbers/names/objects)
                        → Word (.docx) worksheet + answer key
```

The category set is **discovered once and persisted**. Re-running discovery reuses
the saved config unless you explicitly force re-discovery. You can also hand-edit
categories in the UI (tab 2).

## Project layout

```
backend/    FastAPI app, services, JSON stores, Azure OpenAI client
frontend/   React + Vite UI (3 tabs: Анализ · Категории · Генериране)
data/       your source materials (already present)
```

## Setup

> **One-line start (Windows):** once the backend venv and `backend\.env` exist
> (steps below), run `./dev.ps1` from the project root to launch **both** servers
> in separate windows. It auto-installs frontend deps if needed.

### 1. Backend

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt   # Windows
# source .venv/bin/activate && pip install -r requirements.txt   # macOS/Linux

cp .env.example .env        # then edit .env with your Azure OpenAI values
```

Fill in `backend/.env`:

```
AZURE_OPENAI_ENDPOINT=https://<your-resource>.openai.azure.com/
AZURE_OPENAI_API_KEY=<key>
AZURE_OPENAI_API_VERSION=2024-08-01-preview
AZURE_OPENAI_DEPLOYMENT=<your gpt-4o deployment name>
```

Run the API:

```bash
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

API docs at http://localhost:8000/docs

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 — the dev server proxies `/api` to the backend on :8000.

### 3. Run both at once (Windows)

From the project root:

```powershell
./dev.ps1
```

Starts the backend (:8000, `--reload`) and frontend (:5173) in two windows, runs
`npm install` if `frontend/node_modules` is missing, and warns if `backend\.env`
is absent. Close the spawned windows to stop the servers. If script execution is
blocked, run it as `powershell -ExecutionPolicy Bypass -File .\dev.ps1`.

## Usage

1. **Анализ на данните** (tab 1): *Анализирай данните* → *Открий категории* → *Класифицирай*.
   (Ingest + classify call the LLM once per file/batch, so the first run takes a while.)
2. **Категории** (tab 2): review / rename / trim the saved categories.
3. **Генериране** (tab 3): set the total N and per-category counts, then
   *Изтегли Word* for a worksheet + answer key, or *Преглед* to see them inline.

## Notes

- **Output format**: worksheets are generated as Word `.docx`
  (`backend/app/services/docx_export.py`). Word renders Cyrillic natively, so no
  font setup is needed.
- **Costs**: ingestion sends every image/scanned page to the vision model. The
  problem bank and category set are cached in `backend/store` and `backend/config`,
  so you only pay for ingestion/classification once (until you re-run them).
- **Re-discovery**: use *Преоткрий наново* (tab 1) to regenerate the taxonomy from
  scratch — this overwrites `categories.json` and you should re-classify afterwards.
```
