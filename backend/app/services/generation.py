"""Generate new problems that are variants of the existing bank.

The LLM is asked to keep the structure/skill of the source problems but vary the
numbers, names and concrete objects - producing fresh-but-equivalent exercises,
each with a worked answer.
"""
import random

from ..config import get_settings
from ..llm import chat_json
from ..models import (
    Category,
    CategorySet,
    GeneratedProblem,
    GenerateRequest,
    Problem,
)

_GEN_SYSTEM = (
    "Ти създаваш нови математически задачи за 2. клас на български език. "
    "Получаваш примерни задачи от дадена категория и създаваш ПОДОБНИ нови "
    "задачи: запазваш типа и трудността, но променяш числата, имената и "
    "конкретните обекти. Числата трябва да са подходящи за 2. клас. За всяка "
    "нова задача давай и кратък верен отговор/решение."
)


def _as_text(value) -> str:
    """Coerce an LLM field to a stripped string (it may return numbers or null)."""
    if value is None:
        return ""
    return str(value).strip()


def _resolve_quotas(req: GenerateRequest, cs: CategorySet) -> dict[str, int]:
    """Turn the request into a concrete {category_id: count} map summing to total."""
    valid_ids = {c.id for c in cs.categories}
    quotas: dict[str, int] = {}
    for cc in req.per_category:
        if cc.category_id in valid_ids and cc.count > 0:
            quotas[cc.category_id] = quotas.get(cc.category_id, 0) + cc.count

    assigned = sum(quotas.values())
    remainder = req.total - assigned
    if remainder > 0 and cs.categories:
        # Distribute the remainder round-robin across all categories.
        ids = [c.id for c in cs.categories]
        i = 0
        while remainder > 0:
            cid = ids[i % len(ids)]
            quotas[cid] = quotas.get(cid, 0) + 1
            remainder -= 1
            i += 1
    elif remainder < 0:
        # Over-requested: trim from the largest quotas.
        over = -remainder
        for cid in sorted(quotas, key=lambda k: quotas[k], reverse=True):
            while over > 0 and quotas[cid] > 0:
                quotas[cid] -= 1
                over -= 1
            if over == 0:
                break
        quotas = {k: v for k, v in quotas.items() if v > 0}
    return quotas


def _generate_for_category(
    category: Category,
    examples: list[Problem],
    count: int,
) -> list[GeneratedProblem]:
    if count <= 0:
        return []
    sample = examples[:8]
    examples_block = "\n".join(f'- (id={p.id}) {p.text}' for p in sample) or "- (няма примери)"

    settings = get_settings()
    compound_ids = settings.compound_category_id_set
    if category.id in compound_ids:
        n = max(1, settings.compound_subcount)
        instruction = (
            f"Категория: {category.name} - {category.description}\n\n"
            f"Примерни задачи от тази категория:\n{examples_block}\n\n"
            f"Тъй като задачите в тази категория са кратки, групирай ги: "
            f"създай {count} НОВИ задачи, като ВСЯКА задача съдържа точно "
            f"{n} кратки подзадачи, номерирани с „1) 2) 3) ...“ и разделени "
            f"с нов ред. "
            "Върни JSON обект с ключ \"problems\" — масив от обекти с полета: "
            "\"text\" (условието с всички "
            f"{n} подзадачи, всяка на отделен ред), "
            "\"answer\" (отговорите към подзадачите в същия ред и номерация, "
            "разделени с нов ред), "
            "\"based_on\" (id на пример, по който са направени, ако има). "
            f"Точно {count} задачи, всяка с {n} подзадачи."
        )
    else:
        instruction = (
            f"Категория: {category.name} - {category.description}\n\n"
            f"Примерни задачи от тази категория:\n{examples_block}\n\n"
            f"Създай {count} НОВИ задачи, подобни на примерите. "
            "Върни JSON обект с ключ \"problems\" - масив от обекти с полета: "
            "\"text\" (условие на новата задача), \"answer\" (кратък верен отговор), "
            "\"based_on\" (id-то на примера, по който е направена, ако има). "
            f"Точно {count} задачи."
        )
    result = chat_json(
        [
            {"role": "system", "content": _GEN_SYSTEM},
            {"role": "user", "content": instruction},
        ],
        temperature=0.8,
    )
    out: list[GeneratedProblem] = []
    for raw in result.get("problems", []):
        text = _as_text(raw.get("text"))
        if not text:
            continue
        based_on = _as_text(raw.get("based_on")) or None
        out.append(
            GeneratedProblem(
                text=text,
                answer=_as_text(raw.get("answer")),
                category_id=category.id,
                based_on=based_on,
            )
        )
    return out[:count]


def generate_problems(
    req: GenerateRequest,
    cs: CategorySet,
    bank: list[Problem],
) -> list[GeneratedProblem]:
    quotas = _resolve_quotas(req, cs)
    cats_by_id = {c.id: c for c in cs.categories}
    by_cat: dict[str, list[Problem]] = {}
    for p in bank:
        if p.category_id:
            by_cat.setdefault(p.category_id, []).append(p)

    generated: list[GeneratedProblem] = []
    for cid, count in quotas.items():
        category = cats_by_id.get(cid)
        if not category:
            continue
        examples = by_cat.get(cid, [])
        random.shuffle(examples)
        generated.extend(_generate_for_category(category, examples, count))
    return generated
