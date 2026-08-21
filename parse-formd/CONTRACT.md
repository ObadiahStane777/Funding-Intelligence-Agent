# parse-formd

Retrieve the filing and parse **structured Form D XML** into typed fields. Preserve raw XML/filing beside the parse. This is parsing, not classification or qualification.

## requires

`ingest-formd` metadata record for this accession.

## parallel_with

`ingest-rss` and other accessions. Google News normalize. Do not wait for classify.

`D` and `D/A` both parse. Lane (`new_event` vs `update`) is already on the ingest record — do not change it here.

## forbidden

- Do not use an LLM to extract identity or numerical fields the XML provides (issuer name, CIK, amounts, dates, industry group, exemption codes, amendment flags, recipient counts).
- Do not discard non-target, funds, or ambiguous issuers. Parse everything that has XML.
- Do not set `capital_event_type`, `fi_relevant`, `icp_score`, or `funding_confidence`.
- Do not call enrich vendors.
- Do not treat RSS item text as the source of truth for amounts.

## allowed paths

- This folder
- `shared/PACK.md`
- Read: `artifacts/ingest-formd/`
- Write: `artifacts/parse-formd/` (parsed object + copies of raw XML/filing)

## do

- Follow metadata to the EDGAR archive: filing index, then primary Form D XML.
- Parse XML **deterministically** (schema/tags) into a stable internal object (amounts, issuer, CIK, dates, industry group, exemptions, related persons as listed, sold vs offered, Indefinite flags).
- Preserve **raw XML** (and filing index if used) on disk; set `raw_xml_ref` / `raw_filing_ref`.
- Copy through `accession`, `form_type`, `pipeline_lane`, `source`.
- If XML is missing or malformed, write a parse artifact with `parse_status: failed` and still keep whatever raw bytes were fetched. Downstream classify can mark `unknown_ambiguous`.

## don't

- Filter “not a real round” here.
- Map into GTM ICP fields.
- Create a new event for `D/A` — keep the accession chain for `merge`.

## input

One `ingest-formd` metadata artifact.

## output

`artifacts/parse-formd/{accession}.json` — structured parse + refs to raw XML.  
`artifacts/parse-formd/{accession}.xml` (or equivalent) — preserved raw.
