"""Run with: python -m streamlit run app.py"""
from contextlib import closing
from datetime import date
import sqlite3

import streamlit as st

import config as c
import db
import intake
import risk
import rules
import seed


st.set_page_config(page_title="Card Dispute Helper", page_icon=":material/credit_card:", layout="wide")
PAGES = ["New Complaint", "Case Queue", "Case Detail", "Dashboard"]


def case_number(number):
    return f"CD-{number:03}"


def open_case(number):
    st.session_state["next_case"] = number
    st.rerun()


def route_label(case):
    return ["Auto-resolve", "1 analyst", "2 analysts"][case["required"]]


def due(case):
    if case["status"] == "Closed":
        return "Closed"
    days = (date.fromisoformat(case["deadline"]) - date.today()).days
    if days < 0:
        return "Overdue"
    if days <= c.NEAR_DAYS:
        return "Near deadline"
    return "On track"


def confirm_details(text, tx):
    missing = intake.missing_details(text, tx)
    st.write(f"**{tx['merchant']}**  ·  ₹{tx['amount']:,}  ·  {tx['occurred'][:10]}")
    if not missing:
        return True
    st.caption("Enter the missing details or copy them from the selected statement entry.")
    key = str(tx["id"])
    if st.checkbox("Use statement details for: " + ", ".join(missing), key="copy-" + key):
        return True
    values = {}
    if "amount" in missing:
        values["amount"] = st.number_input("Amount (₹)", min_value=1, value=None, key="amount-" + key)
    if "date" in missing:
        values["date"] = st.date_input("Transaction date", value=None, key="date-" + key)
    if "merchant" in missing:
        values["merchant"] = st.text_input("Merchant", key="merchant-" + key).strip().casefold()
    expected = {"amount": tx["amount"], "date": date.fromisoformat(tx["occurred"][:10]),
                "merchant": tx["merchant"].casefold()}
    if any(value and value != expected[field] for field, value in values.items()):
        st.warning("The details don't match. Check the selected charge or correct the fields.")
        return False
    return all(values.values())


def new_complaint(conn):
    st.caption("Use fictional details only. Choose a statement entry before registering the dispute.")
    customers = conn.execute("SELECT * FROM customers ORDER BY name").fetchall()
    labels = {r["id"]: f"{r['name']}   ·   XXXX-{r['last4']}" for r in customers}
    left, right = st.columns(2, gap="medium")
    with left, st.container(border=True):
        st.subheader("1 · Complaint")
        customer = st.selectbox("Customer and card", labels.keys(), format_func=labels.get)
        text = st.text_area("What happened?", height=140, key=f"text-{customer}",
                            placeholder="For example: I was charged twice for one order.")
        suggestion = intake.detect_type(text)
        kinds = list(c.CODES)
        kind = st.selectbox("Dispute type", kinds, index=kinds.index(suggestion) if suggestion else None,
                            placeholder="Select a type", key=f"kind-{customer}-{suggestion}")
        if suggestion:
            st.caption(f"Keyword suggestion: {suggestion}. Change it above if needed.")
        else:
            st.caption("No keyword match yet. You can select the type manually.")
    with right, st.container(border=True):
        st.subheader("2 · Match a transaction")
        rows = conn.execute("""
            SELECT * FROM transactions WHERE customer_id=?
            AND id NOT IN (SELECT transaction_id FROM cases) ORDER BY occurred DESC
        """, (customer,)).fetchall()
        if not rows:
            st.info("All transactions on this card already have cases.")
            return
        options = {r["id"]: f"{r['merchant']} · ₹{r['amount']:,} · {r['occurred'][:16].replace('T', ' ')}"
                   for r in rows}
        tx_id = st.selectbox("Statement entries without a case", options.keys(), index=None,
                             format_func=options.get, key=f"tx-{customer}", placeholder="Choose a charge")
        if not tx_id:
            st.info("Select a charge to check the amount, date and merchant.")
            return
        tx = db.transaction(conn, tx_id)
        confirmed = confirm_details(text, tx)
        if st.button("Register case", type="primary", disabled=not (text.strip() and kind and confirmed)):
            try:
                number = db.register(conn, tx_id, kind, text)
            except (sqlite3.IntegrityError, ValueError) as error:
                st.error(f"Could not register this charge. Refresh and check the statement. {error}")
            else:
                st.session_state["notice"] = f"{case_number(number)} registered."
                open_case(number)


