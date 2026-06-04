from __future__ import annotations

import os
import unittest
import sys
from pathlib import Path

# Makes the test runnable as a script
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


from dotenv import load_dotenv

from engine.chunker import make_chunk
from engine.fact_extractor import OpenAIFactExtractor
from engine.models import TemporalFact
from engine.utils import parse_time
from tests.pipeline_test import sample_messages


load_dotenv()


@unittest.skipUnless(os.environ.get("OPENAI_API_KEY"), "OPENAI_API_KEY is required.")
class OpenAIFactExtractorTest(unittest.TestCase):
    def test_extracts_temporal_facts_from_sample_message_chunk(self) -> None:
        messages = [message for message in sample_messages() if message.id in {"m1", "m2"}]
        print(messages, '\n')
        chunk = make_chunk(("acme", "acme-impl", parse_time("2026-05-28T09:00:00-06:00")), messages)
        print(chunk, '\n')
        facts = OpenAIFactExtractor().extract(chunk)
        print(facts, '\n')

        self.assertGreaterEqual(len(facts), 1)
        self.assertTrue(all(isinstance(fact, TemporalFact) for fact in facts))
        self.assertTrue(all(fact.project_id == chunk.project_id for fact in facts))
        self.assertTrue(all(fact.conversation_id == chunk.conversation_id for fact in facts))
        self.assertTrue(all(fact.chunk_id == chunk.id for fact in facts))
        self.assertTrue(all(fact.occurred_at == chunk.start_at for fact in facts))
        self.assertTrue(all(fact.evidence in chunk.text for fact in facts))

        fact_text = "\n".join(f"{fact.subject} {fact.relation} {fact.object}" for fact in facts).lower()
        self.assertIn("sso", fact_text)
        self.assertIn("blocker", fact_text)


if __name__ == "__main__":
    unittest.main()
