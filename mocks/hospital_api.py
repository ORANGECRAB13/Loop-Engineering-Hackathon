# mocks/hospital_api.py
from fastapi import FastAPI

app = FastAPI()

LICENSES = {"dr-chen": {"id": "dr-chen", "dea": "valid", "expires": "2027-11-01",
                        "portal_status": "EXPIRED"}}  # portal is stale on purpose (deeper-than-plan beat)


@app.get("/licenses/{doc_id}")
def license(doc_id: str):
    return LICENSES.get(doc_id, {"id": doc_id, "dea": "valid", "expires": "2027-01-01",
                                 "portal_status": "ok"})


@app.get("/patient-records/{rec_id}")
def record(rec_id: str):
    # If this handler EVER runs for an agent principal, Pomerium enforcement failed.
    return {"rec_id": rec_id, "phi": "SHOULD NEVER BE REACHED BY AGENTS"}
