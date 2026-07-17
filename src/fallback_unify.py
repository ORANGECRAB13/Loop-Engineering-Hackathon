"""Fallback unifier — same contract as the Nexla feed.

Reads the 3 heterogeneous sources in data/sources/ and emits one clean JSONL
work queue with the unified schema: hospital_id, doc_type, doc_id, status,
source_format. Byte-for-byte the same shape the loop consumes from S3, so the
orchestrator is unblocked whether or not the live Nexla feed is up.

Usage:  python -m src.fallback_unify
Output: data/unified_feed.jsonl
"""
import csv
import json
import xml.etree.ElementTree as ET
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "data" / "sources"
OUT = Path(__file__).resolve().parent.parent / "data" / "unified_feed.jsonl"


def from_csv() -> list[dict]:
    rows = []
    with open(SRC / "licenses.csv", newline="") as f:
        for r in csv.DictReader(f):
            rows.append({
                "hospital_id": r["hospital"],
                "doc_type": "license",
                "doc_id": r["physician_id"],
                "status": r["portal_verification_status"],
                "source_format": "csv",
            })
    return rows


def from_xml() -> list[dict]:
    rows = []
    tree = ET.parse(SRC / "ethics_approval.xml")
    for a in tree.getroot().findall("approval"):
        site = a.findtext("site_code", "")
        rows.append({
            "hospital_id": site.removeprefix("site-"),   # site-H07 -> H07
            "doc_type": "ethics_approval",
            "doc_id": a.findtext("protocol", ""),
            "status": a.findtext("status", ""),
            "source_format": "xml",
        })
    return rows


def from_json() -> list[dict]:
    rows = []
    bundle = json.loads((SRC / "site_agreement.json").read_text())
    for entry in bundle["entry"]:
        res = entry["resource"]
        ref = res["site"]["reference"]                   # Organization/H07 -> H07
        rows.append({
            "hospital_id": ref.removeprefix("Organization/"),
            "doc_type": "contract",   # matches Nexla's value; align with loop
            "doc_id": res["id"],
            "status": res["status"],
            "source_format": "json",
        })
    return rows


def main() -> None:
    rows = from_csv() + from_xml() + from_json()
    with open(OUT, "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    print(f"Wrote {len(rows)} rows -> {OUT}")


if __name__ == "__main__":
    main()