def case_queue(cases):
    a, b, d = st.columns(3)
    status = a.selectbox("Status", ["All", "Pending"] + c.STATUSES)
    kind = b.selectbox("Dispute type", ["All"] + list(c.CODES))
    timing = d.selectbox("Deadline", ["All", "Overdue", "Near deadline", "On track"])
    rows = [row for row in cases
            if (status in ("All", row["status"]) or (status == "Pending" and row["status"] != "Closed"))
            and kind in ("All", row["kind"]) and timing in ("All", due(row))]
    st.caption(f"{len(rows)} cases · Earliest internal deadline first. Select a case number to open it.")
    widths = [1.1, 2.2, 2, 1.6, 1.5]
    for col, title in zip(st.columns(widths), ["Case", "Customer / merchant", "Dispute", "Status", "Deadline"]):
        col.markdown(f"**{title}**")
    for row in rows:
        with st.container(border=True):
            a, b, d, e, f = st.columns(widths, vertical_alignment="center")
            if a.button(case_number(row["id"])):
                open_case(row["id"])
            b.write(row["name"])
            b.caption(f"{row['merchant']} · ₹{row['amount']:,}")
            d.write(row["kind"])
            e.write(row["status"])
            e.caption(row["outcome"] or route_label(row))
            f.write(row["deadline"])
            if due(row) == "Overdue":
                f.error("Overdue")
            elif due(row) == "Near deadline":
                f.warning("Near deadline")
            else:
                f.caption(due(row))


def evidence(conn, case, tx, proof):
    st.subheader("Transaction evidence")
    st.write(f"**{tx['merchant']}** · ₹{tx['amount']:,} · XXXX-{tx['last4']}")
    st.caption(f"Transaction #{tx['id']} · {tx['occurred'].replace('T', ' ')}")
    st.write(f"Device: {tx['device']} ({'known' if tx['known_device'] else 'unknown'})")
    st.write(f"Location: {tx['location']} ({'usual' if tx['usual_location'] else 'unusual'})")
    st.write(f"3-D Secure: {tx['secure']} · Delivery: {tx['delivery']}")
    if case["match_id"]:
        match = db.transaction(conn, case["match_id"])
        st.write(f"Matching charge: #{match['id']} · {match['occurred'].replace('T', ' ')} · ₹{match['amount']:,}")
    st.write(f"Past disputes at intake: **{case['past']}**")
    if case["past"]:
        previous = conn.execute("""
            SELECT cases.id, kind, created FROM cases JOIN transactions t ON cases.transaction_id=t.id
            WHERE t.customer_id=? AND cases.id < ? ORDER BY cases.id DESC
        """, (tx["customer_id"], case["id"]))
        for row in previous:
            st.caption(f"{case_number(row['id'])} · {row['kind']} · {row['created'][:10]}")
    st.divider()
    st.markdown("**Proof checklist at intake**")
    for label, found in proof.items():
        st.markdown((":green[✓ Available]" if found else ":orange[– Missing]") + " · " + label)
    st.caption(f"Chargeback win chance: {rules.win_chance(proof)} · "
               f"{sum(proof.values())}/{len(proof)} records available. Completeness only.")


def assessment(case, tx):
    points, level, reasons = risk.score(case["kind"], tx, case["past"])
    st.subheader("Assessment")
    st.write(f"**{level} risk · {points} points**")
    for reason in reasons or ["No risk signals matched."]:
        st.caption(reason)
    if level == "High":
        st.warning("Possible first-party fraud. This score is not proof.")
    st.divider()
    st.write(f"Demo reason code: **{c.CODES[case['kind']]}**")
    st.write(f"Filing window: {'Eligible' if case['eligible'] else 'Not eligible'} "
             f"at intake ({c.ELIGIBILITY_DAYS} days)")
    st.write(f"**{route_label(case)}**")
    st.caption("Initial routing: " + case["routing"])
    st.write(f"Suggested action: **{case['action']}**")
    if case["outcome"]:
        st.write(f"Outcome: **{case['outcome']}**")
    else:
        if case["first_approval"]:
            st.info(f"Approved by {case['first_approval']}. A different analyst must sign off.")


def analyst_controls(conn, case):
    st.subheader("Analyst action")
    key = f"{case['id']}-{case['version']}"
    a, b = st.columns(2)
    actor = a.selectbox("Acting analyst", c.ANALYSTS, key="actor-" + key)
    choices = ["Approve", "Reject", "Change action", "Escalate",
               "Waiting for Customer", "Waiting for Merchant"]
    if case["status"].startswith("Waiting"):
        choices.append("Resume review")
    event = b.selectbox("Decision or update", choices, key="event-" + key)
    new_action = None
    if event == "Change action":
        new_action = st.selectbox("New suggested action", [x for x in c.ACTIONS if x != case["action"]])
    if event == "Escalate":
        st.caption("Escalation requires two distinct approvals and restarts review.")
    if case["first_approval"] and event != "Approve":
        st.caption("This update clears the previous approval.")
    reason = st.text_input("Reason (required)", key="reason-" + key)
    if st.button("Save action", type="primary", disabled=not reason.strip()):
        try:
            db.review(conn, case["id"], case["version"], actor, event, reason, new_action)
        except ValueError as error:
            st.error(str(error))
        except sqlite3.IntegrityError:
            st.error("No change saved. This transaction may already have a refund.")
        else:
            st.session_state["notice"] = "Action saved to case history."
            st.rerun()


