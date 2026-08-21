# merge

Join Google News + Form D onto one company/event when they match. Apply Form D **amendments as updates**, not as new events.

Prefer **incremental** upsert. Do not block the whole batch on both sources unless a window is configured.

## requires

At least one `classify` artifact.

- New `D` (`pipeline_lane: new_event`): create or upsert the event keyed by `event_id` / offering identity (CIK + offering, or first accession).
- `D/A` (`pipeline_lane: update`): **must** attach to an existing event (`previous_accession` or same offering). If no parent exists yet, park as `pending_update` — do **not** mint a new funding event.

## parallel_with

Ingest/parse/classify of *other* companies. Confidence/enrich of *other* companies.

## forbidden

- Do not create a duplicate event because a `D/A` arrived.
- Do not wait for all RSS and all Form D before merging the first company (unless batch mode is on).
- Do not enrich, qualify, or score.
- Do not pick an ICP winner between sources.

## allowed paths

- This folder
- `shared/PACK.md`
- Read: `artifacts/classify/`
- Write: `artifacts/merge/`

## do

- `company_key`: domain if any, else CIK, else normalized legal name.
- Union `source_refs`. Keep primary `source` populated.
- On `D/A`: overwrite/refresh amounts, dates, issuer fields from the new XML parse; set `latest_accession`; keep original `event_id`.
- Prefer Form D legal name / sold amount when both News and Form D exist; keep News URL in `source_refs`.
- If keys conflict, flag `possible_duplicate` — do not invent a match.

## don't

- Run two downstream pipelines for the same `event_id`.
- Treat each accession as a new raise.

## input

Classified pack(s) sharing a key, or a `D/A` plus its parent event.

## output

`artifacts/merge/{event_id}.json` — classified pack + `company_key` + `source_refs` + `latest_accession`.
