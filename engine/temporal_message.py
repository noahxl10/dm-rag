from __future__ import annotations

import datetime as dt
import json
import math
import sqlite3
from collections import Counter, defaultdict

from engine.fact_extractor import FactExtractor, OpenAIFactExtractor
from engine.models import Chunk, Message, RetrievalResult, TemporalFact
from pathlib import Path
from typing import Iterable, Optional

from engine.chunker import make_chunk
from engine.response import synthesize_answer
from engine.tokenizer import tokenize
from engine.utils import floor_time, normalize_date_window




class TemporalMessageIndex:
    def __init__(self, chunk_minutes: int = 30, fact_extractor: Optional[FactExtractor] = None) -> None:
        """
            Initialize empty in-memory structures for temporal chunk retrieval.
        """
        self.chunk_minutes = chunk_minutes
        self.fact_extractor = fact_extractor
        self.messages: list[Message] = []
        self.chunks: list[Chunk] = []
        self.facts: list[TemporalFact] = []
        self.time_nodes: dict[str, set[str]] = defaultdict(set)
        self._chunk_tokens: dict[str, Counter[str]] = {}
        self._idf: dict[str, float] = {}


    def build(self, messages: Iterable[Message]) -> None:
        """
            Build message chunks, temporal facts, time buckets, and lexical scores from messages.
        """
        self.messages = sorted(messages, key=lambda m: (m.project_id, m.conversation_id, m.timestamp, m.id))
        self.chunks = self._make_chunks(self.messages)
        self.facts = self._extract_facts(self.chunks)
        self._build_time_nodes()
        self._build_lexical_index()


    def retrieve(
        self,
        query: str,
        *,
        project_id: Optional[str] = None,
        conversation_id: Optional[str] = None,
        start_at: Optional[dt.datetime] = None,
        end_at: Optional[dt.datetime] = None,
        top_k: int = 6,
    ) -> RetrievalResult:
        """
            Return the highest scoring chunks and extracted facts that match the query scope.
        """
        if start_at is None or end_at is None:
            window = normalize_date_window(query)
            if window:
                start_at, end_at = window
        else:
            window = (start_at, end_at)

        candidates = [c for c in self.chunks if self._chunk_in_scope(c, project_id, conversation_id, start_at, end_at)]
        scored = [(c, self._score(query, c)) for c in candidates]
        scored.sort(key=lambda item: (-item[1], item[0].start_at, item[0].id))
        selected = [item for item in scored[:top_k] if item[1] > 0] or scored[:top_k]
        selected_ids = {chunk.id for chunk, _score in selected}
        facts = [f for f in self.facts if f.chunk_id in selected_ids]
        answer = synthesize_answer(query, selected, facts, (start_at, end_at) if start_at and end_at else None)
        return RetrievalResult(
            answer=answer,
            chunks=selected,
            facts=facts,
            date_window=(start_at, end_at) if start_at and end_at else None,
            project_id=project_id,
            conversation_id=conversation_id,
        )


    def _make_chunks(self, messages: list[Message]) -> list[Chunk]:
        """Group sorted messages into project/conversation time-window chunks."""
        chunks: list[Chunk] = []
        current: list[Message] = []
        current_bucket: Optional[tuple[str, str, dt.datetime]] = None

        for message in messages:
            bucket_start = floor_time(message.timestamp, self.chunk_minutes)
            bucket = (message.project_id, message.conversation_id, bucket_start)
            if current and bucket != current_bucket:
                chunks.append(make_chunk(current_bucket, current))
                current = []
            current.append(message)
            current_bucket = bucket

        if current and current_bucket:
            chunks.append(make_chunk(current_bucket, current))
        return chunks


    def _extract_facts(self, chunks: list[Chunk]) -> list[TemporalFact]:
        """Extract structured temporal facts from chunks with the configured LLM extractor."""
        extractor = self.fact_extractor or OpenAIFactExtractor()
        facts: list[TemporalFact] = []
        for chunk in chunks:
            facts.extend(extractor.extract(chunk))
        return facts


    def _build_time_nodes(self) -> None:
        """Map each chunk to day, month, and year lookup buckets."""
        self.time_nodes.clear()
        for chunk in self.chunks:
            day = chunk.start_at.date().isoformat()
            month = f"{chunk.start_at.year:04d}-{chunk.start_at.month:02d}"
            year = f"{chunk.start_at.year:04d}"
            self.time_nodes[f"day:{day}"].add(chunk.id)
            self.time_nodes[f"month:{month}"].add(chunk.id)
            self.time_nodes[f"year:{year}"].add(chunk.id)


    def _build_lexical_index(self) -> None:
        """Precompute per-chunk token counts and BM25-style inverse document frequencies."""
        self._chunk_tokens = {chunk.id: Counter(tokenize(chunk.searchable_text)) for chunk in self.chunks}
        doc_count = max(1, len(self.chunks))
        df: Counter[str] = Counter()
        for counts in self._chunk_tokens.values():
            df.update(counts.keys())
        self._idf = {term: math.log((doc_count - freq + 0.5) / (freq + 0.5) + 1.0) for term, freq in df.items()}


    def _score(self, query: str, chunk: Chunk) -> float:
        """Score a chunk against the query using the precomputed lexical index."""
        q_terms = tokenize(query)
        counts = self._chunk_tokens.get(chunk.id, Counter())
        if not q_terms or not counts:
            return 0.0
        length = sum(counts.values())
        avg_len = sum(sum(c.values()) for c in self._chunk_tokens.values()) / max(1, len(self._chunk_tokens))
        k1 = 1.5
        b = 0.75
        score = 0.0
        for term in q_terms:
            tf = counts.get(term, 0)
            if tf == 0:
                continue
            denom = tf + k1 * (1 - b + b * length / max(1.0, avg_len))
            score += self._idf.get(term, 0.0) * (tf * (k1 + 1)) / denom
        return score


    @staticmethod
    def _chunk_in_scope(
        chunk: Chunk,
        project_id: Optional[str],
        conversation_id: Optional[str],
        start_at: Optional[dt.datetime],
        end_at: Optional[dt.datetime],
    ) -> bool:
        """Return whether a chunk matches the requested project, conversation, and time window."""
        return not (
            (project_id and chunk.project_id != project_id)
            or (conversation_id and chunk.conversation_id != conversation_id)
            or (start_at and chunk.end_at <= start_at)
            or (end_at and chunk.start_at >= end_at)
        )


    def save_sqlite(self, path: Path) -> None:
        """
            Persist the built index to SQLite for inspection outside the retrieval pipeline.
        """
        conn = sqlite3.connect(path)
        try:
            conn.executescript(
                """
                DROP TABLE IF EXISTS messages;
                DROP TABLE IF EXISTS chunks;
                DROP TABLE IF EXISTS temporal_facts;
                CREATE TABLE messages(id TEXT PRIMARY KEY, project_id TEXT, conversation_id TEXT, author TEXT, timestamp TEXT, text TEXT, source_uri TEXT);
                CREATE TABLE chunks(id TEXT PRIMARY KEY, project_id TEXT, conversation_id TEXT, start_at TEXT, end_at TEXT, message_ids TEXT, text TEXT, metadata TEXT);
                CREATE TABLE temporal_facts(id TEXT PRIMARY KEY, subject TEXT, relation TEXT, object TEXT, occurred_at TEXT, project_id TEXT, conversation_id TEXT, chunk_id TEXT, evidence TEXT);
                """
            )
            conn.executemany(
                "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?, ?)",
                [(m.id, m.project_id, m.conversation_id, m.author, m.timestamp.isoformat(), m.text, m.source_uri) for m in self.messages],
            )
            conn.executemany(
                "INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (c.id, c.project_id, c.conversation_id, c.start_at.isoformat(), c.end_at.isoformat(), json.dumps(c.source_message_ids), c.text, json.dumps(c.metadata))
                    for c in self.chunks
                ],
            )
            conn.executemany(
                "INSERT INTO temporal_facts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(f.id, f.subject, f.relation, f.object, f.occurred_at.isoformat(), f.project_id, f.conversation_id, f.chunk_id, f.evidence) for f in self.facts],
            )
            conn.commit()
        finally:
            conn.close()