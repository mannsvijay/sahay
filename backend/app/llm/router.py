"""Model routing (PRD 9.1): large model for accuracy-critical tasks, small model for the rest."""
from __future__ import annotations

from app.config import Settings

LARGE_TASKS = {"intake", "answer"}
SMALL_TASKS = {"intent", "language", "followup", "explain", "guardrail"}


def tier_for(task: str) -> str:
    if task in LARGE_TASKS:
        return "large"
    if task in SMALL_TASKS:
        return "small"
    raise ValueError(f"unknown LLM task '{task}'")


def model_for(task: str, settings: Settings, fallback: bool = False) -> str:
    tier = tier_for(task)
    if fallback:
        name = settings.fallback_model_large if tier == "large" else settings.fallback_model_small
        if name:
            return name
    return settings.model_large if tier == "large" else settings.model_small
