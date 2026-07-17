# Mock Data for Nexla Unification Demo

## Files & Schemas
- **licenses.csv**: Physician roster with DEA numbers and portal verification status (12 rows).
- **ethics_approval.xml**: IRB approvals from ethics boards with protocol status (10 rows).
- **site_agreement.json**: FHIR-flavored contracts signed by site PIs (10 entries in Bundle).

## Deliberate Heterogeneity
- **Hospital ID formats**: CSV uses `H01..H40` (e.g., `H07`), XML uses `site-H07`, JSON uses `Organization/H07`.
- **Date formats**: CSV uses `YYYY-MM-DD` (e.g., `2027-11-01`), XML uses `DD/MM/YYYY` (e.g., `01/11/2027`), JSON uses ISO 8601 with time (e.g., `2026-02-10T14:30:00Z`).
- **Data gaps**: H02 and H45 appear in XML/JSON but not CSV; H15 missing from JSON; H35 missing from XML/JSON. Enables join testing.

## Demo Conflict: Dr. Chen
Row in **licenses.csv**: `dr-chen, Dr. Emily Chen, H07, ..., 2027-11-01, EXPIRED`. The license expires 2027-11-01 (valid), but `portal_verification_status=EXPIRED` (stale). This conflict drives reconciliation logic in Nexla.
