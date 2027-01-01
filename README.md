# Card Dispute Helper

A local bank case study built with Python, Streamlit and SQLite. It uses fictional
data, keyword matching and demo rules. It cannot move money, contact a bank, send
a letter or file a real chargeback. Do not enter real customer information.

## Streamlit Community Cloud

Select `app.py` as the entry point and Python 3.12 as the runtime.
Startup creates the SQLite database and loads demo records only when all
data tables are empty. Reruns preserve edits. Community Cloud's local disk
is temporary: a restart or redeploy can discard changes and recreate the demo.

## Run on Windows (PowerShell)

Open PowerShell in the project folder. Tested with Python 3.12. If the project
already has a working `.venv`, skip the first command. No activation is needed.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address localhost
```

Open **http://localhost:8501**. Stop the server with **Ctrl+C**. On later runs
you only need the last command. Tests use in-memory or temporary databases.

### macOS / Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/python -m streamlit run app.py --server.address localhost
```

## Try the demo

Open **Case Detail** and select one of these cases. The seed script runs the
same routing code as a new complaint.

| Case | Complaint | Expected result |
| --- | --- | --- |
| CD-001 | Two ₹2,000 Amber Books charges, two minutes apart | Auto-resolved, simulated refund |
| CD-002 | ₹25,000 phone not received | One analyst |
| CD-003 | Unauthorized, known device, usual location, 3-D Secure passed | High risk (70), two analysts |
| CD-004 | ₹499 billed after cancellation, no past disputes | Auto-resolved, simulated refund |

- **New Complaint:** Choose Zoya Patel and type “I was charged twice.” Select
  the later Blue Kite charge. Enter the missing details or use the statement
  checkbox. Correct the suggested type if needed, then register. The case opens
  with its decision, letter preview and history.
- **Case Queue:** Filter to Pending to see open cases in deadline order.
  CD-008 starts overdue and CD-009 starts near its internal deadline but outside
  the filing window.
- **Case Detail:** For CD-003 approve with a reason, then select a different
  analyst and approve again. The analyst list simulates identities; there is
  no authentication. Changing action, pausing or escalating restarts sign-off.
  Escalation requires two approvals. Rejection is always a manual decision.
- **Dashboard:** The kill switch routes **new** complaints to one analyst,
  even if they would otherwise auto-resolve or require two approvals. Changing
  it requires a reason and is logged. Existing decisions are not rerouted.

## Demo assumptions

- One card per fake customer, last four digits only. Amounts are whole rupees.
  Each statement entry can have one case. SQLite also enforces a unique refund
  per transaction. An approved chargeback closes only this simulated workflow.
- Filing eligibility includes day 120. The seven-day internal deadline is
  separate. Near deadline means due today or within two calendar days.
  Dashboard auto-resolve percentage uses all cases as the denominator.
- Past disputes count earlier registrations for the same customer. Eligibility,
  previous dispute count and matching charge are captured at intake. Duplicate
  checks look in either direction, include minute 10 and exclude refunded pairs.
- The evidence checklist reflects the seeded records, not uploaded documents.
  Complete proof gives High win chance, at least half gives Medium, otherwise
  Low. This measures completeness only. High risk indicates possible first-party
  fraud, **not proof**.
- Registration is logged before automatic closure or review. Every case event
  has an actor, local timestamp, reason and unsent letter preview.

## Files and reset

[app.py](app.py) contains the four screens. [db.py](db.py) handles storage,
registration and analyst actions. [seed.py](seed.py) creates seven customers,
28 purchases and nine cases relative to the first run. Re-running it preserves
existing data. To start fresh, stop Streamlit, rename `disputes.sqlite3` to
an unused backup name, then restart the app.

Edit demo values and codes in [config.py](config.py), keyword matching in
[intake.py](intake.py), evidence and eligibility in [rules.py](rules.py),
scoring in [risk.py](risk.py), routing order in [decision.py](decision.py)
and letter templates in [letters.py](letters.py). Use a fresh seed to see
changed rules applied to the original demo cases.
