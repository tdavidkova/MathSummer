"""Category discovery (phase 1) and classification against the saved set (phase 2).

Discovery runs once: the LLM looks at the whole corpus and proposes a taxonomy,
which is persisted to config/categories.json. On later runs the persisted set is
reused as a fixed vocabulary the LLM must classify into.
"""
import re

from ..llm import chat_json
from ..models import Category, CategorySet, Problem
from .. import storage

_DISCOVER_SYSTEM = (
    "Ти си експерт по начална училищна математика (2. клас). Анализираш сбор от "
    "задачи на български език и предлагаш ясна, не-припокриваща се класификация "
    "по математически тип/умение (напр. събиране и изваждане, умножение, "
    "редни и бройни числа, текстови задачи, логически задачи, геометрия и т.н.)."
)

_CLASSIFY_SYSTEM = (
    "Ти класифицираш математически задачи за 2. клас в ПРЕДВАРИТЕЛНО зададен "
    "набор от категории. Използвай само дадените id-та. Не измисляй нови "
    "категории."
)


def _slugify(name: str) -> str:
    s = name.lower().strip()
    s = re.sub(r"[^\w\s-]", "", s, flags=re.UNICODE)
    s = re.sub(r"[\s_]+", "-", s)
    return s.strip("-") or "cat"


def discover_categories(problems: list[Problem], max_categories: int = 10) -> CategorySet:
    """Phase 1: propose a taxonomy from the corpus."""
    # Sample problem texts to keep the prompt bounded.
    sample = [p.text for p in problems[:200]]
    joined = "\n".join(f"- {t}" for t in sample)
    instruction = (
        f"Ето {len(sample)} примерни задачи:\n{joined}\n\n"
        f"Предложи между 4 и {max_categories} категории, които покриват "
        "задачите. Върни JSON обект с ключ \"categories\" - масив от обекти с "
        "полета: \"name\" (българско име), \"description\" (кои задачи спадат "
        "тук), \"examples\" (1-3 кратки примера). Без припокриване."
    )
    result = chat_json(
        [
            {"role": "system", "content": _DISCOVER_SYSTEM},
            {"role": "user", "content": instruction},
        ],
        temperature=0.3,
    )
    cats: list[Category] = []
    seen_ids: set[str] = set()
    for raw in result.get("categories", []):
        name = (raw.get("name") or "").strip()
        if not name:
            continue
        cid = _slugify(name)
        base = cid
        i = 2
        while cid in seen_ids:
            cid = f"{base}-{i}"
            i += 1
        seen_ids.add(cid)
        cats.append(
            Category(
                id=cid,
                name=name,
                description=(raw.get("description") or "").strip(),
                examples=[str(e).strip() for e in raw.get("examples", []) if str(e).strip()][:3],
            )
        )
    return CategorySet(version=1, categories=cats)


def get_or_create_categories(problems: list[Problem]) -> tuple[CategorySet, bool]:
    """Return the saved category set, discovering and persisting it if absent."""
    existing = storage.load_categories()
    if existing and existing.categories:
        return existing, False
    cs = discover_categories(problems)
    storage.save_categories(cs)
    return cs, True


def _categories_prompt_block(cs: CategorySet) -> str:
    lines = []
    for c in cs.categories:
        lines.append(f'- id="{c.id}" | {c.name}: {c.description}')
    return "\n".join(lines)


def classify_problems(problems: list[Problem], cs: CategorySet, batch_size: int = 20) -> list[Problem]:
    """Phase 2: assign each problem a category_id from the fixed set."""
    cats_block = _categories_prompt_block(cs)
    valid_ids = {c.id for c in cs.categories}

    for start in range(0, len(problems), batch_size):
        batch = problems[start:start + batch_size]
        numbered = "\n".join(f"{i}. {p.text}" for i, p in enumerate(batch))
        instruction = (
            f"Категории:\n{cats_block}\n\n"
            f"Задачи (с индекси):\n{numbered}\n\n"
            "Върни JSON обект с ключ \"assignments\" - масив от обекти с полета: "
            "\"index\" (числото на задачата), \"category_id\" (точно едно от "
            "дадените id-та), \"confidence\" (0..1). Класифицирай всяка задача."
        )
        result = chat_json(
            [
                {"role": "system", "content": _CLASSIFY_SYSTEM},
                {"role": "user", "content": instruction},
            ],
            temperature=0.0,
        )
        for a in result.get("assignments", []):
            try:
                idx = int(a.get("index"))
            except (TypeError, ValueError):
                continue
            if not (0 <= idx < len(batch)):
                continue
            cid = a.get("category_id")
            if cid in valid_ids:
                batch[idx].category_id = cid
                conf = a.get("confidence")
                batch[idx].category_confidence = (
                    float(conf) if isinstance(conf, (int, float)) else None
                )
    return problems
