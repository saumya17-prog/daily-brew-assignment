"""Unit and API tests for Part C ('Where is my order?' support tool)."""

import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from part_c import app as part_c_app
from part_c import db


class TestPartC(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_support.db"
        self.data_dir = ROOT / "part_c" / "data"
        db.init_db(db_path=self.db_path, data_dir=self.data_dir, force_reload=True)
        self.ref_now = datetime(2026, 12, 15, 19, 0, 0)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_dataset_has_1000_orders_and_starter_rows(self):
        stats = db.get_dashboard_stats(db_path=self.db_path, now=self.ref_now)
        self.assertEqual(stats["total_orders"], 1000)

        res = db.search_customer_orders("DB10231", db_path=self.db_path, now=self.ref_now)
        self.assertEqual(res["matched_phone"], "9876500011")
        # Asha R has DB10233 (Nov 25) and DB10231 (Nov 20) plus any generated orders, newest first.
        dates = [o["created_at"] for o in res["orders"]]
        self.assertEqual(dates, sorted(dates, reverse=True))
        order_ids = {o["order_id"] for o in res["orders"]}
        self.assertIn("DB10231", order_ids)
        self.assertIn("DB10233", order_ids)

    def test_search_by_awb_returns_all_customer_orders(self):
        res = db.search_customer_orders("DL883355", db_path=self.db_path, now=self.ref_now)
        self.assertEqual(res["matched_phone"], "9876500033")
        self.assertEqual(res["customer_name"], "Meera S")
        self.assertTrue(any(o["order_id"] == "DB10234" and o["is_exact_match"] for o in res["orders"]))

    def test_flags_shipped_over_7_days_and_multi_open_tickets(self):
        flagged_orders = db.get_flagged_orders(db_path=self.db_path, now=self.ref_now)
        flagged_ids = {o["order_id"] for o in flagged_orders}
        # DB10231 shipped 2026-11-20 (>7 days before 2026-12-15)
        self.assertIn("DB10231", flagged_ids)
        self.assertTrue(all(o["status"] == "shipped" for o in flagged_orders))

        tickets = db.get_open_tickets(db_path=self.db_path, now=self.ref_now)
        asha_tickets = [t for t in tickets if t["customer_phone"] == "9876500011"]
        self.assertGreater(len(asha_tickets), 1)
        self.assertTrue(all(t["flag_multi_open_tickets"] for t in asha_tickets))
        self.assertTrue(all(t["suggested_reply"] for t in tickets))

    def test_send_reply_persists_and_resolves_ticket(self):
        app = part_c_app.create_app(db_path=self.db_path, data_dir=self.data_dir)
        with TestClient(app) as client:
            resp = client.post(
                "/api/tickets/T501/reply",
                json={"reply_text": "Hi Asha, escalating DB10231 now!", "resolve": True},
            )
            self.assertEqual(resp.status_code, 200)
            self.assertTrue(resp.json()["resolved"])

            tickets_resp = client.get("/api/tickets")
            open_ids = {t["ticket_id"] for t in tickets_resp.json()["tickets"]}
            self.assertNotIn("T501", open_ids)


if __name__ == "__main__":
    unittest.main()
