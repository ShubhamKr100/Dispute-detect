from datetime import date, datetime, timedelta

import pytest

import config as c
import db
import intake
import risk
import rules


@pytest.mark.parametrize("seconds,match", [
    (-601, False), (-600, True), (0, True), (120, True), (600, True), (601, False),
])
def test_duplicate_window(conn, seconds, match):
    tx = db.transaction(conn, 12)
    when = datetime.fromisoformat(tx["occurred"]) + timedelta(seconds=seconds)
    conn.execute("UPDATE transactions SET occurred=? WHERE id=11", (when.isoformat(),))
    assert bool(rules.duplicate_match(conn, tx)) == match


@pytest.mark.parametrize("field,value", [("customer_id", 5), ("merchant", "Other"), ("amount", 1999)])
def test_duplicate_requires_same_card_merchant_amount(conn, field, value):
    conn.execute(f"UPDATE transactions SET {field}=? WHERE id=11", (value,))
    assert rules.duplicate_match(conn, db.transaction(conn, 12)) is None


def test_either_refunded_or_no_other_charge(conn):
    for tx_id in (1, 2, 3):
        assert rules.duplicate_match(conn, db.transaction(conn, tx_id)) is None


def test_filing_and_low_value_boundaries():
    today = date.today()
    for days in (120, 121):
        tx = {"occurred": (today - timedelta(days=days)).isoformat()}
        assert rules.eligible(tx, today) == (days == 120)
    assert rules.low_value({"amount": 2000}, 2)
    assert not rules.low_value({"amount": 2001}, 2)
    assert not rules.low_value({"amount": 2000}, 3)


@pytest.mark.parametrize("kind,tx_id,past,points,level", [
    (c.UNAUTHORIZED, 4, 0, 70, "High"),
    (c.UNAUTHORIZED, 9, 3, 30, "Medium"),
    (c.NOT_RECEIVED, 17, 0, 40, "Medium"),
    (c.NOT_RECEIVED, 17, 3, 70, "High"),
    (c.SUBSCRIPTION, 5, 0, 0, "Low"),
])
def test_risk(conn, kind, tx_id, past, points, level):
    result = risk.score(kind, db.transaction(conn, tx_id), past)
    assert result[:2] == (points, level)
    assert bool(result[2]) == bool(points)


def test_win_chance(conn):
    for tx_id, expected in [(13, "Low"), (3, "Medium"), (5, "High")]:
        kind = c.SUBSCRIPTION if tx_id == 5 else c.NOT_RECEIVED
        assert rules.win_chance(rules.checklist(kind, db.transaction(conn, tx_id), None)) == expected


def test_complaint_matching(conn):
    for kind in c.CODES:
        assert intake.detect_type(kind) == kind
    tx = db.transaction(conn, 12)
    assert intake.missing_details("I paid twice", tx) == ["amount", "date", "merchant"]
    assert not intake.missing_details(f"Blue Kite ₹2,000 on {tx['occurred'][:10]}", tx)
    assert db.mask("My card is 4111 2222 3333 4444") == "My card is XXXX-4444"
