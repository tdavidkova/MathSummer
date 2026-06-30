"""JSON-file persistence for the category set and the problem bank."""
import json
from pathlib import Path

from .config import get_settings
from .models import CategorySet, ProblemBank


def _read_json(path: Path) -> dict | None:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_categories() -> CategorySet | None:
    data = _read_json(get_settings().categories_file)
    return CategorySet.model_validate(data) if data else None


def save_categories(cs: CategorySet) -> None:
    _write_json(get_settings().categories_file, cs.model_dump())


def load_problems() -> ProblemBank:
    data = _read_json(get_settings().problems_file)
    return ProblemBank.model_validate(data) if data else ProblemBank()


def save_problems(pb: ProblemBank) -> None:
    _write_json(get_settings().problems_file, pb.model_dump())
