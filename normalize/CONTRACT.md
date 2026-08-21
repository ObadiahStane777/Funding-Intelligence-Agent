# normalize

Map **one** upstream record into canonical pack fields. Copy source through, never blank. Do not classify capital-event type. Do not drop rows.

## requires

The producer of **this item**:

- Google News → `ingest-rss` artifact
- Form D → `parse-formd` artifact (**not** RSS-only ingest). If parse failed, still normalize metadata + nulls.

Do not wait for the other source.

## parallel_with

The other ingest stream. Other items.

## forbidden

- Do not fetch EDGAR or News.
- Do not LLM-extract Form D XML numbers or issuer identity (already parsed). News titles may be parsed as text; that is a separate, lossy path — still no invented amounts.
- Do not enrich, qualify, or score.
- Do not merge duplicates or apply `D/A` onto another accession (`merge`).
- Do not discard funds or non-target offerings.

## allowed paths

- This folder
- `shared/PACK.md`
- Read: `artifacts/ingest-rss/`, `artifacts/parse-formd/`
- Write: `artifacts/normalize/`

## do

- News: map title/link/date → pack; `round` / `amount` / `investors` only if present in text; else null.
- Form D: copy deterministic parse → `legal_name`, `cik`, `amount` / `amount_offered`, `announced` + `announced_kind`, `source`, `accession`, `form_type`, `pipeline_lane`, `raw_xml_ref`. Leave `round` **null** unless a field actually states a round (it usually does not).
- New `D`: allocate `event_id` for this offering (stable; reused by later `D/A`).
- `D/A`: do **not** allocate a new `event_id`; pass `accession` + `previous_accession` so `merge` can attach to the existing event.
- Null rather than guess.

## don't

- Stamp `event_type` as `new_funding` solely because `form_type` is `D`.
- Equate `D` with a funding round.

## input

One ingest-rss **or** parse-formd artifact.

## output

`artifacts/normalize/{id}.json` — pack fields per `shared/PACK.md`. `capital_event_type` unset until `classify`.
