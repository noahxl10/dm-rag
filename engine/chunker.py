from __future__ import annotations

"""Chunking helpers for message windows."""

import datetime as dt
from engine.models import Chunk, Message




def make_chunk(bucket: tuple[str, str, dt.datetime], messages: list[Message]) -> Chunk:
    project_id, conversation_id, start = bucket
    end = start + dt.timedelta(minutes=30)
    lines = [f"[{m.timestamp.isoformat()}] {m.author}: {m.text}" for m in messages]
    return Chunk(
        id=f"chunk:{project_id}:{conversation_id}:{start.isoformat()}",
        project_id=project_id,
        conversation_id=conversation_id,
        start_at=start,
        end_at=end,
        source_message_ids=tuple(m.id for m in messages),
        text="\n".join(lines),
        metadata={"message_count": str(len(messages))},
    )
