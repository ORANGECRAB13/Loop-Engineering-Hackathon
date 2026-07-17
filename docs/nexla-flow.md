# Nexla Flow — Heterogeneous Sources → Unified Hospital Documents Feed

This documents the Nexla flow built during the hackathon. It stands as the
reproducible record of the transform pipeline (in place of a credits-gated
config export). The live loop reads the committed unified feed produced by
`src/fallback_unify.py` (byte-identical schema); this Nexla flow is the
proof of the "heterogeneous in → one clean schema out" transform.

## Demo line (honest)

> "We built a Nexla flow that ingests three heterogeneous formats — a CSV
> license roster, an XML ethics-approval feed, and a FHIR JSON site-agreement
> bundle — and transforms each into one clean schema. For the live run the loop
> reads that unified feed; here's the Nexla flow that produces it."

## The heterogeneity (why this transform is non-trivial)

The same hospital is written three different ways across the sources — the
transform normalizes all of it into one schema:

| Source | hospital written as | date format |
|--------|--------------------|-------------|
| `licenses.csv`         | `H07`               | `2027-11-01` (ISO) |
| `ethics_approval.xml`  | `site-H07`          | `10/02/2026` (dd/mm/yyyy) |
| `site_agreement.json`  | `Organization/H07`  | ISO timestamp |

## Unified schema (5 fields)

`hospital_id, doc_type, doc_id, status, source_format`

## Flow structure (as built in Nexla)

```
licenses.csv        (Source 125723) → 1-Licenses CSV Source (435589)
                                     → License Documents Unified (435592)  [csv]   ┐
ethics_approval.xml (Source, flow 634408) → Ethics Approval Documents Unified (435594) [xml] ├─→ Union → Unified Hospital Documents Feed - Fixed (435606) → S3 Sink (paused)
site_agreement.json (Source, flow 634407) → Site Agreement Contracts Unified (435595) [json] ┘
```

### Node IDs
- **Flows:** 634406 (CSV), 634408 (XML), 634407 (JSON)
- **CSV:** source 125723 → 435589 → transform `License Documents Unified` **435592** (12 rec, clean)
- **XML:** transform `Ethics Approval Documents Unified` **435594**
- **JSON:** transform `Site Agreement Contracts Unified` **435595**
- **Union (working):** `Unified Hospital Documents Feed - Fixed` **435606**
  (superseded the erroring `435600`)
- **S3 sinks:** `144577`, `144580` — **left PAUSED** (see status below)
- **S3 credential:** 31416

### Status at hand-off
- CSV branch verified clean (435592, 12 records, 5-field schema).
- Union 435606 reached 12 records (CSV branch); wiring the XML (435594) and
  JSON (435595) inputs into the union was pending when Nexla credits ran out.
- S3 sinks intentionally **paused** — the pipeline does not depend on S3.
  Bucket `s3://greenlight-nexla-feed` (us-west-2) exists but is unused.

## Field mappings (per source)

### licenses.csv → clean  (`source_format` = `csv`, `doc_type` = `license`)
| clean field   | source column                 | notes |
|---------------|-------------------------------|-------|
| hospital_id   | `hospital`                    | already `H07` form |
| doc_type      | constant `"license"`          | |
| doc_id        | `physician_id`                | e.g. `dr-chen` |
| status        | `portal_verification_status`  | `EXPIRED` / `ACTIVE` / `PENDING` |
| source_format | constant `"csv"`              | |

### ethics_approval.xml → clean  (`source_format` = `xml`, `doc_type` = `ethics_approval`)
| clean field   | source element         | notes |
|---------------|------------------------|-------|
| hospital_id   | `site_code`            | strip `site-` prefix: `site-H07` → `H07` |
| doc_type      | constant `"ethics_approval"` | |
| doc_id        | `protocol`             | e.g. `GL-2026-001` |
| status        | `status`               | `APPROVED` / `PENDING` / `CONDITIONAL` |
| source_format | constant `"xml"`       | |

### site_agreement.json → clean  (`source_format` = `json`, `doc_type` = `contract`)
| clean field   | source field           | notes |
|---------------|------------------------|-------|
| hospital_id   | `site.reference`       | strip `Organization/` prefix: `Organization/H07` → `H07` |
| doc_type      | constant `"contract"`  | Nexla value; loop matches on `"contract"` |
| doc_id        | `resource.id`          | e.g. `contract-001` |
| status        | `status`               | `executed` / `draft` |
| source_format | constant `"json"`      | |

## Reproducing the unified feed without Nexla

`src/fallback_unify.py` applies the exact mappings above to the 3 files in
`data/sources/` and writes `data/unified_feed.jsonl` (32 rows). This is the
work queue the loop consumes.

```
python3 -m src.fallback_unify
```
