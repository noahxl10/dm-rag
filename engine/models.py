from __future__ import annotations

import datetime as dt
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

class Chunk(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    project_id: str
    conversation_id: str
    start_at: dt.datetime
    end_at: dt.datetime
    source_message_ids: tuple[str, ...]
    text: str
    metadata: dict[str, str] = Field(default_factory=dict)

    @property
    def searchable_text(self) -> str:
        header = (
            f"Project: {self.project_id}\n"
            f"Conversation: {self.conversation_id}\n"
            f"Timestamp: {self.start_at.isoformat()}\n"
        )
        return f"{header}\n{self.text}"


class TemporalFact(BaseModel):
    id: str
    subject: str
    relation: str
    object: str
    occurred_at: dt.datetime
    project_id: str
    conversation_id: str
    chunk_id: str
    evidence: str

    def as_sentence(self) -> str:
        return f"{self.subject} {self.relation} {self.object} @ {self.occurred_at.date()}"
    
    def __repr__(self) -> str:
        return f"""
                id : {self.id}
                subject : {self.subject} 
                relation : {self.relation}
                object : {self.object}
                occurred_at : {self.occurred_at}
                project_id : {self.project_id}
                conversation_id : {self.conversation_id}
                chunk_id : {self.chunk_id}
                evidence : {self.evidence} \n
                AS A SENTENCE:
                {self.as_sentence()} \n\n
                """


class Message(BaseModel):
    id: str
    project_id: str
    conversation_id: str
    author: str
    timestamp: dt.datetime
    text: str
    source_uri: str = ""



class RetrievalResult(BaseModel):
    answer: str
    chunks: list[tuple[Chunk, float]]
    facts: list[TemporalFact]
    date_window: Optional[tuple[dt.datetime, dt.datetime]]
    project_id: Optional[str]
    conversation_id: Optional[str]



class EvalCase(BaseModel):
    id: str
    query: str
    project_id: Optional[str] = None
    conversation_id: Optional[str] = None
    required_terms: tuple[str, ...] = ()
    forbidden_terms: tuple[str, ...] = ()
    expected_chunk_ids: tuple[str, ...] = ()
    forbidden_project_ids: tuple[str, ...] = ()
    forbidden_conversation_ids: tuple[str, ...] = ()
