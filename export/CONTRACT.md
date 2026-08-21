# export

Emit the **structured funding signal** for this example (CSV). Join event facts, optional `scoring_inputs`, and `funding_confidence`. Hand off to **central GTM** — do not invent a combined ICP column.

Prefer rows with `fi_relevant: true` for the GTM-facing file. Optionally write a full audit CSV of non-relevant parses (not required for the example).

## requires

`confidence` for that row. Enrichment optional: missing/`skipped`/`failed` → null scoring_input columns.

## parallel_with

Other rows (append-safe). Remaining ingest. Do not wait for the full batch unless a closed window is configured.

## forbidden

- Do not add `icp_score`.
- Do not drop `source`.
- Do not fill scoring_inputs except from enrich (or explicit Form D fact copies already on that artifact).
- Do not emit a new row per `D/A` — one row per `event_id`.
- Do not re-score or re-classify.

## allowed paths

- This folder
- `shared/PACK.md`
- Read: `artifacts/merge/`, `artifacts/qualify-gate/`, `artifacts/enrich/`, `artifacts/confidence/`
- Write: `artifacts/export/`

## do

- One row per `event_id`.
- Always: capital-event facts, `capital_event_type`, `form_type`, `fi_relevant`, source, `funding_confidence`, `confidence_why`.
- Optionally: employees, industry, domain, other `scoring_inputs`.
- Keep confidence columns and scoring_input columns **separate**.

## don't

- Hold the file for perfect enrich.
- Deduplicate here (`merge` already did).

## input

Confidence + merge + qualify-gate + enrich if present.

## output

`artifacts/export/funding_events.csv` — structured signal for GTM.

### Columns

```
event_id,event_type,capital_event_type,form_type,pipeline_lane,company,round,amount,amount_offered,announced,announced_kind,investors,source,source_kind,source_refs,accession,latest_accession,company_key,cik,fi_relevant,gate_reason,funding_confidence,confidence_why,confidence_flags,domain,employees,industry,hq_country,hq_region,enrichment_status,enrichment_source
```
