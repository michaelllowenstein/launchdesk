
from typing import Any, Iterable, Mapping

from . import compose, enrich, format, guard
from .base import Draft, Skill, render

REGISTRY: dict[str, Skill] = {s.key: s for m in (compose, enrich, format, guard) for s in m.SKILLS}

Step = tuple[str, Mapping[str, Any]]


def run_pipeline(draft: Draft, steps: Iterable[Step]) -> Draft:
    for key, config in steps:
        skill = REGISTRY.get(key)
        if skill is None:
            return draft.with_(skip_reason=f"unknown skill: {key}")
        draft = skill.fn(draft, config or {})
        if draft.skip_reason:
            return draft.note(skipped_by=key)
    return draft


__all__ = ["Draft", "Skill", "REGISTRY", "run_pipeline", "render"]