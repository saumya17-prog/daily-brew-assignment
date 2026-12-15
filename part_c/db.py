"""SQLite storage, indexing, search, flag detection, and suggested replies for Part C."""

import csv
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = BASE_DIR / "data"
DEFAULT_DB_PATH = BASE_DIR / "support.db"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    customer_phone TEXT NOT NULL,
    customer_name TEXT NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    courier TEXT NOT NULL DEFAULT '',
    awb TEXT NOT NULL DEFAULT '',
    pincode TEXT NOT NULL,
    items TEXT NOT NULL,
    total INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_orders_phone_created
    ON orders (customer_phone, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_orders_awb
    ON orders (awb);
CREATE INDEX IF NOT EXISTS idx_orders_status_created
    ON orders (status, created_at);

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id TEXT PRIMARY KEY,
    customer_phone TEXT NOT NULL,
    created_at TEXT NOT NULL,
    channel TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_tickets_phone_status
    ON tickets (customer_phone, status);
CREATE INDEX IF NOT EXISTS idx_tickets_status_created
    ON tickets (status, created_at DESC);

CREATE TABLE IF NOT EXISTS ticket_replies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id TEXT NOT NULL,
    reply_text TEXT NOT NULL,
    sent_at TEXT NOT NULL,
    FOREIGN KEY (ticket_id) REFERENCES tickets (ticket_id)
);
"""


def get_connection(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path = DEFAULT_DB_PATH, data_dir: Path = DEFAULT_DATA_DIR, force_reload: bool = False) -> None:
    """Create tables/indexes and load orders.csv + tickets.csv if empty or force_reload is True."""
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        existing_orders = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        if existing_orders == 0 or force_reload:
            conn.execute("DELETE FROM orders")
            conn.execute("DELETE FROM tickets")
            orders_csv = data_dir / "orders.csv"
            tickets_csv = data_dir / "tickets.csv"

            with open(orders_csv, encoding="utf-8") as f:
                reader = csv.DictReader(f)
                conn.executemany(
                    """INSERT INTO orders
                       (order_id, customer_phone, customer_name, created_at, status, courier, awb, pincode, items, total)
                       VALUES (:order_id, :customer_phone, :customer_name, :created_at, :status, :courier, :awb, :pincode, :items, :total)""",
                    [
                        {**row, "total": int(row["total"])}
                        for row in reader
                    ],
                )

            with open(tickets_csv, encoding="utf-8") as f:
                reader = csv.DictReader(f)
                conn.executemany(
                    """INSERT INTO tickets
                       (ticket_id, customer_phone, created_at, channel, message, status)
                       VALUES (:ticket_id, :customer_phone, :created_at, :channel, :message, :status)""",
                    list(reader),
                )
        conn.commit()
    finally:
        conn.close()


def _is_delayed_shipment(order: dict, now: datetime) -> bool:
    """Return True when an order is still 'shipped' more than 7 days after created_at."""
    if order["status"] != "shipped":
        return False
    created_dt = datetime.fromisoformat(order["created_at"])
    return (now - created_dt) > timedelta(days=7)


def _enrich_order(row: sqlite3.Row, open_ticket_counts: dict[str, int], now: datetime) -> dict:
    order = dict(row)
    created_dt = datetime.fromisoformat(order["created_at"])
    age_days = max(0, (now - created_dt).days)
    order["age_days"] = age_days
    order["flag_shipped_over_7d"] = _is_delayed_shipment(order, now)
    order["open_ticket_count"] = open_ticket_counts.get(order["customer_phone"], 0)
    order["flag_multi_open_tickets"] = order["open_ticket_count"] > 1
    return order


def _get_open_ticket_counts(conn: sqlite3.Connection) -> dict[str, int]:
    rows = conn.execute(
        "SELECT customer_phone, COUNT(*) AS cnt FROM tickets WHERE status = 'open' GROUP BY customer_phone"
    ).fetchall()
    return {r["customer_phone"]: r["cnt"] for r in rows}


def search_customer_orders(
    query: str,
    db_path: Path = DEFAULT_DB_PATH,
    now: datetime | None = None,
) -> dict:
    """Look up by phone number, order ID, or AWB and return all of that customer's orders, newest first."""
    q = query.strip()
    if not q:
        return {"query": q, "matched_phone": None, "orders": [], "open_ticket_count": 0}

    ref_now = now or datetime.now()
    conn = get_connection(db_path)
    try:
        open_counts = _get_open_ticket_counts(conn)

        # Resolve customer_phone whether query is an order_id, AWB, or phone number.
        q_upper = q.upper()
        matched_row = conn.execute(
            """SELECT customer_phone, order_id FROM orders
               WHERE UPPER(order_id) = ? OR UPPER(awb) = ? OR customer_phone = ?
               ORDER BY created_at DESC LIMIT 1""",
            (q_upper, q_upper, q),
        ).fetchone()

        if not matched_row:
            # Support partial phone suffix/prefix match if exact match didn't hit.
            matched_row = conn.execute(
                """SELECT customer_phone, order_id FROM orders
                   WHERE customer_phone LIKE ?
                   ORDER BY created_at DESC LIMIT 1""",
                (f"%{q}%",),
            ).fetchone()

        if not matched_row:
            return {"query": q, "matched_phone": None, "orders": [], "open_ticket_count": 0}

        phone = matched_row["customer_phone"]
        rows = conn.execute(
            "SELECT * FROM orders WHERE customer_phone = ? ORDER BY created_at DESC",
            (phone,),
        ).fetchall()

        orders = [_enrich_order(r, open_counts, ref_now) for r in rows]
        for o in orders:
            o["is_exact_match"] = (
                o["order_id"].upper() == q_upper
                or (o["awb"] and o["awb"].upper() == q_upper)
                or o["customer_phone"] == q
            )

        return {
            "query": q,
            "matched_phone": phone,
            "customer_name": orders[0]["customer_name"] if orders else "",
            "open_ticket_count": open_counts.get(phone, 0),
            "flag_multi_open_tickets": open_counts.get(phone, 0) > 1,
            "orders": orders,
        }
    finally:
        conn.close()


