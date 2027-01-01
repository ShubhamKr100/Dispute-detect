"""SQLite storage and the two workflows that modify a case."""
from contextlib import contextmanager
import re
import sqlite3
from datetime import datetime, timedelta

import config as c
import decision
import letters
import risk
import rules


def connect(path=None):
    db = sqlite3.connect(path or c.DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


@contextmanager
def write_transaction(db):
    """Join the seed transaction or own a standalone workflow write."""
    if db.in_transaction:
        yield
        return
    with db:
        db.execute("BEGIN IMMEDIATE")
        yield


def setup(db):
    db.executescript("""
        -- Each fake customer has exactly one card. Only its last four digits are stored.
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, last4 TEXT NOT NULL CHECK(length(last4)=4)
        );
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers,
            merchant TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount > 0),
            occurred TEXT NOT NULL, device TEXT, known_device INTEGER,
            location TEXT, usual_location INTEGER, secure TEXT, delivery TEXT,
            receipt INTEGER, contact INTEGER, cancelled INTEGER
        );
        CREATE TABLE IF NOT EXISTS cases (
            id INTEGER PRIMARY KEY, transaction_id INTEGER NOT NULL UNIQUE REFERENCES transactions,
            kind TEXT NOT NULL, complaint TEXT NOT NULL, created TEXT, deadline TEXT,
            past INTEGER, match_id INTEGER REFERENCES transactions, eligible INTEGER,
            required INTEGER, routing TEXT, action TEXT, first_approval TEXT,
            status TEXT, outcome TEXT, version INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS refunds (
            transaction_id INTEGER PRIMARY KEY REFERENCES transactions,
            case_id INTEGER NOT NULL REFERENCES cases, created TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY, case_id INTEGER REFERENCES cases, created TEXT,
            actor TEXT, event TEXT, reason TEXT, status TEXT, letter TEXT
        );
        CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY, kill_switch INTEGER);
        INSERT OR IGNORE INTO settings VALUES (1, 0);
    """)


def transaction(db, tx_id):
    return db.execute("""
        SELECT t.*, name, last4 FROM transactions t
        JOIN customers ON customers.id=t.customer_id WHERE t.id=?
    """, (tx_id,)).fetchone()


def queue(db):
    return db.execute("""
        SELECT cases.*, merchant, amount, name, last4 FROM cases
        JOIN transactions t ON t.id=cases.transaction_id
        JOIN customers ON customers.id=t.customer_id
        ORDER BY deadline, cases.id
    """).fetchall()


def kill_switch(db):
    return bool(db.execute("SELECT kill_switch FROM settings WHERE id=1").fetchone()[0])


def mask(text):
    # Keep card-like sequences out of free-text notes and complaints.
    return re.sub(r"(?<!\d)(?:\d[ -]?){9,15}(\d{4})(?!\d)", r"XXXX-\1", text.strip())


def check_analyst(actor, reason):
    if actor not in c.ANALYSTS or not reason.strip():
        raise ValueError("Select an analyst and enter a reason.")


def set_switch(db, enabled, actor, reason):
    check_analyst(actor, reason)
    with db:
        db.execute("UPDATE settings SET kill_switch=? WHERE id=1", (enabled,))
        event = "Kill switch on" if enabled else "Kill switch off"
        db.execute("INSERT INTO history (created, actor, event, reason) VALUES (?, ?, ?, ?)",
                   (datetime.now().isoformat(timespec="seconds"), actor, event, mask(reason)))


def log(db, case_id, tx, now, actor, event, reason, status, outcome=None):
    letter = letters.preview(case_id, tx, status, outcome)
    db.execute("""
        INSERT INTO history (case_id, created, actor, event, reason, status, letter)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (case_id, now, actor, event, mask(reason), status, letter))


def refund(db, tx_id, case_id, now):
    # Do not use INSERT OR IGNORE: a second refund must fail and roll back.
    db.execute("INSERT INTO refunds VALUES (?, ?, ?)", (tx_id, case_id, now))


def register(db, tx_id, kind, complaint, at=None):
    if not complaint.strip() or kind not in c.CODES:
        raise ValueError("Enter a complaint and choose a dispute type.")
    at = at or datetime.now()
    now = at.isoformat(timespec="seconds")
    deadline = (at.date() + timedelta(days=c.DEADLINE_DAYS)).isoformat()
    with write_transaction(db):
        tx = transaction(db, tx_id)
        if not tx or not (tx["merchant"].strip() and tx["amount"] and tx["occurred"]):
            raise ValueError("Select a transaction with a merchant, amount and date.")
        if tx["occurred"] > now:
            raise ValueError("The transaction cannot be in the future.")
        past = db.execute("""
            SELECT COUNT(*) FROM cases JOIN transactions t ON cases.transaction_id=t.id
            WHERE t.customer_id=?
        """, (tx["customer_id"],)).fetchone()[0]
        match = rules.duplicate_match(db, tx) if kind == c.DUPLICATE else None
        match_id = match["id"] if match else None
        eligible = rules.eligible(tx, at.date())
        _, level, _ = risk.score(kind, tx, past)
        required, why = decision.decide(kill_switch(db), eligible, tx["amount"], level,
                                        bool(match), rules.low_value(tx, past))
        action = "Refund" if not required or match else "Chargeback"
        cursor = db.execute("""
            INSERT INTO cases (transaction_id, kind, complaint, created, deadline, past,
                               match_id, eligible, required, routing, action, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Registered')
        """, (tx_id, kind, mask(complaint), now, deadline, past, match_id, eligible,
              required, why, action))
        case_id = cursor.lastrowid
        log(db, case_id, tx, now, tx["name"], "Registered", complaint, "Registered")
        if required:
            status, outcome, event = "Review", None, "Routed for review"
        else:
            refund(db, tx_id, case_id, now)
            status, outcome, event = "Closed", "Refund", "Auto-resolved · simulated refund"
        db.execute("UPDATE cases SET status=?, outcome=? WHERE id=?", (status, outcome, case_id))
        log(db, case_id, tx, now, "System", event, why, status, outcome)
        return case_id


def review(db, case_id, version, actor, event, reason, new_action=None, at=None):
    check_analyst(actor, reason)
    now = (at or datetime.now()).isoformat(timespec="seconds")
    with write_transaction(db):
        case = db.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
        if not case or case["status"] == "Closed" or case["version"] != version:
            raise ValueError("This case is closed or has changed. Refresh the case.")
        tx = transaction(db, case["transaction_id"])
        action, required = case["action"], case["required"]
        status, outcome, first = "Review", None, None
        # Changing the proposed action or pausing review invalidates any earlier sign-off.
        if event == "Approve":
            if case["first_approval"] == actor:
                raise ValueError("A different analyst must give the second approval.")
            if required == c.DUAL and not case["first_approval"]:
                first = actor
                event = f"First approval · {action}"
            else:
                status, outcome = "Closed", action
                event = f"Approved · simulated {action.lower()}"
                if action == "Refund":
                    refund(db, tx["id"], case_id, now)
        elif event == "Reject":
            status, outcome = "Closed", "Rejected"
        elif event == "Change action":
            if new_action not in c.ACTIONS or new_action == action:
                raise ValueError("Choose a different action.")
            event = f"Changed {action} to {new_action}"
            action = new_action
        elif event == "Escalate":
            required = c.DUAL
        elif event in ("Waiting for Customer", "Waiting for Merchant"):
            status = event
        elif event != "Resume review":
            raise ValueError("Unknown analyst action.")
        db.execute("""
            UPDATE cases SET status=?, outcome=?, action=?, required=?, first_approval=?,
                             version=version+1 WHERE id=?
        """, (status, outcome, action, required, first, case_id))
        log(db, case_id, tx, now, actor, event, reason, status, outcome)
