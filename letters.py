"""No sending or external integrations."""
MESSAGES = {
    "Registered": "We have registered your dispute.",
    "Review": "An analyst is reviewing your dispute.",
    "Waiting for Customer": "Please provide the missing supporting documents for your claim.",
    "Waiting for Merchant": "We have requested information from the merchant.",
    "Refund": "We have approved a simulated refund and closed your case.",
    "Chargeback": "We have submitted a simulated chargeback and closed this internal case. "
                  "This does not guarantee recovery.",
    "Rejected": "After analyst review, your claim was declined and your case is closed.",
}


def preview(case_id, tx, status, outcome=None):
    message = MESSAGES[outcome or status]
    return (f"Dear {tx['name']},\n\n"
            f"Case CD-{case_id:03} · {tx['merchant']} · ₹{tx['amount']:,} · "
            f"XXXX-{tx['last4']}\n\n{message}\n\nCard Dispute Team · Demo")
