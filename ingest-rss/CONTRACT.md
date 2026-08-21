# ingest-rss

**Detection only.** Pull Google News RSS items that may be capital-event evidence. Persist raw payloads + source URL. Do not parse into a funding pack (`normalize`). Do not filter to ICP.

## requires

None. This module may start immediately.

## parallel_with

`ingest-formd`, `parse-formd`. Other events. Do not wait for EDGAR.

## forbidden

- Do not call `normalize`, `classify`, enrich, or GTM scoring.
- Do not invent company / round / amount.
- Do not browse the rest of the repo for “context.”
- Do not implement ICP.

## allowed paths

- This folder
- `CORE.md`, `shared/PACK.md`
- Write: `artifacts/ingest-rss/`

## do

- Fetch RSS for configured funding queries (queries live here later).
- Write one raw record per item: payload, fetched_at, **source** (item URL).
- `source_kind`: `rss`.

## don't

- Deduplicate across Form D (that is `merge`).
- Filter to ICP.

## input

Config only (queries, lookback). No upstream artifact.

## output

`artifacts/ingest-rss/{id}.json` — raw item + `source` + `source_kind`.
