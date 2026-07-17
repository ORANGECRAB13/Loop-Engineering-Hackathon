# mocks/hospital_api.py
from fastapi import FastAPI

app = FastAPI()

LICENSES = {"dr-chen": {"id": "dr-chen", "dea": "valid", "expires": "2027-11-01",
                        "portal_status": "EXPIRED"}}  # portal is stale on purpose (deeper-than-plan beat)

# Raw per-hospital coordinator contact history, for the "learns" beat
# (Task 4): an agent fetches this THROUGH Pomerium and reasons over it
# itself -- "slack is faster than email here" is not hardcoded anywhere,
# it is derived from these rows.
CONTACT_LOGS = {
    "H07": [
        {"channel": "email", "sent": "2026-07-01T09:00:00Z", "replied_after_hours": 216},
        {"channel": "slack", "sent": "2026-07-10T09:00:00Z", "replied_after_hours": 4},
    ],
}


@app.get("/licenses/{doc_id}")
def license(doc_id: str):
    return LICENSES.get(doc_id, {"id": doc_id, "dea": "valid", "expires": "2027-01-01",
                                 "portal_status": "ok"})


@app.get("/patient-records/{rec_id}")
def record(rec_id: str):
    # If this handler EVER runs for an agent principal, Pomerium enforcement failed.
    return {"rec_id": rec_id, "phi": "SHOULD NEVER BE REACHED BY AGENTS"}


@app.get("/coordinator-contact-log/{hospital_id}")
def coordinator_contact_log(hospital_id: str):
    return CONTACT_LOGS.get(hospital_id, [])
