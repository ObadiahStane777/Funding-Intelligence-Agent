# enrich

Fill **`scoring_inputs`**: account facts for the central GTM architecture. Facts only. This module does not score accounts or events.

Runs only after qualification says the capital event is in scope (or writes `skipped`).

## requires

`qualify-gate`. If `enrich_eligible` is false, write `enrichment_status: skipped` and empty inputs — do not call vendors.

## parallel_with

`confidence` for the same event. Other events. Independent enrich vendors.

## forbidden

- Do not output `icp_score` or `funding_confidence`.
- Do not invent employees, industry, or domain.
- Do not assert GTM fit or “this is ICP.”
- Do not re-decide `capital_event_type` or `fi_relevant`.

## allowed paths

- This folder
- `shared/PACK.md`
- Read: `artifacts/qualify-gate/`
- Write: `artifacts/enrich/`

## do

- Resolve identity (name / domain / CIK).
- Fill `scoring_inputs` per `shared/PACK.md`. Null what is unknown.
- Form D XML industry/size may be copied into inputs as **facts** with `enrichment_source` noting origin; vendors may overlay.
- Set `enrichment_status`: `ok` | `partial` | `failed` | `skipped`.

## don't

- Wait to complete GTM’s model. Partial handoff is success.
- Delay `confidence`.

## input

Qualify-gate artifact.

## output

`artifacts/enrich/{event_id}.json` — pack + `scoring_inputs` + status. Separate from confidence.