def build_suggested_reply(customer_name: str, latest_order: dict | None, open_ticket_count: int) -> str:
    """Draft a status-specific support reply ready for editing before sending."""
    first_name = (customer_name or "there").split()[0]
    if not latest_order:
        return (
            f"Hi {first_name}, thanks for reaching out to Daily Brew! "
            "Could you please share your order ID (e.g. DB10231) so we can check your shipment right away?"
        )

    oid = latest_order["order_id"]
    items = latest_order["items"]
    status = latest_order["status"]
    courier = latest_order.get("courier") or "our courier partner"
    awb = latest_order.get("awb")

    if status == "packed":
        reply = (
            f"Hi {first_name}, thank you for your patience! Your order {oid} ({items}) is packed and "
            "scheduled for dispatch within 1-2 business days. We'll send your tracking link as soon as it's picked up."
        )
    elif status == "shipped":
        if latest_order.get("flag_shipped_over_7d"):
            reply = (
                f"Hi {first_name}, we're really sorry for the delay on order {oid} ({items}). "
                f"It shipped via {courier} (AWB: {awb}) over 7 days ago and hasn't been delivered yet. "
                "We've escalated this with the courier on priority and will update you within 24 hours—or let us know if you prefer a free replacement."
            )
        else:
            reply = (
                f"Hi {first_name}, your order {oid} ({items}) is on the way via {courier} "
                f"(AWB: {awb}). Delivery typically takes 3-7 business days depending on your pin code."
            )
    elif status == "delivered":
        reply = (
            f"Hi {first_name}, our records show order {oid} ({items}) was delivered via {courier} "
            f"(AWB: {awb}). If you haven't received the parcel, please let us know right away so we can investigate with the courier."
        )
    elif status == "returned":
        reply = (
            f"Hi {first_name}, your order {oid} ({items}) was marked as returned in transit "
            f"({courier}, AWB: {awb}). Would you like us to process a full refund (5-7 business days) or reship a fresh pack?"
        )
    else:
        reply = f"Hi {first_name}, we are checking the status of your order {oid} ({items}) and will get right back to you."

    if open_ticket_count > 1:
        reply += " (Note: we saw your earlier message too and are handling all your open requests together.)"
    return reply


