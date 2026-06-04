from __future__ import annotations

"""OpenAI-backed temporal fact extraction."""

import json
import os
from typing import Protocol

from dotenv import load_dotenv
from openai import OpenAI, OpenAIError
from pydantic import BaseModel, Field, ValidationError

from engine.models import Chunk, TemporalFact


class FactExtractor(Protocol):
    def extract(self, chunk: Chunk) -> list[TemporalFact]:
        """Extract temporal facts from one indexed chunk."""


class _FactDraft(BaseModel):
    subject: str = Field(min_length=1)
    relation: str = Field(min_length=1)
    object: str = Field(min_length=1)
    evidence: str = Field(min_length=1)


class _FactExtractionResponse(BaseModel):
    facts: list[_FactDraft] = Field(default_factory=list)


# Potentially add provider-agnostic support here for better support
class OpenAIFactExtractor:
    def __init__(self, *, model: str | None = None, client: OpenAI | None = None) -> None:
        load_dotenv()
        if client is None and not os.environ.get("OPENAI_API_KEY"):
            raise RuntimeError("OPENAI_API_KEY is required. Set a key with a .env file.")
        self._client = client or OpenAI()
        self._model = model or os.environ.get("OPENAI_FACT_MODEL", "gpt-4o-mini")

    def extract(self, chunk: Chunk) -> list[TemporalFact]:
        """Ask OpenAI to extract structured temporal facts from one chunk."""
        response = self._request_fact_json(chunk)
        facts: list[TemporalFact] = []
        for index, draft in enumerate(response.facts):
            facts.append(
                TemporalFact(
                    id=f"fact:{chunk.id}:{index}",
                    subject=draft.subject,
                    relation=draft.relation,
                    object=draft.object,
                    occurred_at=chunk.start_at,
                    project_id=chunk.project_id,
                    conversation_id=chunk.conversation_id,
                    chunk_id=chunk.id,
                    evidence=draft.evidence,
                )
            )
        return facts

    def _request_fact_json(self, chunk: Chunk) -> _FactExtractionResponse:
        try:
            completion = self._client.chat.completions.create(
                model=self._model,
                temperature=0,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Extract temporal project-management facts from message chunks. "
                            "Return only JSON with a top-level facts array. Each fact must have "
                            "subject, relation, object, and evidence strings. Use concise relation "
                            "phrases like had blocker, owned, had target, decided, had risk, or committed. "
                            "Evidence must be copied verbatim from the chunk. Return an empty facts array "
                            "when there are no actionable temporal facts."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"Project: {chunk.project_id}\n"
                            f"Conversation: {chunk.conversation_id}\n"
                            f"Chunk start: {chunk.start_at.isoformat()}\n"
                            f"Chunk end: {chunk.end_at.isoformat()}\n\n"
                            f"Chunk text:\n{chunk.text}"
                        ),
                    },
                ],
            )
        except OpenAIError as exc:
            raise RuntimeError(f"OpenAI fact extraction failed for {chunk.id}: {exc}") from exc

        content = completion.choices[0].message.content
        if not content:
            raise RuntimeError(f"OpenAI fact extraction returned empty content for {chunk.id}.")

        try:
            payload = json.loads(content)
            return _FactExtractionResponse.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            raise RuntimeError(f"OpenAI fact extraction returned invalid JSON for {chunk.id}: {content}") from exc
