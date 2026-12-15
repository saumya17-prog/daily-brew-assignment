# AI Notes

## 3 Places Where the AI Got Something Wrong or Sub-Optimal (and How I Caught & Fixed It)

1. **Naive BM25 missed Hinglish customer queries**
   - *What happened*: Initial BM25 tokenization only matched English words. For `eval/questions.txt` Q7 (`"cold brew kitne din chalega kholne ke baad?"`), it only matched `"cold"` and `"brew"`, which appear across 5+ KB entries (`kb-002`, `kb-006`, `kb-018`), pushing `kb-001` (storage: 7 days after opening) out of the top results.
   - *How I caught & fixed it*: Tested retrieval directly against the Hinglish queries in `tests/test_part_b.py` (`test_hinglish_retrieval`) and added `HINGLISH_ALIASES` query expansion in `part_b/brew_buddy.py` so terms like `kholne` (`opening`), `din` (`days`), and `chalega` (`last`) map to KB vocabulary.

2. **Searching by Order ID or AWB only returned the single matching order**
   - *What happened*: A straightforward `WHERE order_id = ? OR awb = ?` query returns only 1 row, violating the requirement to *"show all of that customer's orders, newest first"* when support looks up a ticket by Order ID (for example, searching `DB10231` would hide Asha R's newer `DB10233` order).
   - *How I caught & fixed it*: Checked `DB10231` vs `DB10233` in the starter CSV and updated `search_customer_orders()` in `part_c/db.py` to resolve `customer_phone` first, then fetch all rows for that phone sorted by `created_at DESC`, highlighting the exact matched order in the UI.

3. **Output token counting missed Gemini 2.5 thinking tokens**
   - *What happened*: `baseline.py` originally read only `usageMetadata.candidatesTokenCount`, which excludes `thoughtsTokenCount` on Gemini 2.5 models even though thinking tokens are billed at output rates.
   - *How I caught & fixed it*: Checked the Gemini API `usageMetadata` schema and updated `call_llm()` in `part_b/baseline.py` to sum `candidatesTokenCount + thoughtsTokenCount` so cost comparisons remain honest.

---

## 1 Decision I Made Against the AI's Suggestion (and Why)

- **AI suggestion**: Use sentence-transformer embeddings / a vector store for Part B retrieval, and build Part C with a separate React frontend + Postgres.
- **My decision**: Keep Part B on pure-Python **BM25 + Hinglish alias expansion** and Part C on **SQLite + Starlette + vanilla HTML/JS**.
- **Why**: With an 18-entry KB, BM25 runs in <1 ms locally with zero embedding API cost or heavy ML dependencies, and anyone can run the entire repo in under 5 minutes (`pip install -r requirements.txt`). SQLite gives real `O(log N)` indexed queries and persistent ticket replies with zero external database setup.
