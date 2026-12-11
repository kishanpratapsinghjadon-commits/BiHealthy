"""Optional AI phrasing layer for HealthTrack reports.

The deterministic report remains the source of truth. This layer receives only
that report's already-validated facts and is never used to calculate a score.
"""
from __future__ import annotations

import json
import os
from typing import Any


def create_ai_note(report: dict[str, Any]) -> str | None:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    try:
        from openai import OpenAI

        facts = {
            "score": report["score"],
            "analyses": report["analyses"],
            "positiveHabits": report["positiveHabits"],
            "areasToImprove": report["areasToImprove"],
            "recommendations": report["recommendations"],
        }
        instruction = """You are a warm, privacy-aware personal wellbeing writing assistant.
Write exactly two concise sentences that summarize ONLY the supplied facts.
Do not infer, estimate, diagnose, mention medical conditions, add a fact not in the JSON,
or claim a missing measurement exists. Do not use clinical language. If a detail is not in
the facts, leave it out. The deterministic report is authoritative."""
        response = OpenAI(api_key=api_key).responses.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
            instructions=instruction,
            input=json.dumps(facts),
            max_output_tokens=120,
        )
        note = (response.output_text or "").strip()
        return note[:600] or None
    except Exception:
        # A missing key, network issue, or model error never blocks the user's report.
        return None
