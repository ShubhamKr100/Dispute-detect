import pytest

import config as c
from decision import decide


@pytest.mark.parametrize("switch,eligible,amount,risk,duplicate,low_value,expected,why", [
    (True, False, 60000, "High", True, False, 1, "Kill switch"),
    (True, True, 499, "Low", False, True, 1, "Kill switch"),
    (False, False, 60000, "High", True, False, 1, "Outside"),
    (False, False, 499, "Low", False, True, 1, "Outside"),
    (False, True, 50001, "Low", True, False, 2, "Above"),
    (False, True, 2000, "High", True, True, 2, "High risk"),
    (False, True, 50000, "Medium", True, False, 0, "Confirmed"),
    (False, True, 2000, "Low", True, True, 0, "Confirmed"),
    (False, True, 2000, "Low", False, True, 0, "Low value"),
    (False, True, 2000, "Medium", False, True, 1, "Standard"),
    (False, True, 50000, "Low", False, False, 1, "Standard"),
])
def test_order(switch, eligible, amount, risk, duplicate, low_value, expected, why):
    count, reason = decide(switch, eligible, amount, risk, duplicate, low_value)
    assert count == expected
    assert reason.startswith(why)


def test_seed_routes(conn):
    rows = conn.execute("SELECT * FROM cases ORDER BY id").fetchall()
    assert conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 28
    assert [r["required"] for r in rows[:4]] == [0, 1, 2, 0]
    assert [r["kind"] for r in rows[:4]] == [c.DUPLICATE, c.NOT_RECEIVED, c.UNAUTHORIZED, c.SUBSCRIPTION]
    assert rows[0]["match_id"] == 1
    assert rows[3]["past"] == 0
    assert rows[0]["outcome"] == rows[3]["outcome"] == "Refund"
    assert rows[8]["eligible"] == 0 and rows[8]["status"] == "Review"
