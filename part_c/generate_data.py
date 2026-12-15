"""Generate realistic ~1,000-row orders.csv and tickets.csv starting from the sample rows."""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

STARTER_ORDERS = [
    ["DB10231", "9876500011", "Asha R", "2026-11-20T10:12:00", "shipped", "Delhivery", "DL883201", "560034", "Cold Brew 6-pack x1", "540"],
    ["DB10232", "9876500022", "Rohit K", "2026-11-21T14:40:00", "delivered", "BlueDart", "BD772110", "400050", "Beans 250g x2", "798"],
    ["DB10233", "9876500011", "Asha R", "2026-11-25T09:05:00", "packed", "", "", "560034", "Instant Coffee x3", "747"],
    ["DB10234", "9876500033", "Meera S", "2026-11-18T18:22:00", "returned", "Delhivery", "DL883355", "110017", "Cold Brew 6-pack x1", "540"],
]

STARTER_TICKETS = [
    ["T501", "9876500011", "2026-11-26T11:00:00", "whatsapp", "where is my order??", "open"],
    ["T502", "9876500033", "2026-11-26T12:30:00", "email", "I never got my coffee, refund please", "open"],
]

FIRST_NAMES = [
    "Aarav", "Ananya", "Vikram", "Priya", "Karan", "Neha", "Siddharth", "Divya",
    "Arjun", "Kavya", "Rohan", "Sneha", "Nikhil", "Pooja", "Aditya", "Shruti",
    "Manish", "Tanvi", "Rahul", "Ishita", "Varun", "Riya", "Deepak", "Nandini",
]
LAST_INITIALS = list("ABCDEFGHJKLMNPRSTV")

PINCODES = [
    "560034", "560001", "400050", "400001", "110017", "110001", "500081",
    "600020", "411001", "700019", "380015", "302001", "226001", "682016",
]

CATALOG = [
    ("Cold Brew 6-pack x1", 540),
    ("Cold Brew 6-pack x2", 1080),
    ("Hazelnut Cold Brew 6-pack x1", 599),
    ("Beans 250g x1", 399),
    ("Beans 250g x2", 798),
    ("Instant Coffee x1", 249),
    ("Instant Coffee x2", 498),
    ("Instant Coffee x3", 747),
    ("Cold Brew 6-pack x1 + Instant Coffee x1", 789),
]

COURIERS = [("Delhivery", "DL"), ("BlueDart", "BD"), ("Xpressbees", "XB")]

TICKET_MESSAGES = [
    ("whatsapp", "where is my order?? it's been days"),
    ("email", "Order not delivered yet, please share tracking update."),
    ("whatsapp", "Hi, can you check my AWB status? Still waiting."),
    ("instagram", "My cold brew hasn't arrived, when will it come?"),
    ("email", "Package says shipped last week but no update after that."),
    ("whatsapp", "Need help with my order delivery date"),
    ("email", "Please cancel or tell me where my shipment is."),
    ("whatsapp", "refund status? my parcel went back to origin"),
]


def generate_dataset(total_orders: int = 1000, seed: int = 42) -> tuple[int, int]:
    """Generate orders.csv and tickets.csv deterministically."""
    rng = random.Random(seed)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Build a pool of ~420 customers so repeat customers (multiple orders) occur naturally.
    customers = [
        ("9876500011", "Asha R", "560034"),
        ("9876500022", "Rohit K", "400050"),
        ("9876500033", "Meera S", "110017"),
    ]
    used_phones = {c[0] for c in customers}
    while len(customers) < 420:
        phone = f"9{rng.randint(100000000, 999999999)}"
        if phone in used_phones:
            continue
        used_phones.add(phone)
        name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_INITIALS)}"
        customers.append((phone, name, rng.choice(PINCODES)))

    orders = list(STARTER_ORDERS)
    anchor_now = datetime(2026, 12, 15, 18, 0, 0)
    used_awbs = {row[6] for row in orders if row[6]}

    for idx in range(len(STARTER_ORDERS), total_orders):
        order_id = f"DB{10231 + idx}"
        phone, name, pincode = rng.choice(customers)
        days_ago = rng.randint(0, 28)
        seconds_offset = rng.randint(0, 12 * 3600)
        created_dt = anchor_now - timedelta(days=days_ago, seconds=seconds_offset)
        created_at = created_dt.strftime("%Y-%m-%dT%H:%M:%S")

        # Keep status distribution realistic while ensuring both old delayed shipments and fresh ones exist.
        if days_ago <= 1:
            status = rng.choices(["packed", "shipped"], weights=[0.7, 0.3])[0]
        elif days_ago <= 6:
            status = rng.choices(["packed", "shipped", "delivered"], weights=[0.15, 0.55, 0.30])[0]
        else:
            status = rng.choices(["delivered", "shipped", "returned", "packed"], weights=[0.74, 0.14, 0.09, 0.03])[0]

        if status == "packed":
            courier, awb = "", ""
        else:
            courier, prefix = rng.choice(COURIERS)
            while True:
                candidate = f"{prefix}{rng.randint(100000, 999999)}"
                if candidate not in used_awbs:
                    used_awbs.add(candidate)
                    awb = candidate
                    break

        items, total = rng.choice(CATALOG)
        orders.append([
            order_id,
            phone,
            name,
            created_at,
            status,
            courier,
            awb,
            pincode,
            items,
            str(total),
        ])

    orders_path = DATA_DIR / "orders.csv"
    with open(orders_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "order_id", "customer_phone", "customer_name", "created_at",
            "status", "courier", "awb", "pincode", "items", "total",
        ])
        writer.writerows(orders)

    # Generate tickets: preserve T501, T502, plus realistic open & closed tickets,
    # including several customers with >1 open ticket.
    tickets = list(STARTER_TICKETS)
    # Give Asha R (9876500011) a second open ticket so multi-open-ticket flag triggers immediately.
    tickets.append([
        "T503",
        "9876500011",
        "2026-12-12T10:15:00",
        "email",
        "Following up again on my cold brew order DB10231 — still no delivery!",
        "open",
    ])

    # Pick customers who have orders in the dataset for realistic ticket matching.
    order_phones = list({row[1] for row in orders})
    rng.shuffle(order_phones)
    multi_ticket_phones = order_phones[:5]

    ticket_num = 504
    for phone in multi_ticket_phones:
        for _ in range(2):
            dt = anchor_now - timedelta(days=rng.randint(0, 5), hours=rng.randint(1, 10))
            channel, msg = rng.choice(TICKET_MESSAGES)
            tickets.append([
                f"T{ticket_num}",
                phone,
                dt.strftime("%Y-%m-%dT%H:%M:%S"),
                channel,
                msg,
                "open",
            ])
            ticket_num += 1

    # Add remaining single open and closed tickets.
    for phone in order_phones[5:35]:
        dt = anchor_now - timedelta(days=rng.randint(0, 14), hours=rng.randint(1, 12))
        channel, msg = rng.choice(TICKET_MESSAGES)
        t_status = "open" if ticket_num < 528 else "closed"
        tickets.append([
            f"T{ticket_num}",
            phone,
            dt.strftime("%Y-%m-%dT%H:%M:%S"),
            channel,
            msg,
            t_status,
        ])
        ticket_num += 1

    tickets_path = DATA_DIR / "tickets.csv"
    with open(tickets_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["ticket_id", "customer_phone", "created_at", "channel", "message", "status"])
        writer.writerows(tickets)

    return len(orders), len(tickets)


if __name__ == "__main__":
    n_orders, n_tickets = generate_dataset()
    print(f"Generated {n_orders} orders and {n_tickets} tickets in {DATA_DIR}")
