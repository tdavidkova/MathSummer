# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A FastAPI + React app that ingests scanned/photographed Bulgarian 2nd-grade math
problems from `data/`, has an LLM classify them into a discovered taxonomy, then
generates new variants on demand as a Word worksheet + answer key. All LLM calls
go to **Azure OpenAI** (vision-capable chat deployment, e.g. `gpt-4o`) via
`backend/app/llm.py`.

**All prompts and user-facing UI text are in Bulgarian.** When editing prompts in
`backend/app/services/*.py` or labels in `frontend/src/`, stay in Bulgarian — the
model is instructed to produce Bulgarian problem text, and mixed-language prompts
degrade output.

## Commands

```powershell
./dev.ps1            # starts backend (:8000, --reload) + frontend (:5173) in two windows
```

Individually:

```bash
# backend — must run from backend/ so the relative DATA_DIR/CONFIG_DIR/STORE_DIR resolve
cd backend && .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# frontend
cd frontend && npm run dev      # or: npm run build
```

First-time backend setup:

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cp .env.example .env             # then fill in Azure OpenAI values
```

Interactive API docs: http://localhost:8000/docs — the fastest way to exercise a
single pipeline stage without clicking through the UI.

There is **no test suite and no linter configured**. Verification is manual via
`/docs` or the UI.

Docker / Azure Container Instances deploy commands live in `az container create \`.txt`
(gitignored via `*.txt`). Build with `az acr build --registry mathappacr --image mathapp:latest .`

## Architecture

### Four-stage pipeline, each stage persisted to a JSON file

```
data/*.{jpg,png,pdf,docx}
  ① POST /api/ingest    extraction.py   → backend/store/problems.json
  ② POST /api/discover  classification.py → backend/config/categories.json  (once)
  ③ POST /api/classify  classification.py → writes category_id back into problems.json
  ④ POST /api/generate  generation.py   → GeneratedProblem[] (not persisted)
     POST /api/generate/docx → docx_export.py → .docx stream
```

The two JSON files **are the entire database** — there is no DB, no migrations, no
caching layer beyond these files. `storage.py` is the only module that touches
them. Stages are expensive (one or more LLM calls per file/batch), so re-running
① or ③ means paying again; the JSON files exist precisely to avoid that.
`backend/store/problems.json` and `backend/config/categories.json` are both
**committed to the repo** — they carry the current problem bank and taxonomy, so
running ingest/classify locally will produce diffs in them.

Note the deliberate asymmetry: `categories.json` lives in `config/` (curated,
user-editable via `PUT /api/categories` and the Категории tab) while
`problems.json` lives in `store/` (machine-generated). Discovery is
**idempotent** — `/api/discover` returns the saved set unless called with
`?force=true`, which overwrites it and invalidates existing `category_id`s, so a
re-classify must follow.

### Category IDs are slugified Bulgarian names

`classification._slugify` turns `"Събиране и изваждане"` into
`"събиране-и-изваждане"` — Cyrillic, not ASCII. These IDs are the join key between
problems, categories, generation quotas, and the `COMPOUND_CATEGORY_IDS` setting.
Renaming a category's `name` in the UI does **not** change its `id`, which is what
keeps existing classifications valid.

### Compound categories

`Settings.compound_category_ids` (default `събиране-и-изваждане,умножение-и-деление`)
marks categories whose problems are one-liners. `generation._generate_for_category`
branches on this: for those IDs it asks for `count` problems each containing
`compound_subcount` (default 3) numbered sub-exercises on separate lines, instead
of `count` standalone problems. That's why `docx_export._add_multiline` exists —
generated `text`/`answer` fields can contain `\n` and must render as soft line
breaks in Word.

Because the defaults are Cyrillic slugs derived from a *discovered* taxonomy, a
forced re-discovery can produce differently-named categories and silently
disable compound grouping. Check the IDs match after `?force=true`.

### Extraction dispatch

`extraction.extract_file` routes by extension. PDFs are per-page hybrid: a page
with ≥`TEXT_PAGE_MIN_CHARS` (80) of embedded text is split by an LLM text call;
otherwise the page is rendered at 200 DPI via PyMuPDF and sent to vision. Images
always go to vision. `.docx` text (paragraphs + table cells) goes through the same
LLM splitter. Ingest is fault-tolerant per file — a failure is collected into
`IngestResponse.files_skipped` rather than aborting the run.

### LLM conventions

Every call goes through `llm.chat_json`, which forces
`response_format={"type": "json_object"}` and returns a parsed dict. Consequently
every prompt must name its expected top-level key and every consumer must tolerate
missing/malformed fields — see `_clean_list` in extraction.py, the index/id
validation loop in `classify_problems`, and `_as_text` in generation.py. Follow
that pattern when adding a call; there is no schema validation layer.

Temperatures are intentional: `0.0` for extraction/classification, `0.3` for
discovery, `0.8` for generation.

`get_settings()` is `@lru_cache`d and the `AzureOpenAI` client is a module-level
singleton — changing `.env` requires a process restart, which `--reload` handles.

### Frontend

React 18 + Vite, no router and no state library. `App.jsx` holds a tab string and
the `/api/status` payload, passing `onChange={refresh}` down so views can trigger a
status re-fetch after a mutating call. Three views map 1:1 to pipeline stages
(Анализ · Категории · Генериране). `src/api.js` is the single fetch wrapper; it
unwraps FastAPI's `{detail: ...}` into `Error.message`.

`GenerateView` has a preview flow worth knowing about: generate → drop unwanted
problems (tracked per category in `removedCounts`) → *regenerate only the removed
count* → export via `/api/generate/docx-from`, which renders an explicit problem
list instead of generating fresh ones.

### Serving mode differences

In dev, Vite proxies `/api` → `:8000` and the two servers are separate. In Docker,
the Vite build is copied to `backend/app/static` and `main.py` mounts it at `/` —
**the `StaticFiles` mount must stay the last statement in main.py** or it shadows
the API routes. `data/` is *not* copied into the image, so a container has no
source files to ingest; it relies on the committed `problems.json`.
