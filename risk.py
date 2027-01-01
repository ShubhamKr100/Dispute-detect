"""Replace score() with another scorer later, keeping the same return shape."""
import config as c


def score(kind, tx, past):
    signals = []
    if past >= c.PAST_LIMIT:
        signals.append((c.PAST_POINTS, f"{past} past disputes"))
    if kind == c.UNAUTHORIZED:
        if tx["known_device"]:
            signals.append((c.DEVICE_POINTS, "Known device"))
        if tx["usual_location"]:
            signals.append((c.LOCATION_POINTS, "Usual location"))
        if tx["secure"] == "Passed":
            signals.append((c.SECURE_POINTS, "3-D Secure passed"))
    if kind == c.NOT_RECEIVED and tx["delivery"] == "Confirmed":
        signals.append((c.DELIVERY_POINTS, "Delivery confirmed"))

    points = sum(value for value, _ in signals)
    level = "Low"
    if points >= c.HIGH_RISK:
        level = "High"
    elif points >= c.MEDIUM_RISK:
        level = "Medium"
    return points, level, [f"+{value} · {reason}" for value, reason in signals]