def get_open_tickets(db_path: Path = DEFAULT_DB_PATH, now: datetime | None = None) -> list[dict]:
    """Return all open tickets paired with the customer's latest order, flags, and suggested reply."""
    ref_now = now or datetime.now()
    conn = get_connection(db_path)
    try:
        open_counts = _get_open_ticket_counts(conn)
        tickets = conn.execute(
            "SELECT * FROM tickets WHERE status = 'open' ORDER BY created_at DESC"
        ).fetchall()

        results = []
        for t in tickets:
            t_dict = dict(t)
            latest_row = conn.execute(
                "SELECT * FROM orders WHERE customer_phone = ? ORDER BY created_at DESC LIMIT 1",
                (t_dict["customer_phone"],),
            ).fetchone()
            latest_order = _enrich_order(latest_row, open_counts, ref_now) if latest_row else None
            customer_name = latest_order["customer_name"] if latest_order else "Customer"
            cnt = open_counts.get(t_dict["customer_phone"], 1)

            t_dict["customer_name"] = customer_name
            t_dict["open_ticket_count"] = cnt
            t_dict["flag_multi_open_tickets"] = cnt > 1
            t_dict["latest_order"] = latest_order
            t_dict["flag_shipped_over_7d"] = bool(latest_order and latest_order["flag_shipped_over_7d"])
            t_dict["suggested_reply"] = build_suggested_reply(customer_name, latest_order, cnt)
            results.append(t_dict)
        return results
    finally:
        conn.close()


def get_flagged_orders(db_path: Path = DEFAULT_DB_PATH, now: datetime | None = None) -> list[dict]:
    """Return all orders shipped more than 7 days ago and still not delivered."""
    ref_now = now or datetime.now()
    cutoff_iso = (ref_now - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S")
    conn = get_connection(db_path)
    try:
        open_counts = _get_open_ticket_counts(conn)
        rows = conn.execute(
            "SELECT * FROM orders WHERE status = 'shipped' AND created_at < ? ORDER BY created_at ASC",
            (cutoff_iso,),
        ).fetchall()
        return [_enrich_order(r, open_counts, ref_now) for r in rows]
    finally:
        conn.close()


def send_ticket_reply(
    ticket_id: str,
    reply_text: str,
    resolve: bool = True,
    db_path: Path = DEFAULT_DB_PATH,
) -> dict:
    """Save a support reply in SQLite and optionally close the ticket."""
    cleaned = reply_text.strip()
    if not cleaned:
        raise ValueError("Reply text cannot be empty.")

    sent_at = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    conn = get_connection(db_path)
    try:
        exists = conn.execute("SELECT ticket_id FROM tickets WHERE ticket_id = ?", (ticket_id,)).fetchone()
        if not exists:
            raise KeyError(f"Ticket {ticket_id} not found.")
        conn.execute(
            "INSERT INTO ticket_replies (ticket_id, reply_text, sent_at) VALUES (?, ?, ?)",
            (ticket_id, cleaned, sent_at),
        )
        if resolve:
            conn.execute("UPDATE tickets SET status = 'closed' WHERE ticket_id = ?", (ticket_id,))
        conn.commit()
        return {"ticket_id": ticket_id, "sent_at": sent_at, "resolved": resolve}
    finally:
        conn.close()


def get_dashboard_stats(db_path: Path = DEFAULT_DB_PATH, now: datetime | None = None) -> dict:
    """Return summary KPIs for the support dashboard."""
    ref_now = now or datetime.now()
    cutoff_iso = (ref_now - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S")
    conn = get_connection(db_path)
    try:
        total_orders = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        open_tickets = conn.execute("SELECT COUNT(*) FROM tickets WHERE status = 'open'").fetchone()[0]
        delayed_orders = conn.execute(
            "SELECT COUNT(*) FROM orders WHERE status = 'shipped' AND created_at < ?",
            (cutoff_iso,),
        ).fetchone()[0]
        multi_ticket_customers = conn.execute(
            "SELECT COUNT(*) FROM (SELECT customer_phone FROM tickets WHERE status = 'open' GROUP BY customer_phone HAVING COUNT(*) > 1)"
        ).fetchone()[0]
        return {
            "total_orders": total_orders,
            "open_tickets": open_tickets,
            "delayed_orders": delayed_orders,
            "multi_ticket_customers": multi_ticket_customers,
        }
    finally:
        conn.close()
