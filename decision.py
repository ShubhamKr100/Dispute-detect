"""Return the required analyst count (zero means auto-resolve) and why."""
import config as c


def decide(kill_switch, eligible, amount, risk, duplicate, low_value):
    if kill_switch:
        return c.SINGLE, "Kill switch on: manual review required."
    if not eligible:
        return c.SINGLE, f"Outside the {c.ELIGIBILITY_DAYS}-day filing window."
    if amount > c.DUAL_LIMIT:
        return c.DUAL, f"Above ₹{c.DUAL_LIMIT:,}: independent approvals required."
    if risk == "High":
        return c.DUAL, "High risk: independent approvals required."
    if duplicate:
        return 0, "Confirmed duplicate with no previous refund."
    if low_value and risk == "Low":
        return 0, "Low value, limited dispute history and Low risk."
    return c.SINGLE, "Standard analyst review."
