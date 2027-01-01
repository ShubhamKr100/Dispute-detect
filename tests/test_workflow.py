import sqlite3
from datetime import date, timedelta

import pytest

import config as c
import db


def test_database_blocks_second_refund(conn):
    with pytest.raises(sqlite3.IntegrityError, match="refunds.transaction_id"):
        conn.execute("INSERT INTO refunds VALUES (2, 1, CURRENT_TIMESTAMP)")
    assert conn.execute("SELECT COUNT(*) FROM refunds WHERE transaction_id=2").fetchone()[0] == 1


def test_two_distinct_approvals_and_audit(conn):
    one, two = c.ANALYSTS[:2]
    db.review(conn, 3, 0, one, "Change action", "Customer needs credit", "Refund")
    db.review(conn, 3, 1, one, "Approve", "Checked statement")
    with pytest.raises(ValueError, match="different analyst"):
        db.review(conn, 3, 2, one, "Approve", "Again")
    assert not conn.execute("SELECT 1 FROM refunds WHERE transaction_id=4").fetchone()
    db.review(conn, 3, 2, two, "Approve", "Independent check")
    assert conn.execute("SELECT COUNT(*) FROM refunds WHERE transaction_id=4").fetchone()[0] == 1
    events = conn.execute("SELECT * FROM history WHERE case_id=3 ORDER BY id").fetchall()
    assert [e["status"] for e in events] == ["Registered", "Review", "Review", "Review", "Closed"]
    assert [e["actor"] for e in events[-2:]] == [one, two]
    assert all(e["letter"] and e["reason"] and e["created"] for e in events)
    with pytest.raises(ValueError, match="closed"):
        db.review(conn, 3, 3, two, "Approve", "Again")


def test_change_clears_approval_and_stale_edits_fail(conn):
    one, two = c.ANALYSTS[:2]
    db.review(conn, 3, 0, one, "Approve", "Checked")
    with pytest.raises(ValueError, match="changed"):
        db.review(conn, 3, 0, two, "Approve", "Old screen")
    db.review(conn, 3, 1, two, "Change action", "New evidence", "Refund")
    db.review(conn, 3, 2, two, "Approve", "Checked refund")
    assert conn.execute("SELECT status FROM cases WHERE id=3").fetchone()[0] == "Review"


def test_switch_waiting_escalation_and_reason(conn):
    actor = c.ANALYSTS[0]
    db.set_switch(conn, True, actor, "Demo stop")
    number = db.register(conn, 14, c.SUBSCRIPTION, "Subscription cancelled")
    case = conn.execute("SELECT * FROM cases WHERE id=?", (number,)).fetchone()
    assert case["required"] == 1
    assert date.fromisoformat(case["deadline"]) == date.fromisoformat(case["created"][:10]) + timedelta(days=7)
    with pytest.raises(ValueError, match="reason"):
        db.review(conn, number, 0, actor, "Reject", "  ")
    for version, event in enumerate(["Waiting for Customer", "Waiting for Merchant", "Escalate"]):
        db.review(conn, number, version, actor, event, "Checking documents")
    assert conn.execute("SELECT required FROM cases WHERE id=?", (number,)).fetchone()[0] == 2
    db.review(conn, number, 3, actor, "Reject", "Customer withdrew the dispute")
    assert conn.execute("SELECT outcome FROM cases WHERE id=?", (number,)).fetchone()[0] == "Rejected"
