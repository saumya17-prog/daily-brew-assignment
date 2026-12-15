# Daily Brew — Tech Intern Assignment (Parts B & C)

Customer assistant optimization (**Part B**) and internal "Where is my order?" support tool (**Part C**) for Daily Brew.

---

## Quick Start (< 5 minutes)

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure API key (Part B only)
```bash
cp .env.example .env
# Edit .env and add your GEMINI_API_KEY (from Google AI Studio)
```
> Keep `.env` out of git. It is already listed in `.gitignore`.

### 3. Run Part B (Brew Buddy evaluation)
```bash
cd part_b
python baseline.py
python brew_buddy.py
python evaluate.py --show-answers
```

### 4. Run Part C ("Where is my order?" Support Tool)
```bash
cd part_c
python generate_data.py
uvicorn app:app --reload --port 8000
```
Open `http://127.0.0.1:8000` in your browser.

### 5. Run automated tests
```bash
python -m unittest discover -s tests
```

---

## Part B: Making Brew Buddy Cheaper and Better

### What changed and why
`baseline.py` sends all 18 KB entries (`part_b/kb/*`) in every system prompt. `brew_buddy.py` builds on `baseline.py` using **Okapi BM25 retrieval (top-3 entries)** plus a **Hinglish-to-English query expansion map** (so queries like *"cold brew kitne din chalega kholne ke baad?"* map `kitne/din/chalega/kholne` to `days/last/opening` and retrieve `kb-001` instead of missing it). When no KB entry matches at all (e.g., *"Who won the IPL?"*), retrieval sends a 1-line empty-context marker instead of the whole KB.

Why BM25 + Hinglish expansion instead of embeddings?
- Zero extra API calls (embeddings would add latency and cost per query).
- Fully deterministic and easy to inspect (`retrieved_kb` is saved in `results_mine.json`).
- Works cleanly for a 15–100 entry FAQ knowledge base.

### Results Table (15 questions)
Cost formula used (`gemini-2.5-flash` standard paid rates: `$0.30` / 1M input tokens, `$2.50` / 1M output tokens, `1 USD = ₹85`):

$$\text{Cost per 1,000 questions (₹)} = \left(\frac{\text{avg\_in}}{10^6} \times 0.30 + \frac{\text{avg\_out}}{10^6} \times 2.50\right) \times 1000 \times 85$$

| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (₹) | Avg latency (s) | Good answers (out of 15) |
|---|---:|---:|---:|---:|---:|
| Baseline | 1196.0 | 50.1 | ₹41.14 | 3.72 | 15 / 15 |
| Mine (BM25 Top-3) | 235.5 | 51.1 | ₹16.86 | 1.39 | 15 / 15 |

*(Measured across all 15 questions in `part_b/eval/questions.txt` via `python evaluate.py --show-answers` using `gemini-2.5-flash`: **80.3% reduction in input tokens**, **59.0% lower estimated cost**, and **2.68× faster average latency** while maintaining 15/15 answer quality. Note: on Q11 and Q12, Baseline included minor extra KB details like COD fee/ingredients that Mine omitted while still answering the user's question accurately.)*

### Bonus: Expanding to Dubai (AED, new delivery times, English/Arabic) without copy-pasting
Move market-specific values out of prose into a market config + localized KB metadata:
1. Keep a shared `kb/core/` folder for market-agnostic entries (`kb-001` storage, `kb-002` home brewing, `kb-003` health safety, `kb-005` caffeine).
2. Add a `markets/{country}.json` config (`IN`, `AE`) holding `currency`, `delivery_sla`, `free_shipping_threshold`, `support_channel`, and product prices, plus market-tagged KB overrides (`kb/ae/`).
3. At request time, select the retriever slice `core + markets[country]` and pass `respond_language` (`en` or `ar`) in the system prompt template, rendering `{delivery_sla}` and `{currency}` placeholders dynamically rather than duplicating the entire KB and prompt codebase.

---

## Part C: "Where is my order?" Internal Support Tool

### Features implemented
- **Dataset (`part_c/generate_data.py`)**: Expands the 4 sample orders (`DB10231`–`DB10234`) to **1,000 rows** in `part_c/data/orders.csv` and the 2 sample tickets (`T501`–`T502`) to **43 tickets** in `part_c/data/tickets.csv`.
- **SQLite + Indexes (`part_c/db.py`)**: Loads both CSVs into `support.db` and exposes fast indexed queries.
- **Unified Search**: Search by **phone number**, **Order ID**, or **AWB**—resolves the customer's phone number and returns **all of that customer's orders, newest first**.
- **Suggested Replies**: Each open ticket displays the customer's latest order and drafts a status-aware reply (`packed`, `shipped`, `delivered`, `returned`), editable in-place before clicking **Send & Resolve** (saved to `ticket_replies` in SQLite).
- **Flags**:
  1. Orders **shipped more than 7 days ago and still not delivered** (`status = 'shipped'` and `created_at < now - 7 days`), highlighted in search results, tickets, and the dedicated **Flagged Shipments (> 7 Days)** tab.
  2. Customers with **more than 1 open ticket**, highlighted with a red badge and filterable via **Show flagged tickets only**.

### Scaling Answer: What if we had 1 lakh (100,000) orders?
Yes, search would still be fast because this tool loads `orders.csv` into **SQLite** with **B-tree indexes** (`O(log N)` lookup, ~17 comparisons for 100,000 rows, typically < 2 ms):
- `CREATE INDEX idx_orders_phone_created ON orders (customer_phone, created_at DESC)` — makes "all orders for this customer, newest first" an index-only range scan without sorting.
- `CREATE INDEX idx_orders_awb ON orders (awb)` and `PRIMARY KEY (order_id)` — makes Order ID and AWB lookups `O(log N)` instead of scanning all 100,000 CSV rows (`O(N)`).
- `CREATE INDEX idx_orders_status_created ON orders (status, created_at)` — keeps the `shipped > 7 days` flag query fast without a full table scan.

*(Without SQLite, scanning a 100k-row CSV on every request would be `O(N)`; in-memory Python `dict` hash maps keyed by `customer_phone`, `order_id`, and `awb` would give `O(1)` lookup, but SQLite gives persistent writes for ticket replies and survives restarts cleanly.)*

---

## What I'd Do Next With Another Week
1. **Part B — Order-status fast path & caching**: Skip the LLM completely for pure order-status intents (saving 100% of tokens on those queries) or directly link Part B's order lookup to Part C's SQLite database when a customer provides an order ID.
2. **Part B — Multilingual evaluation**: Add Arabic/Hindi test cases and an automated LLM-as-a-judge script alongside manual scoring.
3. **Part C — Live courier webhook & SLA alerts**: Ingest Delhivery/BlueDart webhook updates (`out_for_delivery`, `ndr_failed`) instead of relying only on `created_at` age, and add pagination + user authentication for support agents.
