"""Keyword suggestions only; the person registering the case has the final say."""
import re
import config as c

KEYWORDS = {
    c.SUBSCRIPTION: ("cancel", "subscription", "unsubscribe", "recurring"),
    c.DUPLICATE: ("twice", "duplicate", "double charge", "two charges", "charged two times", "charged double"),
    c.NOT_RECEIVED: ("not received", "never received", "didn't receive", "did not receive",
                     "never arrived", "not delivered", "didn't arrive", "missing delivery", "never got"),
    c.WRONG_AMOUNT: ("wrong amount", "incorrect amount", "overcharg", "charged more",
                     "different amount", "wrong price"),
    c.UNAUTHORIZED: ("unauthor", "not me", "not mine", "fraud", "don't recognise",
                     "don't recognize", "didn't make", "did not make", "unknown charge",
                     "didn't author", "did not author", "not author", "do not recognize",
                     "do not recognise", "stolen"),
}


def detect_type(text):
    text = text.lower().replace("’", "'")
    for kind, words in KEYWORDS.items():
        if any(word in text for word in words):
            return kind
    return None


def missing_details(text, tx):
    """Look for statement values, not arbitrary numbers in the complaint."""
    clean = text.replace(",", "")
    missing = []
    if not re.search(rf"(?<![\d.]){tx['amount']}(?:\.00)?(?!\d|\.\d)", clean):
        missing.append("amount")
    if tx["occurred"][:10] not in text:
        missing.append("date")
    if tx["merchant"].casefold() not in text.casefold():
        missing.append("merchant")
    return missing
