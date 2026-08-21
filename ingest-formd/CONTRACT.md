# ingest-formd

**Detection only.** EDGAR RSS (or equivalent current-filings feed) is a raw capital-event **signal**, not a funding database.

Build the **initial event record from filing metadata**. Route `D` vs `D/A`. Do not parse XML here. Do not decide if it is a funding round.

## requires

None. May start immediately.

## parallel_with

`ingest-rss`. Other EDGAR items. Do not wait for Google News or for XML retrieve.

## forbidden

- Do not treat EDGAR as a round list or funding database.
- Do not retrieve or parse Form D XML (`parse-formd`).
- Do not use an LLM to invent issuer, amount, or form type — use feed metadata.
- Do not drop pooled funds, amendments, or “non-target” looking issuers.
- Do not create a new `event_id` for `D/A`.
- Do not classify capital-event type, qualify, enrich, or score.
- Do not merge with Google News.

## allowed paths

- This folder
- `CORE.md`, `shared/PACK.md`
- Write: `artifacts/ingest-formd/`

## do

- Pull EDGAR RSS / current Form D filings.
- For each item, record: issuer (if in feed), `filing_timestamp`, `form_type` (`D` or `D/A`), `accession`, `cik` if present, **source** (feed item / search URL / accession).
- `source_kind`: `formd`.
- Set `pipeline_lane`: `new_event` if `form_type` is `D`; `update` if `D/A`.
- For `D/A`, copy `previous_accession` when the feed/metadata has it; otherwise leave null for merge/parse to resolve.

## don't

- Equate `D` with a funding round.
- Filter to ICP or “operating companies only.”
- Rely on RSS description text for amounts.

## input

Config only (feed URL, lookback). No upstream artifact.

## output

`artifacts/ingest-formd/{accession}.json` — metadata event + `form_type` + `pipeline_lane` + `source`.
