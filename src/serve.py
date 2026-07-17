"""GreenLight dashboard server.

Serves dashboard/ as a static site plus read-only endpoints that hand the
frontend the real logs verbatim:

- GET /api/events            -> data/events.jsonl (the real Task-3 stream)
- GET /api/events?src=sample -> data/events.sample.jsonl (dev fixture, see brief)
- GET /api/audit             -> data/pomerium_access.log, filtered to the
                                 "authorize check" rows the audit tab renders
- GET /api/preseed           -> data/preseed.json (the swarm-reveal stub),
                                 parsed and re-served as JSON

data/ is deliberately NOT mounted as static files: that directory also
holds jwt_private_key.pem and other files that must never be reachable
over HTTP. Every file the dashboard needs is served through a named,
read-only endpoint above instead of a blanket directory mount.

Nothing here invents or reshapes a row: every endpoint returns the matching
file's contents back out, so what's on screen is provably what's on disk.

Run:
    .venv/Scripts/python.exe -m uvicorn src.serve:app --port 8000
Then open http://localhost:8000/ (add ?src=sample while data/events.jsonl
doesn't exist yet).
"""
import json
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
DASHBOARD_DIR = REPO_ROOT / "dashboard"

app = FastAPI(title="GreenLight dashboard server")


def _read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


@app.get("/api/events", response_class=PlainTextResponse)
def get_events(src: str = Query(default="real", description="'real' (default) or 'sample'")):
    """Return the raw events JSONL file, one JSON object per line, verbatim."""
    filename = "events.sample.jsonl" if src == "sample" else "events.jsonl"
    return _read_text(DATA_DIR / filename)


@app.get("/api/audit", response_class=PlainTextResponse)
def get_audit():
    """Return only the real Pomerium 'authorize check' lines, verbatim.

    No row is fabricated or reshaped here: every line returned is a byte-for-byte
    line from data/pomerium_access.log that contains "authorize check".
    """
    raw = _read_text(DATA_DIR / "pomerium_access.log")
    lines = [line for line in raw.splitlines() if "authorize check" in line]
    return "\n".join(lines)


@app.get("/api/preseed")
def get_preseed():
    """Return the swarm-reveal pre-seed data, parsed straight off disk.

    No blanket static mount of data/ backs this (see module docstring) --
    this is the only way the frontend can reach preseed.json now.
    """
    path = DATA_DIR / "preseed.json"
    if not path.exists():
        return JSONResponse([])
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return JSONResponse([])
    return JSONResponse(data)


# Static mount last: the dashboard itself (index.html at root). data/ is
# intentionally not mounted -- see module docstring.
app.mount("/", StaticFiles(directory=DASHBOARD_DIR, html=True), name="dashboard")
