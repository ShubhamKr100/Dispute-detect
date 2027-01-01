"""Demo values only. These are not bank or card-network policies."""
from pathlib import Path

DB_PATH = Path(__file__).with_name("disputes.sqlite3")
ELIGIBILITY_DAYS = 120
DEADLINE_DAYS = 7
NEAR_DAYS = 2
DUPLICATE_MINUTES = 10
LOW_VALUE = 2_000
DUAL_LIMIT = 50_000
PAST_LIMIT = 3
SINGLE, DUAL = 1, 2

MEDIUM_RISK = 30
HIGH_RISK = 60
PAST_POINTS = 30
DEVICE_POINTS = 30
LOCATION_POINTS = 20
SECURE_POINTS = 20
DELIVERY_POINTS = 40
WIN_HIGH = 1.0
WIN_MEDIUM = 0.5

UNAUTHORIZED = "Unauthorized transaction"
NOT_RECEIVED = "Item not received"
DUPLICATE = "Charged twice"
WRONG_AMOUNT = "Wrong amount"
SUBSCRIPTION = "Cancelled subscription still billed"
CODES = {
    UNAUTHORIZED: "DEMO-01",
    NOT_RECEIVED: "DEMO-02",
    DUPLICATE: "DEMO-03",
    WRONG_AMOUNT: "DEMO-04",
    SUBSCRIPTION: "DEMO-05",
}
STATUSES = ["Registered", "Waiting for Customer", "Review", "Waiting for Merchant", "Closed"]
ANALYSTS = ["Asha Rao", "Kabir Shah", "Mira Das"]
ACTIONS = ["Refund", "Chargeback"]
