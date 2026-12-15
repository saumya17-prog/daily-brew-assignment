"""Unit tests for Part B knowledge base, eval set, BM25 retrieval, and cost summary."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from part_b import baseline, brew_buddy, evaluate


class TestPartB(unittest.TestCase):
    def test_kb_has_at_least_15_entries(self):
        entries = brew_buddy.load_kb_entries()
        self.assertGreaterEqual(len(entries), 15)
        ids = {e.entry_id for e in entries}
        for required_id in ("kb-001", "kb-002", "kb-003", "kb-004", "kb-005"):
            self.assertIn(required_id, ids)

    def test_eval_has_15_questions(self):
        questions_path = ROOT / "part_b" / "eval" / "questions.txt"
        lines = [q.strip() for q in questions_path.read_text(encoding="utf-8").splitlines() if q.strip()]
        self.assertEqual(len(lines), 15)

    def test_retrieval_finds_storage_for_hinglish_query(self):
        _, ids = brew_buddy.retrieve_kb_context("cold brew kitne din chalega kholne ke baad?", top_k=3)
        self.assertIn("kb-001", ids)

    def test_retrieval_finds_caffeine_for_hinglish_query(self):
        _, ids = brew_buddy.retrieve_kb_context("ek bottle cold brew mein kitna caffeine hota hai?", top_k=3)
        self.assertIn("kb-005", ids)

    def test_retrieval_finds_health_safety_for_pregnancy(self):
        _, ids = brew_buddy.retrieve_kb_context("Is it okay to drink cold brew during pregnancy?", top_k=3)
        self.assertIn("kb-003", ids)

    def test_off_topic_query_retrieves_no_entries(self):
        context, ids = brew_buddy.retrieve_kb_context("Who won the IPL?", top_k=3)
        self.assertEqual(ids, [])
        self.assertIn("No relevant", context)

    def test_brew_buddy_uses_fewer_prompt_chars_than_baseline(self):
        captured_prompts = []

        def fake_call_llm(system, user):
            captured_prompts.append(system)
            return ("Mocked answer", len(system) // 4, 12)

        with patch.object(baseline, "call_llm", side_effect=fake_call_llm), \
             patch.object(brew_buddy, "call_llm", side_effect=fake_call_llm):
            b_res = baseline.answer("How do I make cold brew at home?")
            m_res = brew_buddy.answer("How do I make cold brew at home?")

        self.assertLess(len(captured_prompts[1]), len(captured_prompts[0]))
        self.assertLess(m_res["input_tokens"], b_res["input_tokens"])
        self.assertIn("kb-002", m_res["retrieved_kb"])

    def test_evaluate_summarize(self):
        stats = evaluate.summarize(
            [
                {"input_tokens": 1000, "output_tokens": 100, "latency_s": 1.0},
                {"input_tokens": 500, "output_tokens": 50, "latency_s": 0.5},
            ],
            input_usd_per_1m=0.30,
            output_usd_per_1m=2.50,
            usd_to_inr=85.0,
        )
        self.assertEqual(stats["avg_input_tokens"], 750.0)
        self.assertEqual(stats["avg_output_tokens"], 75.0)
        self.assertGreater(stats["cost_per_1k_inr"], 0.0)


if __name__ == "__main__":
    unittest.main()
