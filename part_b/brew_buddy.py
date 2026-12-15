"""Optimized Brew Buddy assistant using BM25 retrieval (+ Hinglish query expansion).

Builds directly on top of baseline.py (`call_llm`, `SYSTEM_PROMPT`) while sending only
the top-k most relevant knowledge base entries instead of the entire knowledge base.
"""

import glob
import json
import math
import re
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

try:
    from .baseline import BASE_DIR, SYSTEM_PROMPT, call_llm
except ImportError:
    from baseline import BASE_DIR, SYSTEM_PROMPT, call_llm

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "do", "does",
    "for", "from", "have", "how", "i", "if", "in", "is", "it", "its", "me", "my",
    "of", "on", "or", "our", "so", "that", "the", "their", "there", "these", "this",
    "to", "was", "we", "what", "when", "where", "which", "who", "will", "with", "you",
    "your",
}

# Maps common Hinglish words in customer queries to English KB keywords so BM25
# retrieves the right entries even when questions mix Hindi and English.
HINGLISH_ALIASES = {
    "kitne": ["how", "many", "days"],
    "kitna": ["how", "much", "caffeine", "price"],
    "din": ["days", "shelf", "last"],
    "chalega": ["last", "finish", "days", "fresh"],
    "kholne": ["opening", "opened", "open"],
    "baad": ["after"],
    "ek": ["one", "200", "bottle"],
    "mein": ["in"],
    "hota": ["has", "contains"],
    "kaise": ["how"],
    "banaye": ["make", "brew", "cold", "water"],
    "banao": ["make", "brew"],
    "paani": ["water"],
    "doodh": ["milk"],
    "kahan": ["where", "order", "status"],
    "kab": ["when", "delivery", "ship"],
    "aayega": ["delivery", "arrive", "days"],
    "paisa": ["price", "refund", "cost"],
    "wapas": ["return", "refund"],
    "toota": ["damaged", "leaking", "replacement"],
    "kharaab": ["damaged", "spoiled"],
    "shakkar": ["sugar"],
    "cheeni": ["sugar"],
    "choot": ["discount", "offer", "coupon"],
}


@dataclass(frozen=True)
class KBEntry:
    entry_id: str
    topic: str
    raw_text: str
    tokens: list[str]


def tokenize(text: str, expand_hinglish: bool = False) -> list[str]:
    """Lowercase alphanumeric tokenization with stopword removal and optional Hinglish expansion."""
    raw_tokens = re.findall(r"[a-z0-9]+", text.lower())
    tokens: list[str] = []
    for tok in raw_tokens:
        if tok in STOPWORDS:
            continue
        tokens.append(tok)
        if expand_hinglish and tok in HINGLISH_ALIASES:
            tokens.extend(HINGLISH_ALIASES[tok])
    return tokens


def load_kb_entries(kb_dir: Path | None = None) -> list[KBEntry]:
    """Load each file in kb/ as a structured KBEntry."""
    target_dir = kb_dir or (BASE_DIR / "kb")
    entries: list[KBEntry] = []
    for path in sorted(glob.glob(str(target_dir / "*"))):
        raw = Path(path).read_text(encoding="utf-8").strip()
        if not raw:
            continue
        id_match = re.search(r"id:\s*(\S+)", raw)
        topic_match = re.search(r"topic:\s*(\S+)", raw)
        entry_id = id_match.group(1) if id_match else Path(path).stem
        topic = topic_match.group(1) if topic_match else "general"
        entries.append(
            KBEntry(
                entry_id=entry_id,
                topic=topic,
                raw_text=raw,
                tokens=tokenize(raw, expand_hinglish=False),
            )
        )
    return entries


class BM25Retriever:
    """Lightweight Okapi BM25 retriever over KBEntry items."""

    def __init__(self, entries: list[KBEntry], k1: float = 1.5, b: float = 0.75):
        self.entries = entries
        self.k1 = k1
        self.b = b
        self.doc_freqs: Counter[str] = Counter()
        self.term_freqs: list[Counter[str]] = []
        self.doc_lens: list[int] = []

        for entry in entries:
            tf = Counter(entry.tokens)
            self.term_freqs.append(tf)
            self.doc_lens.append(len(entry.tokens))
            for term in tf:
                self.doc_freqs[term] += 1

        self.avg_len = (
            sum(self.doc_lens) / len(self.doc_lens) if self.doc_lens else 1.0
        )

    def _idf(self, term: str) -> float:
        n_docs = len(self.entries)
        df = self.doc_freqs.get(term, 0)
        return math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))

    def search(self, query: str, top_k: int = 3) -> list[tuple[KBEntry, float]]:
        """Return up to top_k (KBEntry, score) pairs sorted descending by BM25 score."""
        q_tokens = tokenize(query, expand_hinglish=True)
        if not q_tokens or not self.entries:
            return []

        scored: list[tuple[KBEntry, float]] = []
        for idx, entry in enumerate(self.entries):
            tf = self.term_freqs[idx]
            doc_len = self.doc_lens[idx] or 1
            score = 0.0
            for term in q_tokens:
                freq = tf.get(term, 0)
                if freq == 0:
                    continue
                idf = self._idf(term)
                denom = freq + self.k1 * (1.0 - self.b + self.b * (doc_len / self.avg_len))
                score += idf * ((freq * (self.k1 + 1.0)) / denom)
            if score > 0.0:
                scored.append((entry, round(score, 4)))

        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:top_k]


_DEFAULT_ENTRIES = load_kb_entries()
_DEFAULT_RETRIEVER = BM25Retriever(_DEFAULT_ENTRIES)


def retrieve_kb_context(question: str, top_k: int = 3, retriever: BM25Retriever | None = None) -> tuple[str, list[str]]:
    """Retrieve the top_k KB entries formatted for SYSTEM_PROMPT, plus their IDs."""
    active_retriever = retriever or _DEFAULT_RETRIEVER
    hits = active_retriever.search(question, top_k=top_k)
    if not hits:
        return "No relevant knowledge base entries found.", []
    kb_text = "\n".join(entry.raw_text for entry, _ in hits)
    entry_ids = [entry.entry_id for entry, _ in hits]
    return kb_text, entry_ids


def answer(question: str, top_k: int = 3) -> dict:
    """Answer a customer question using only the top_k retrieved KB entries."""
    kb_subset, entry_ids = retrieve_kb_context(question, top_k=top_k)
    start = time.time()
    text, tok_in, tok_out = call_llm(SYSTEM_PROMPT.format(kb=kb_subset), question)
    return {
        "question": question,
        "retrieved_kb": entry_ids,
        "answer": text,
        "input_tokens": tok_in,
        "output_tokens": tok_out,
        "latency_s": round(time.time() - start, 2),
    }


if __name__ == "__main__":
    questions_path = BASE_DIR / "eval" / "questions.txt"
    with open(questions_path, encoding="utf-8") as f:
        questions = [q.strip() for q in f if q.strip()]

    results = [answer(q) for q in questions]
    out_path = BASE_DIR / "results_mine.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print("done:", len(results), "questions ->", out_path)