def detail(conn, cases):
    labels = {r["id"]: f"{case_number(r['id'])} · {r['name']} · {r['merchant']}" for r in cases}
    number = st.selectbox("Select case", sorted(labels), format_func=labels.get, key="case_id")
    case = next(r for r in cases if r["id"] == number)
    tx = db.transaction(conn, case["transaction_id"])
    proof = rules.checklist(case["kind"], tx, case["match_id"])
    st.subheader(f"{case['kind']} · {case['status']}")
    st.caption(f"Registered {case['created'][:10]} · Internal deadline {case['deadline']} · {due(case)}")
    st.text(case["complaint"])
    left, right = st.columns(2)
    with left, st.container(border=True):
        evidence(conn, case, tx, proof)
    with right, st.container(border=True):
        assessment(case, tx)
    if case["status"] != "Closed":
        with st.container(border=True):
            analyst_controls(conn, case)
    events = conn.execute("SELECT * FROM history WHERE case_id=? ORDER BY id DESC", (number,)).fetchall()
    st.subheader("Letter preview")
    st.caption("Fixed template · Not sent")
    st.text(events[0]["letter"])
    st.subheader("History")
    for row in events:
        with st.expander(f"{row['created'].replace('T', ' ')} · {row['actor']} · {row['event']}"):
            st.write(f"Status: {row['status']}")
            st.text("Reason: " + row["reason"])
            st.text(row["letter"])


def dashboard(conn, cases):
    pending = [row for row in cases if row["status"] != "Closed"]
    auto = sum(row["required"] == 0 for row in cases)
    metrics = {
        "Total cases": len(cases),
        "Auto-resolved": f"{auto / len(cases):.1%}" if cases else "0%",
        "Pending": len(pending),
        "Near deadline": sum(due(row) == "Near deadline" for row in pending),
        "Overdue": sum(due(row) == "Overdue" for row in pending),
    }
    for col, (label, value) in zip(st.columns(len(metrics)), metrics.items()):
        col.metric(label, value, border=True)
    st.caption(f"Near deadline includes today and the next {c.NEAR_DAYS} days. Closed cases are excluded from deadline counts.")
    with st.container(border=True):
        st.subheader("Kill switch")
        enabled = db.kill_switch(conn)
        st.write("When on, every new case goes to one analyst. Existing cases keep their routing.")
        with st.form("switch", clear_on_submit=True):
            actor = st.selectbox("Acting analyst", c.ANALYSTS)
            reason = st.text_input("Reason for switching (required)")
            if st.form_submit_button("Turn off" if enabled else "Turn on", type="primary"):
                try:
                    db.set_switch(conn, not enabled, actor, reason)
                except ValueError as error:
                    st.error(str(error))
                else:
                    st.rerun()
        for row in conn.execute("SELECT * FROM history WHERE case_id IS NULL ORDER BY id DESC"):
            st.text(f"{row['created']} · {row['actor']} · {row['event']} · {row['reason']}")


def main(conn):
    if "next_case" in st.session_state:
        st.session_state["page"] = "Case Detail"
        st.session_state["case_id"] = st.session_state.pop("next_case")
    with st.sidebar:
        st.header(":material/credit_card: Card Dispute Helper")
        st.caption("BANK CASE STUDY  /  DEMO")
        page = st.radio("Workspace", PAGES, key="page")
        st.divider()
        if db.kill_switch(conn):
            st.warning("Kill switch on · Manual review")
        else:
            st.success("Kill switch off · Rules active")
        st.caption("Demo limits and reason codes only. Refunds and chargebacks are simulated. No letters are sent.")
        with st.expander("Demo rules"):
            st.write(f"Filing: {c.ELIGIBILITY_DAYS} days · Internal deadline: {c.DEADLINE_DAYS} days")
            st.write(f"Duplicate: same card, merchant and amount within {c.DUPLICATE_MINUTES} minutes, no refund.")
            st.write(f"Low value: up to ₹{c.LOW_VALUE:,} and fewer than {c.PAST_LIMIT} past disputes.")
            st.write(f"Two approvals above ₹{c.DUAL_LIMIT:,} or at High risk, after switch and eligibility checks.")
            st.write(f"Medium risk starts at {c.MEDIUM_RISK}; High at {c.HIGH_RISK}.")
    st.title(page)
    if "notice" in st.session_state:
        st.success(st.session_state.pop("notice"))
    cases = db.queue(conn)
    if page == "New Complaint":
        new_complaint(conn)
    elif page == "Case Queue":
        case_queue(cases)
    elif page == "Case Detail":
        detail(conn, cases)
    else:
        dashboard(conn, cases)


with closing(db.connect()) as connection:
    seed.seed(connection)
    main(connection)
