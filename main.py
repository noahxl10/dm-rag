#!/usr/bin/env python3
"""
CLI entrypoint for TBMR (Time-based Message RAG)

The implementation lives under the engine folder.

Example:

Run:
  python3 main.py --demo
  python3 main.py --eval
  python3 main.py --query "What did the Acme implementation conversation entail on May 28, 2026?" --project acme --conversation acme-impl
"""

from __future__ import annotations

import argparse
import json
import textwrap
from pathlib import Path

from engine.eval import run_eval, sample_eval_cases, sample_messages
from engine.temporal_message import TemporalMessageIndex
from engine.models import RetrievalResult


def print_result(result: RetrievalResult) -> None:
    print(result.answer)
    print("\n--- Debug ---")
    print("date_window:", tuple(v.isoformat() for v in result.date_window) if result.date_window else None)
    print("project_id:", result.project_id)
    print("conversation_id:", result.conversation_id)


def main() -> None:
    parser = argparse.ArgumentParser(description="Time-based message RAG eval harness")
    parser.add_argument("--demo", action="store_true", help="Print indexed chunks and temporal facts")
    parser.add_argument("--eval", action="store_true", help="Run built-in boundary evals")
    parser.add_argument("--query", help="Run a single query")
    parser.add_argument("--project", dest="project_id", help="Optional project filter")
    parser.add_argument("--conversation", dest="conversation_id", help="Optional conversation filter")
    parser.add_argument("--sqlite", type=Path, help="Optional path to write the built index as SQLite")
    parser.add_argument("--json", action="store_true", help="Print eval results as JSON")
    args = parser.parse_args()

    index = TemporalMessageIndex(chunk_minutes=30)
    index.build(sample_messages())

    if args.sqlite:
        index.save_sqlite(args.sqlite)
        print(f"wrote {args.sqlite}")

    if args.demo:
        print("Chunks:")
        for chunk in index.chunks:
            print(f"- {chunk.id} messages={chunk.source_message_ids}")
        print("\nTemporal facts:")
        for fact in index.facts:
            print(f"- {fact.as_sentence()} evidence={fact.evidence}")

    if args.eval:
        report = run_eval(index, sample_eval_cases())
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"Eval: {report['passed']}/{report['total']} passed")
            for result in report["results"]:
                status = "PASS" if result["passed"] else "FAIL"
                print(f"\n[{status}] {result['id']}")
                for key in [
                    "missing_terms",
                    "forbidden_terms_found",
                    "forbidden_projects_found",
                    "forbidden_conversations_found",
                    "missing_expected_chunks",
                ]:
                    if result[key]:
                        print(f"  {key}: {result[key]}")
                print(textwrap.indent(result["answer"], "  "))

    if args.query:
        result = index.retrieve(args.query, project_id=args.project_id, conversation_id=args.conversation_id)
        print_result(result)

    if not (args.demo or args.eval or args.query or args.sqlite):
        parser.print_help()


if __name__ == "__main__":
    main()
