#!/usr/bin/env python3
"""
Initialize the local SQLite database for time-based message RAG experiments.

This setup script creates `.data/timebased_message_rag.sqlite3` by default. The
schema is intentionally explicit and simple so the prototype can store raw
message data, time-scoped chunks, embedding vectors, temporal fact extraction,
knowledge graph nodes/edges, time hierarchy nodes, retrieval traces, and eval
results without becoming a server.

Run:
  python3 setup.py
  python3 setup.py --db .data/dev.sqlite3 --reset
"""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = PROJECT_ROOT / ".data"
DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "timebased_message_rag.sqlite3"
SCHEMA_VERSION = 1

SCHEMA_SQL = f"""
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;

CREATE TABLE IF NOT EXISTS schema_migrations (
  version INTEGER PRIMARY KEY,
  applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE IF NOT EXISTS source_documents (
  id TEXT PRIMARY KEY,
  source_system TEXT NOT NULL,
  source_kind TEXT NOT NULL,
  source_uri TEXT NOT NULL,
  project_id TEXT,
  conversation_id TEXT,
  checksum TEXT,
  fetched_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  modified_at TEXT,
  raw_json TEXT NOT NULL,
  metadata_json TEXT NOT NULL DEFAULT '{{}}',
  UNIQUE(source_system, source_uri)
);

CREATE TABLE IF NOT EXISTS messages (
  id TEXT PRIMARY KEY,
  source_document_id TEXT,
  project_id TEXT NOT NULL,
  conversation_id TEXT NOT NULL,
  message_thread_id TEXT,
  sender_id TEXT,
  sender_name TEXT NOT NULL,
  sender_email TEXT,
  sent_at TEXT NOT NULL,
  edited_at TEXT,
  deleted_at TEXT,
  source_uri TEXT NOT NULL,
  importance TEXT,
  text TEXT NOT NULL,
  raw_json TEXT NOT NULL DEFAULT '{{}}',
  metadata_json TEXT NOT NULL DEFAULT '{{}}',
  FOREIGN KEY (source_document_id) REFERENCES source_documents(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS chunks (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL,
  conversation_id TEXT NOT NULL,
  start_at TEXT NOT NULL,
  end_at TEXT NOT NULL,
  text TEXT NOT NULL,
  searchable_text TEXT NOT NULL,
  message_ids_json TEXT NOT NULL,
  metadata_json TEXT NOT NULL DEFAULT '{{}}'
);

CREATE TABLE IF NOT EXISTS chunk_messages (
  chunk_id TEXT NOT NULL,
  message_id TEXT NOT NULL,
  position INTEGER NOT NULL,
  PRIMARY KEY (chunk_id, message_id),
  FOREIGN KEY (chunk_id) REFERENCES chunks(id) ON DELETE CASCADE,
  FOREIGN KEY (message_id) REFERENCES messages(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS embedding_models (
  id TEXT PRIMARY KEY,
  provider TEXT NOT NULL,
  model TEXT NOT NULL,
  dimensions INTEGER NOT NULL,
  distance_metric TEXT NOT NULL DEFAULT 'cosine',
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  metadata_json TEXT NOT NULL DEFAULT '{{}}',
  UNIQUE(provider, model, dimensions, distance_metric)
);

CREATE TABLE IF NOT EXISTS embeddings (
  id TEXT PRIMARY KEY,
  owner_type TEXT NOT NULL CHECK(owner_type IN ('message', 'chunk', 'temporal_fact', 'graph_node', 'graph_edge', 'time_node', 'summary')),
  owner_id TEXT NOT NULL,
  embedding_model_id TEXT NOT NULL,
  dimensions INTEGER NOT NULL,
  vector_format TEXT NOT NULL DEFAULT 'float32-le',
  vector BLOB NOT NULL,
  text_hash TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  metadata_json TEXT NOT NULL DEFAULT '{{}}',
  FOREIGN KEY (embedding_model_id) REFERENCES embedding_models(id) ON DELETE CASCADE,
  UNIQUE(owner_type, owner_id, embedding_model_id)
);

CREATE TABLE IF NOT EXISTS temporal_facts (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL,
  conversation_id TEXT NOT NULL,
  chunk_id TEXT,
  source_message_id TEXT,
  subject TEXT NOT NULL,
  relation TEXT NOT NULL,
  object TEXT NOT NULL,
  occurred_at TEXT NOT NULL,
  valid_from TEXT,
  valid_to TEXT,
  confidence REAL NOT NULL DEFAULT 1.0,
  evidence TEXT NOT NULL,
  metadata_json TEXT NOT NULL DEFAULT '{{}}',
  FOREIGN KEY (chunk_id) REFERENCES chunks(id) ON DELETE SET NULL,
  FOREIGN KEY (source_message_id) REFERENCES messages(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS graph_nodes (
  id TEXT PRIMARY KEY,
  node_type TEXT NOT NULL,
  label TEXT NOT NULL,
  project_id TEXT,
  conversation_id TEXT,
  first_seen_at TEXT,
  last_seen_at TEXT,
  description TEXT,
  metadata_json TEXT NOT NULL DEFAULT '{{}}',
  UNIQUE(node_type, label, project_id, conversation_id)
);

CREATE TABLE IF NOT EXISTS graph_edges (
  id TEXT PRIMARY KEY,
  source_node_id TEXT NOT NULL,
  target_node_id TEXT NOT NULL,
  relation TEXT NOT NULL,
  project_id TEXT,
  conversation_id TEXT,
  temporal_fact_id TEXT,
  occurred_at TEXT,
  valid_from TEXT,
  valid_to TEXT,
  weight REAL NOT NULL DEFAULT 1.0,
  evidence TEXT,
  metadata_json TEXT NOT NULL DEFAULT '{{}}',
  FOREIGN KEY (source_node_id) REFERENCES graph_nodes(id) ON DELETE CASCADE,
  FOREIGN KEY (target_node_id) REFERENCES graph_nodes(id) ON DELETE CASCADE,
  FOREIGN KEY (temporal_fact_id) REFERENCES temporal_facts(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS time_nodes (
  id TEXT PRIMARY KEY,
  granularity TEXT NOT NULL CHECK(granularity IN ('day', 'week', 'month', 'quarter', 'year')),
  label TEXT NOT NULL,
  start_at TEXT NOT NULL,
  end_at TEXT NOT NULL,
  parent_id TEXT,
  summary TEXT,
  metadata_json TEXT NOT NULL DEFAULT '{{}}',
  FOREIGN KEY (parent_id) REFERENCES time_nodes(id) ON DELETE SET NULL,
  UNIQUE(granularity, label)
);

CREATE TABLE IF NOT EXISTS time_node_chunks (
  time_node_id TEXT NOT NULL,
  chunk_id TEXT NOT NULL,
  PRIMARY KEY (time_node_id, chunk_id),
  FOREIGN KEY (time_node_id) REFERENCES time_nodes(id) ON DELETE CASCADE,
  FOREIGN KEY (chunk_id) REFERENCES chunks(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS time_node_facts (
  time_node_id TEXT NOT NULL,
  temporal_fact_id TEXT NOT NULL,
  PRIMARY KEY (time_node_id, temporal_fact_id),
  FOREIGN KEY (time_node_id) REFERENCES time_nodes(id) ON DELETE CASCADE,
  FOREIGN KEY (temporal_fact_id) REFERENCES temporal_facts(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS retrieval_runs (
  id TEXT PRIMARY KEY,
  query TEXT NOT NULL,
  project_id TEXT,
  conversation_id TEXT,
  start_at TEXT,
  end_at TEXT,
  top_k INTEGER NOT NULL,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  answer TEXT,
  metadata_json TEXT NOT NULL DEFAULT '{{}}'
);

CREATE TABLE IF NOT EXISTS retrieval_results (
  retrieval_run_id TEXT NOT NULL,
  rank INTEGER NOT NULL,
  chunk_id TEXT,
  temporal_fact_id TEXT,
  score REAL NOT NULL,
  reason TEXT,
  PRIMARY KEY (retrieval_run_id, rank),
  FOREIGN KEY (retrieval_run_id) REFERENCES retrieval_runs(id) ON DELETE CASCADE,
  FOREIGN KEY (chunk_id) REFERENCES chunks(id) ON DELETE SET NULL,
  FOREIGN KEY (temporal_fact_id) REFERENCES temporal_facts(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS eval_cases (
  id TEXT PRIMARY KEY,
  query TEXT NOT NULL,
  project_id TEXT,
  conversation_id TEXT,
  start_at TEXT,
  end_at TEXT,
  required_terms_json TEXT NOT NULL DEFAULT '[]',
  forbidden_terms_json TEXT NOT NULL DEFAULT '[]',
  expected_chunk_ids_json TEXT NOT NULL DEFAULT '[]',
  metadata_json TEXT NOT NULL DEFAULT '{{}}'
);

CREATE TABLE IF NOT EXISTS eval_runs (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
  description TEXT,
  metadata_json TEXT NOT NULL DEFAULT '{{}}'
);

CREATE TABLE IF NOT EXISTS eval_results (
  eval_run_id TEXT NOT NULL,
  eval_case_id TEXT NOT NULL,
  retrieval_run_id TEXT,
  passed INTEGER NOT NULL CHECK(passed IN (0, 1)),
  score REAL NOT NULL DEFAULT 0.0,
  missing_terms_json TEXT NOT NULL DEFAULT '[]',
  forbidden_terms_found_json TEXT NOT NULL DEFAULT '[]',
  boundary_violations_json TEXT NOT NULL DEFAULT '[]',
  metadata_json TEXT NOT NULL DEFAULT '{{}}',
  PRIMARY KEY (eval_run_id, eval_case_id),
  FOREIGN KEY (eval_run_id) REFERENCES eval_runs(id) ON DELETE CASCADE,
  FOREIGN KEY (eval_case_id) REFERENCES eval_cases(id) ON DELETE CASCADE,
  FOREIGN KEY (retrieval_run_id) REFERENCES retrieval_runs(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_scope_time ON messages(project_id, conversation_id, sent_at);
CREATE INDEX IF NOT EXISTS idx_messages_source_document ON messages(source_document_id);
CREATE INDEX IF NOT EXISTS idx_chunks_scope_time ON chunks(project_id, conversation_id, start_at, end_at);
CREATE INDEX IF NOT EXISTS idx_chunk_messages_message ON chunk_messages(message_id);
CREATE INDEX IF NOT EXISTS idx_embeddings_owner ON embeddings(owner_type, owner_id);
CREATE INDEX IF NOT EXISTS idx_embeddings_model ON embeddings(embedding_model_id);
CREATE INDEX IF NOT EXISTS idx_temporal_facts_scope_time ON temporal_facts(project_id, conversation_id, occurred_at);
CREATE INDEX IF NOT EXISTS idx_temporal_facts_chunk ON temporal_facts(chunk_id);
CREATE INDEX IF NOT EXISTS idx_graph_nodes_scope ON graph_nodes(project_id, conversation_id, node_type, label);
CREATE INDEX IF NOT EXISTS idx_graph_edges_source ON graph_edges(source_node_id, relation);
CREATE INDEX IF NOT EXISTS idx_graph_edges_target ON graph_edges(target_node_id, relation);
CREATE INDEX IF NOT EXISTS idx_graph_edges_time ON graph_edges(project_id, conversation_id, occurred_at);
CREATE INDEX IF NOT EXISTS idx_time_nodes_window ON time_nodes(granularity, start_at, end_at);
CREATE INDEX IF NOT EXISTS idx_time_node_chunks_chunk ON time_node_chunks(chunk_id);
CREATE INDEX IF NOT EXISTS idx_time_node_facts_fact ON time_node_facts(temporal_fact_id);
CREATE INDEX IF NOT EXISTS idx_retrieval_runs_created ON retrieval_runs(created_at);

INSERT OR IGNORE INTO schema_migrations(version) VALUES ({SCHEMA_VERSION});
"""


def initialize_database(db_path: Path, *, reset: bool = False) -> Path:
    db_path = db_path.expanduser().resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if reset and db_path.exists():
        db_path.unlink()

    with sqlite3.connect(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    return db_path


def table_counts(db_path: Path) -> dict[str, int]:
    tables = [
        "source_documents",
        "messages",
        "chunks",
        "embeddings",
        "temporal_facts",
        "graph_nodes",
        "graph_edges",
        "time_nodes",
        "eval_cases",
    ]
    with sqlite3.connect(db_path) as conn:
        return {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}


def main() -> None:
    parser = argparse.ArgumentParser(description="Set up SQLite storage for time-based message RAG evals")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="SQLite DB path; defaults to .data/timebased_message_rag.sqlite3")
    parser.add_argument("--reset", action="store_true", help="Delete and recreate the database")
    args = parser.parse_args()

    db_path = initialize_database(args.db, reset=args.reset)
    print(f"initialized {db_path}")
    print("tables:")
    for table, count in table_counts(db_path).items():
        print(f"  {table}: {count}")


if __name__ == "__main__":
    main()
