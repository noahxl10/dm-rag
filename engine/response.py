from __future__ import annotations

"""Response synthesis for retrieved chunks and temporal facts."""

import datetime as dt
import re
from typing import Optional

from engine.models import Chunk, TemporalFact


def synthesize_answer(
    query: str,
    chunks: list[tuple[Chunk, float]],
    facts: list[TemporalFact],
    date_window: Optional[tuple[dt.datetime, dt.datetime]],
) -> str:
    if not chunks:
        return "No matching messages were found for the requested project, conversation, and time window."
    
    window_text = ""
    try:
        window_text = f" for {date_window[0].date().isoformat()}"
    except Exception as e:
        raise("Window text is not in the correct format: ", window_text)

    lines = [f"Retrieved {len(chunks)} chunk(s){window_text}."]
    if facts:
        lines.append("\nTemporal facts:")
        for fact in facts[:10]:
            lines.append(f"- {fact.as_sentence()} | evidence: {fact.evidence}")

    lines.append("\nSource messages:")
    for chunk, score in chunks:
        compact = re.sub(r"\s+", " ", chunk.text).strip()
        lines.append(f"- {chunk.id} score={score:.3f}: {compact}")
    return "\n".join(lines)
