# Daily Brew Assignment — Agent Instructions

## Project Structure
- `part_b/`: Brew Buddy AI customer assistant optimization (mandatory)
  - `kb/`: Knowledge base text files (`kb-001` to `kb-018`)
  - `eval/`: `questions.txt` (15 test queries) and `expected.md` (scoring criteria)
  - `baseline.py`: Starter naive version (sends full KB every request)
  - `brew_buddy.py`: Optimized version using BM25 retrieval + Hinglish query normalization
  - `evaluate.py`: Compares `results_baseline.json` vs `results_mine.json` and computes token/cost/latency metrics
- `part_c/`: Internal "Where is my order?" support tool
  - `generate_data.py`: Expands the 4 sample orders and 2 sample tickets to ~1,000 orders and realistic tickets
  - `data/`: `orders.csv` and `tickets.csv`
  - `db.py`: SQLite schema, indexes, CSV loader, search, flag queries, and reply persistence
  - `app.py`: Starlette + Uvicorn web API & static server
  - `static/`: Internal support dashboard UI (`index.html`, `styles.css`, `app.js`)
- `tests/`: Automated unit and API tests (run with `python -m unittest discover -s tests`)

## Conventions
- Keep API keys out of git. Always read secrets from `.env` or environment variables (`.env.example` lists required vars).
- Do not fabricate benchmark numbers or test outputs; run `baseline.py` and `brew_buddy.py` against the real Gemini API for final metrics.
- Keep functions small, documented, and easy to explain and extend live.
- Preserve existing starter interfaces (`load_kb`, `call_llm`, `answer` in `baseline.py`) when building `brew_buddy.py`.

## How to Run
- Part B: `cd part_b && python baseline.py` and `python brew_buddy.py` and `python evaluate.py`
- Part C: `cd part_c && python generate_data.py && uvicorn app:app --reload --port 8000`
- Tests: `python -m unittest discover -s tests`

## What Not To Do
- Never commit `.env`, `*.db`, or real API keys.
- Never silently swallow API errors or mock numbers inside production evaluation scripts.
- Never alter the 4 starter rows in `orders.csv` or 2 starter rows in `tickets.csv`.
