"""Pydantic schemas shared across the API."""
from typing import Optional
from pydantic import BaseModel, Field


# ---------- Categories ----------

class Category(BaseModel):
    id: str = Field(..., description="Stable kebab-case identifier")
    name: str = Field(..., description="Human-readable name (Bulgarian)")
    description: str = Field(..., description="What problems belong in this category")
    examples: list[str] = Field(default_factory=list, description="Short example problem snippets")


class CategorySet(BaseModel):
    version: int = 1
    categories: list[Category] = Field(default_factory=list)


# ---------- Problems ----------

class Problem(BaseModel):
    id: str
    text: str = Field(..., description="Full problem statement, Bulgarian")
    source_file: str = Field(..., description="Original file the problem came from")
    category_id: Optional[str] = None
    category_confidence: Optional[float] = None
    answer: Optional[str] = None


class ProblemBank(BaseModel):
    problems: list[Problem] = Field(default_factory=list)


# ---------- Requests / responses ----------

class IngestResponse(BaseModel):
    extracted_count: int
    files_processed: int
    files_skipped: list[str] = Field(default_factory=list)


class DiscoverResponse(BaseModel):
    category_set: CategorySet
    created: bool = Field(..., description="True if categories were newly discovered")


class ClassifyResponse(BaseModel):
    classified_count: int
    per_category: dict[str, int]


class CategoryCount(BaseModel):
    category_id: str
    count: int = Field(..., ge=0)


class GenerateRequest(BaseModel):
    total: int = Field(..., gt=0, description="Total number of problems requested (N)")
    per_category: list[CategoryCount] = Field(
        default_factory=list,
        description="Per-category quotas; remainder up to `total` is filled from any category",
    )
    title: str = Field("Математически задачи", description="Worksheet title")
    include_answer_key: bool = True


class GeneratedProblem(BaseModel):
    text: str
    answer: str
    category_id: str
    based_on: Optional[str] = Field(None, description="id of the source problem it was modeled on")


class GenerateResponse(BaseModel):
    problems: list[GeneratedProblem]


class DocxFromRequest(BaseModel):
    """Render a worksheet from an explicit, already-generated problem list.

    Used by the preview UI so users can remove/regenerate individual problems
    before exporting the final Word document.
    """
    problems: list[GeneratedProblem]
    title: str = Field("Математически задачи", description="Worksheet title")
    include_answer_key: bool = True


class StatusResponse(BaseModel):
    configured: bool
    deployment: str
    problem_count: int
    classified_count: int
    has_categories: bool
    category_count: int
