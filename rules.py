from datetime import date, datetime, timedelta
import config as c


def eligible(tx, today):
    age = today - date.fromisoformat(tx["occurred"][:10])
    return 0 <= age.days <= c.ELIGIBILITY_DAYS


def low_value(tx, past):
    return tx["amount"] <= c.LOW_VALUE and past < c.PAST_LIMIT


def duplicate_match(db, tx):
    """Return an unrefunded matching charge, excluding the charge itself."""
    window = timedelta(minutes=c.DUPLICATE_MINUTES)
    when = datetime.fromisoformat(tx["occurred"])
    return db.execute("""
        SELECT id FROM transactions
        WHERE id != ? AND customer_id = ? AND merchant = ? AND amount = ?
          AND occurred BETWEEN ? AND ?
          AND NOT EXISTS (SELECT 1 FROM refunds WHERE transaction_id IN (?, transactions.id))
        ORDER BY id LIMIT 1
    """, (tx["id"], tx["customer_id"], tx["merchant"], tx["amount"],
          (when - window).isoformat(), (when + window).isoformat(), tx["id"])).fetchone()


def checklist(kind, tx, duplicate):
    proof = {"Transaction record": True}
    if kind == c.UNAUTHORIZED:
        proof["Device record"] = bool(tx["device"])
        proof["Location record"] = bool(tx["location"])
        proof["3-D Secure result"] = tx["secure"] != "Unavailable"
    elif kind == c.NOT_RECEIVED:
        proof["Order receipt"] = bool(tx["receipt"])
        proof["Delivery record"] = tx["delivery"] in ("Confirmed", "Failed")
        proof["Merchant correspondence"] = bool(tx["contact"])
    elif kind == c.DUPLICATE:
        proof["Second matching charge, neither refunded"] = bool(duplicate)
        proof["Purchase receipt"] = bool(tx["receipt"])
    elif kind == c.WRONG_AMOUNT:
        proof["Receipt showing agreed amount"] = bool(tx["receipt"])
        proof["Merchant correspondence"] = bool(tx["contact"])
    elif kind == c.SUBSCRIPTION:
        proof["Cancellation confirmation"] = bool(tx["cancelled"])
        proof["Merchant correspondence"] = bool(tx["contact"])
    return proof


def win_chance(proof):
    fraction = sum(proof.values()) / len(proof)
    if fraction >= c.WIN_HIGH:
        return "High"
    if fraction >= c.WIN_MEDIUM:
        return "Medium"
    return "Low"
