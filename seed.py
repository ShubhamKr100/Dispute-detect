"""Create a small fictional statement and route the sample complaints."""
from datetime import datetime, timedelta
from contextlib import closing

import config as c
import db


def seed(conn):
    db.setup(conn)
    with db.write_transaction(conn):
        # Settings are initialized by setup even on a fresh database.
        if conn.execute("""
            SELECT 1 FROM customers UNION ALL SELECT 1 FROM transactions
            UNION ALL SELECT 1 FROM cases UNION ALL SELECT 1 FROM refunds
            UNION ALL SELECT 1 FROM history LIMIT 1
        """).fetchone():
            return False
        _populate(conn)
        return True


def _populate(conn):
    now = datetime.now().replace(microsecond=0)
    customers = [
        (1, "Anya Sen", "1842"), (2, "Ravi Kale", "5320"),
        (3, "Tara Jain", "9061"), (4, "Neel Bose", "3147"),
        (5, "Ira Nair", "6752"), (6, "Dev Roy", "8293"),
        (7, "Zoya Patel", "4276"),
    ]
    rows = []

    def purchase(customer, merchant, amount, days, minutes=0, *, known=True, usual=True,
                 secure="Passed", delivery="Not applicable", receipt=True,
                 contact=False, cancelled=False):
        when = now - timedelta(days=days, minutes=minutes)
        device = "Android phone" if known else "Web browser"
        location = "Pune" if usual else "Kochi"
        rows.append((len(rows) + 1, customer, merchant, amount, when.isoformat(),
                     device, known, location, usual, secure, delivery, receipt, contact, cancelled))

    purchase(1, "Amber Books", 2000, 4, 2)
    purchase(1, "Amber Books", 2000, 4)
    purchase(2, "Pixel Port", 25000, 14, delivery="In transit", contact=True)
    purchase(3, "Urban Threads", 8300, 6)
    purchase(4, "Tune Box", 499, 3, cancelled=True, contact=True)
    purchase(5, "Bloom Home", 4300, 80)
    purchase(5, "Sand Dune", 2900, 60, delivery="Failed")
    purchase(5, "Pepper Lane", 5200, 40)
    purchase(5, "Nova Studio", 58000, 16, known=False, usual=False, secure="Failed")
    purchase(6, "Hill Rail", 1480, 140)
    purchase(7, "Blue Kite", 2000, 2, 2)
    purchase(7, "Blue Kite", 2000, 2)
    purchase(7, "Pocket Tech", 25000, 12, delivery="In transit", receipt=False)
    purchase(7, "Cloud Club", 499, 1, cancelled=True)
    purchase(7, "Mint Fashion", 3600, 3)
    purchase(1, "Lime Market", 850, 5)
    purchase(1, "Terra Sports", 3750, 20, delivery="Confirmed")
    purchase(2, "Tiny Taxi", 375, 1, secure="Unavailable")
    purchase(2, "Beam Optics", 5400, 7, delivery="Failed")
    purchase(3, "Red Brick", 4200, 8, receipt=False)
    purchase(3, "Atlas Trips", 50000, 13, known=False, usual=False, secure="Failed")
    purchase(4, "Spring Cafe", 720, 7)
    purchase(4, "Ocean Sound", 2299, 9, delivery="Confirmed")
    purchase(5, "City Cab", 620, 1)
    purchase(5, "Lotus Shop", 9000, 2, delivery="Confirmed")
    purchase(6, "Flex Fit", 1499, 6, cancelled=True)
    purchase(6, "River Bikes", 52000, 8)
    purchase(6, "Bean Bar", 190, 10)

    conn.executemany("INSERT INTO customers VALUES (?, ?, ?)", customers)
    conn.executemany("INSERT INTO transactions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)

    def sample(tx_id, kind, complaint, days):
        return db.register(conn, tx_id, kind, complaint, now - timedelta(days=days))

    sample(2, c.DUPLICATE, "I was charged twice for one book order.", 2)
    sample(3, c.NOT_RECEIVED, "My phone never arrived.", 4)
    sample(4, c.UNAUTHORIZED, "I did not make this purchase.", 1)
    sample(5, c.SUBSCRIPTION, "I cancelled but was billed again.", 1)
    for tx_id, days in [(6, 72), (7, 52), (8, 32)]:
        case_id = sample(tx_id, c.WRONG_AMOUNT, "The receipt shows a different amount.", days)
        db.review(conn, case_id, 0, c.ANALYSTS[0], "Approve", "Receipt confirms mismatch.",
                  at=now - timedelta(days=days - 1))
    sample(9, c.UNAUTHORIZED, "This charge is not mine.", 9)
    sample(10, c.WRONG_AMOUNT, "I was overcharged for a ticket.", 6)


if __name__ == "__main__":
    with closing(db.connect()) as conn:
        print("Created 28 transactions and 9 cases." if seed(conn) else "Demo already seeded.")
