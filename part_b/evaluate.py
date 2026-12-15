"""Compare baseline.py vs brew_buddy.py on token usage, latency, cost, and answers."""

import argparse
import json
import os
from pathlib import Path

try:
    from .baseline import BASE_DIR, _load_env_file
except ImportError:
    from baseline import BASE_DIR, _load_env_file

_load_env_file()

# Gemini 2.5 Flash standard paid-tier rates (USD per 1M tokens)
DEFAULT_INPUT_USD_PER_1M = 0.30
DEFAULT_OUTPUT_USD_PER_1M = 2.50


def summarize(
    results: list[dict],
    input_usd_per_1m: float = DEFAULT_INPUT_USD_PER_1M,
    output_usd_per_1m: float = DEFAULT_OUTPUT_USD_PER_1M,
    usd_to_inr: float = 85.0,
) -> dict:
    """Compute averages and estimated INR cost per 1,000 questions."""
    if not results:
        return {
            "count": 0,
            "avg_input_tokens": 0.0,
            "avg_output_tokens": 0.0,
            "avg_latency_s": 0.0,
            "cost_per_1k_inr": 0.0,
        }

    n = len(results)
    avg_in = sum(r["input_tokens"] for r in results) / n
    avg_out = sum(r["output_tokens"] for r in results) / n
    avg_lat = sum(r["latency_s"] for r in results) / n

    cost_per_1k_usd = ((avg_in / 1_000_000) * input_usd_per_1m + (avg_out / 1_000_000) * output_usd_per_1m) * 1000
    cost_per_1k_inr = cost_per_1k_usd * usd_to_inr

    return {
        "count": n,
        "avg_input_tokens": round(avg_in, 1),
        "avg_output_tokens": round(avg_out, 1),
        "avg_latency_s": round(avg_lat, 2),
        "cost_per_1k_inr": round(cost_per_1k_inr, 2),
    }


def main():
    parser = argparse.ArgumentParser(description="Evaluate Brew Buddy baseline vs optimized results.")
    parser.add_argument("--baseline", default=str(BASE_DIR / "results_baseline.json"))
    parser.add_argument("--mine", default=str(BASE_DIR / "results_mine.json"))
    parser.add_argument("--show-answers", action="store_true", help="Print side-by-side answers for manual grading.")
    args = parser.parse_args()

    usd_to_inr = float(os.getenv("GEMINI_USD_TO_INR", "85.0"))

    baseline_path = Path(args.baseline)
    mine_path = Path(args.mine)
    if not baseline_path.exists() or not mine_path.exists():
        raise FileNotFoundError(
            "Run both `python baseline.py` and `python brew_buddy.py` first to generate results JSON files."
        )

    baseline_res = json.loads(baseline_path.read_text(encoding="utf-8"))
    mine_res = json.loads(mine_path.read_text(encoding="utf-8"))

    b_stats = summarize(baseline_res, usd_to_inr=usd_to_inr)
    m_stats = summarize(mine_res, usd_to_inr=usd_to_inr)

    print("\n| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (₹) | Avg latency (s) | Good answers (out of 15) |")
    print("|---|---:|---:|---:|---:|---:|")
    print(
        f"| Baseline | {b_stats['avg_input_tokens']} | {b_stats['avg_output_tokens']} | "
        f"₹{b_stats['cost_per_1k_inr']} | {b_stats['avg_latency_s']} | (grade manually) |"
    )
    print(
        f"| Mine (BM25 Top-3) | {m_stats['avg_input_tokens']} | {m_stats['avg_output_tokens']} | "
        f"₹{m_stats['cost_per_1k_inr']} | {m_stats['avg_latency_s']} | (grade manually) |"
    )

    if b_stats["avg_input_tokens"] > 0:
        token_drop = (1 - m_stats["avg_input_tokens"] / b_stats["avg_input_tokens"]) * 100
        cost_drop = (1 - m_stats["cost_per_1k_inr"] / b_stats["cost_per_1k_inr"]) * 100
        print(f"\nInput token reduction: {token_drop:.1f}% | Est. cost reduction: {cost_drop:.1f}%")

    if args.show_answers:
        expected_lines = []
        expected_file = BASE_DIR / "eval" / "expected.md"
        if expected_file.exists():
            expected_lines = [
                ln.strip()
                for ln in expected_file.read_text(encoding="utf-8").splitlines()
                if ln.strip() and ln.strip()[0].isdigit()
            ]
        print("\n--- Side-by-side Answer Review ---")
        for i, (b, m) in enumerate(zip(baseline_res, mine_res), start=1):
            print(f"\nQ{i}: {b['question']}")
            if i - 1 < len(expected_lines):
                print(f"Expected: {expected_lines[i - 1]}")
            print(f"Retrieved: {m.get('retrieved_kb', [])}")
            print(f"Baseline : {b['answer']}")
            print(f"Mine     : {m['answer']}")


if __name__ == "__main__":
    main()
