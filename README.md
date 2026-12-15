# Daily Brew — Tech Intern Assignment (Parts B & C)

Customer assistant optimization (**Part B**) and internal "Where is my order?" support tool (**Part C**) for Daily Brew.

---

## Quick Start (Under 5 Minutes)

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure API Key (Part B Only)

Copy `.env.example` to `.env` and add your Gemini API key.

```bash
cp .env.example .env
```

Edit `.env`:

```env
GEMINI_API_KEY=your_google_ai_studio_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_USD_TO_INR=85.0
```

Get your API key from [Google AI Studio](https://aistudio.google.com/apikey).

**Important:** Never upload `.env` or expose your API key on GitHub.

### 3. Run Part B — Brew Buddy Evaluation

```bash
cd part_b
python baseline.py
python brew_buddy.py
python evaluate.py --show-answers
```

### 4. Run Part C — Support Tool

Open a new terminal from the project root:

```bash
cd part_c
python generate_data.py
uvicorn app:app --reload --port 8000
```

Open your browser:

http://127.0.0.1:8000

### 5. Run Automated Tests

From the project root:

```bash
python -m unittest discover -s tests
```

---

## Part B: Making Brew Buddy Cheaper and Better

### What I Implemented

The baseline implementation (`baseline.py`) sends all 18 KB entries from `part_b/kb/` in every system prompt.

My optimized implementation (`brew_buddy.py`) improves retrieval using:

- **Okapi BM25:** Retrieves only the top 3 relevant knowledge-base entries.
- **Hinglish Query Expansion:** Maps Hinglish words to English keywords to improve retrieval.
- **Empty Context Handling:** If no relevant KB entry matches, the system sends a one-line empty-context marker instead of the entire knowledge base.

For example, a query such as:

"Cold brew kitne din chalega kholne ke baad?"

is expanded using Hinglish aliases such as `kitne`, `din`, `chalega`, and `kholne` to improve retrieval of relevant knowledge-base content.

### Why BM25 Instead of Embeddings?

1. No additional embedding API calls.
2. Lower retrieval overhead.
3. Deterministic and easy to inspect.
4. Suitable for a small FAQ knowledge base.
5. Retrieved entries can be inspected in `results_mine.json`.

### Evaluation Results

The following results were measured across 15 questions using `gemini-2.5-flash` during the original evaluation.

| Version | Avg input tokens | Avg output tokens | Estimated cost per 1,000 questions | Avg latency | Good answers |
|---|---:|---:|---:|---:|---:|
| Baseline | 1196.0 | 50.1 | ₹41.14 | 3.72 s | 15/15 |
| Mine (BM25 Top-3) | 235.5 | 51.1 | ₹16.86 | 1.39 s | 15/15 |

**Measured improvements:**

- 80.3% fewer average input tokens.
- 59.0% lower estimated cost.
- 2.68× faster average response time.
- 15/15 good answers for both implementations.

**Cost calculation assumptions:**

The original evaluation used the following `gemini-2.5-flash` pricing assumptions:

- Input: $0.30 per 1 million tokens.
- Output: $2.50 per 1 million tokens.
- Exchange rate: $1 = ₹85.

These are historical evaluation assumptions, not a claim about the current model's pricing.

**Note:** The current `.env.example` configuration uses `gemini-3.5-flash-lite`. The results above have not been remeasured using this model. A new evaluation is required to produce directly comparable results for the updated model.

### Bonus: Expanding to Dubai

The application can be extended to support additional markets without duplicating the entire codebase.

1. Maintain shared knowledge-base entries in a common folder.
2. Create market-specific configurations such as `IN` and `AE`.
3. Store currency, delivery timelines, prices, and support channels in market configurations.
4. Add localized knowledge-base entries for different markets.
5. Pass the selected language and market information into the system prompt.

---

## Part C: Where Is My Order? — Internal Support Tool

### Features Implemented

**1. Dataset Generation**

- Expanded 4 sample orders into 1,000 order records.
- Expanded 2 sample tickets into 43 support tickets.
- Generated datasets are stored in CSV files.

**2. SQLite Database**

- Loads order and ticket data into SQLite.
- Uses database indexes for efficient searching.
- Stores ticket replies persistently.

**3. Unified Search**

Supports searching using:

- Customer phone number.
- Order ID.
- AWB (tracking number).

The application identifies the customer's phone number and displays all their orders, newest first.

**4. Suggested Replies**

- Displays the customer's latest order.
- Generates status-aware suggested replies.
- Supports packed, shipped, delivered, and returned order statuses.
- Allows support agents to edit responses.
- Saves replies when the agent clicks Send & Resolve.

**5. Support Flags**

Two important flags are implemented:

- **Delayed Shipments:** Identifies orders shipped more than 7 days ago that are still not delivered.
- **Multiple Open Tickets:** Identifies customers with more than one unresolved support ticket.

The dashboard provides a dedicated Flagged Shipments tab and a filter for flagged tickets.

### Scaling: What If There Were 100,000 Orders?

The application uses SQLite indexes to support efficient lookups.

Important indexes include:

```sql
CREATE INDEX idx_orders_phone_created
ON orders (customer_phone, created_at DESC);

CREATE INDEX idx_orders_awb
ON orders (awb);

CREATE INDEX idx_orders_status_created
ON orders (status, created_at);
```

The Order ID is indexed through its primary key.

These indexes reduce the need to scan the entire dataset for individual searches.

For 100,000 orders, indexed lookups have approximately O(log N) complexity rather than a full O(N) table scan.

SQLite also provides persistent storage for ticket replies and maintains data across application restarts.

---

## What I Would Improve With Another Week

### Part B

1. Add an order-status fast path to avoid unnecessary LLM calls for simple order-status questions.
2. Connect Part B with Part C's SQLite database where appropriate.
3. Add multilingual evaluation using Hindi and Arabic questions.
4. Implement automated answer-quality evaluation.

### Part C

1. Integrate live courier tracking using delivery webhooks.
2. Add delivery SLA alerts.
3. Implement pagination for large datasets.
4. Add authentication and role-based access for support agents.

---

## Project Structure

```text
daily-brew-assignment/
│
├── part_b/
│   ├── baseline.py
│   ├── brew_buddy.py
│   ├── evaluate.py
│   ├── kb/
│   └── eval/
│
├── part_c/
│   ├── app.py
│   ├── db.py
│   ├── generate_data.py
│   ├── data/
│   └── static/
│
├── tests/
├── ai-logs/
├── AGENTS.md
├── AI_NOTES.md
├── README.md
├── requirements.txt
├── .env.example
└── .gitignore
```

---

## Technologies Used

- Python
- Gemini API
- BM25 Retrieval
- SQLite
- FastAPI
- HTML
- CSS
- JavaScript
- Git and GitHub

---

## Author

**Saumya Jain**

Daily Brew — Tech Intern Assignment (Parts B & C)
