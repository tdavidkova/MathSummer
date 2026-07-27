"""FastAPI application exposing the ingest -> classify -> generate pipeline."""
import uuid
import os
from io import BytesIO

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from . import storage
from .models import (
    CategorySet,
    ClassifyResponse,
    DiscoverResponse,
    DocxFromRequest,
    GenerateRequest,
    GenerateResponse,
    IngestResponse,
    Problem,
    ProblemBank,
    StatusResponse,
)
from .services import extraction, classification, generation, docx_export

app = FastAPI(title="MathSummer", version="1.0.0")

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/status", response_model=StatusResponse)
def status():
    s = get_settings()
    bank = storage.load_problems()
    cs = storage.load_categories()
    classified = sum(1 for p in bank.problems if p.category_id)
    return StatusResponse(
        configured=s.is_configured,
        deployment=s.azure_openai_deployment,
        problem_count=len(bank.problems),
        classified_count=classified,
        has_categories=bool(cs and cs.categories),
        category_count=len(cs.categories) if cs else 0,
    )


@app.post("/api/ingest", response_model=IngestResponse)
def ingest():
    """Extract problems from every file in data/ and store the problem bank."""
    if not get_settings().is_configured:
        raise HTTPException(400, "Azure OpenAI is not configured (see backend/.env).")

    files = extraction.list_source_files()
    if not files:
        raise HTTPException(404, "No supported files found in the data directory.")

    bank = ProblemBank()
    skipped: list[str] = []
    for path in files:
        try:
            texts = extraction.extract_file(path)
        except Exception as exc:  # noqa: BLE001 - report, keep going
            skipped.append(f"{path.name}: {exc}")
            continue
        for text in texts:
            bank.problems.append(
                Problem(id=uuid.uuid4().hex[:12], text=text, source_file=path.name)
            )

    storage.save_problems(bank)
    return IngestResponse(
        extracted_count=len(bank.problems),
        files_processed=len(files) - len(skipped),
        files_skipped=skipped,
    )


@app.post("/api/discover", response_model=DiscoverResponse)
def discover(force: bool = False):
    """Discover the category taxonomy (phase 1) and persist it. Idempotent."""
    if not get_settings().is_configured:
        raise HTTPException(400, "Azure OpenAI is not configured (see backend/.env).")

    bank = storage.load_problems()
    if not bank.problems:
        raise HTTPException(400, "No problems ingested yet. Run /api/ingest first.")

    if force:
        cs = classification.discover_categories(bank.problems)
        storage.save_categories(cs)
        return DiscoverResponse(category_set=cs, created=True)

    cs, created = classification.get_or_create_categories(bank.problems)
    return DiscoverResponse(category_set=cs, created=created)


@app.get("/api/categories", response_model=CategorySet)
def get_categories():
    cs = storage.load_categories()
    if not cs:
        raise HTTPException(404, "No categories yet. Run /api/discover.")
    return cs


@app.put("/api/categories", response_model=CategorySet)
def put_categories(cs: CategorySet):
    """Allow the user to edit/curate the persisted category set."""
    storage.save_categories(cs)
    return cs


@app.post("/api/classify", response_model=ClassifyResponse)
def classify():
    """Classify every problem against the saved category set (phase 2)."""
    if not get_settings().is_configured:
        raise HTTPException(400, "Azure OpenAI is not configured (see backend/.env).")

    bank = storage.load_problems()
    if not bank.problems:
        raise HTTPException(400, "No problems ingested yet. Run /api/ingest first.")
    cs = storage.load_categories()
    if not cs or not cs.categories:
        raise HTTPException(400, "No categories yet. Run /api/discover first.")

    classification.classify_problems(bank.problems, cs)
    storage.save_problems(bank)

    per_category: dict[str, int] = {}
    classified = 0
    for p in bank.problems:
        if p.category_id:
            classified += 1
            per_category[p.category_id] = per_category.get(p.category_id, 0) + 1
    return ClassifyResponse(classified_count=classified, per_category=per_category)


@app.get("/api/problems", response_model=ProblemBank)
def get_problems():
    return storage.load_problems()


@app.post("/api/generate", response_model=GenerateResponse)
def generate(req: GenerateRequest):
    if not get_settings().is_configured:
        raise HTTPException(400, "Azure OpenAI is not configured (see backend/.env).")
    cs = storage.load_categories()
    if not cs or not cs.categories:
        raise HTTPException(400, "No categories yet. Run /api/discover first.")
    bank = storage.load_problems()
    problems = generation.generate_problems(req, cs, bank.problems)
    if not problems:
        raise HTTPException(500, "No problems were generated.")
    return GenerateResponse(problems=problems)


@app.post("/api/generate/docx")
def generate_docx(req: GenerateRequest):
    if not get_settings().is_configured:
        raise HTTPException(400, "Azure OpenAI is not configured (see backend/.env).")
    cs = storage.load_categories()
    if not cs or not cs.categories:
        raise HTTPException(400, "No categories yet. Run /api/discover first.")
    bank = storage.load_problems()
    problems = generation.generate_problems(req, cs, bank.problems)
    if not problems:
        raise HTTPException(500, "No problems were generated.")

    docx_bytes = docx_export.build_docx(
        problems,
        title=req.title,
        category_set=cs,
        include_answer_key=req.include_answer_key,
    )
    headers = {"Content-Disposition": 'attachment; filename="worksheet.docx"'}
    return StreamingResponse(
        BytesIO(docx_bytes),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers=headers,
    )


@app.post("/api/generate/docx-from")
def generate_docx_from(req: DocxFromRequest):
    """Render a .docx from an explicit problem list (preview after edits)."""
    if not req.problems:
        raise HTTPException(400, "No problems supplied.")
    cs = storage.load_categories()
    docx_bytes = docx_export.build_docx(
        req.problems,
        title=req.title,
        category_set=cs,
        include_answer_key=req.include_answer_key,
    )
    headers = {"Content-Disposition": 'attachment; filename="worksheet.docx"'}
    return StreamingResponse(
        BytesIO(docx_bytes),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers=headers,
    )


# Mount static files (frontend) - must be last so it doesn't shadow API routes
static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
if os.path.exists(static_dir):
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")
