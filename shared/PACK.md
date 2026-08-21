# Canonical pack

All modules read/write these names. Do not invent aliases. Missing values are `null`, never guessed. **Do not add `icp_score`.**

## Detection (filing / item metadata)

Set at ingest. Enough to route and retrieve; not a complete funding pack.

| Field | Meaning |
|---|---|
| `source` | Provenance. Never blank |
| `source_kind` | `rss` \| `formd` |
| `form_type` | `D` \| `D/A` \| null (News) |
| `pipeline_lane` | `new_event` \| `update` |
| `accession` | EDGAR accession |
| `previous_accession` | Prior accession when `D/A` (if present) |
| `cik` | From filing metadata when present |
| `issuer` | Issuer name from metadata when present |
| `filing_timestamp` | Filing time from feed/metadata |
| `raw_ref` | Pointer to ingest artifact |

## Evidence (Form D)

| Field | Meaning |
|---|---|
| `raw_xml_ref` | Pointer to preserved Form D XML |
| `raw_filing_ref` | Pointer to preserved filing/index if distinct from XML |

## Funding event (after normalize)

| Field | Meaning |
|---|---|
| `event_id` | Stable id for the **offering/event**. New `D` creates it. `D/A` **reuses** it. Not “hash every accession” |
| `event_type` | Pipeline label e.g. `capital_event` — **not** “this is a Series A” |
| `company` | Display name |
| `legal_name` | If known |
| `round` | Seed, Series A, etc. when a source states it. Form D usually **null** — do not stamp `round: Form D` as if it were a round type |
| `amount` | From XML (`totalAmountSold` / offering fields) or News parse; else null |
| `amount_offered` | Form D `totalOfferingAmount` (may be Indefinite) |
| `announced` | First-sale date, filing date, or article date — say which in `announced_kind` |
| `announced_kind` | `first_sale` \| `filing` \| `article` \| unknown |
| `investors` | Named investors if present; Form D often counts only — do not invent names |
| `source` / `source_kind` / `raw_ref` | Copied through |

A Form D is **evidence of an exempt offering**, not automatically a “funding round.”

## Classify (issuer / capital-event type)

Set after parse+normalize. Do not drop records here.

| `capital_event_type` | Meaning |
|---|---|
| `operating_company_financing` | Operating company raising |
| `investment_venture_fund_raise` | VC/investment fund raising its own vehicle |
| `pooled_investment_vehicle` | Pooled fund / investment vehicle |
| `other_non_target` | Other offering, not this system’s target |
| `unknown_ambiguous` | Not enough to decide |

## Merge

| Field | Meaning |
|---|---|
| `company_key` | Dedupe key (domain, CIK, or normalized legal name) |
| `source_refs` | All contributing sources |
| `latest_accession` | Newest Form D accession on this event (updates from `D/A`) |

## Qualify-gate

| Field | Meaning |
|---|---|
| `fi_relevant` | Relevant **capital-event signal** for Funding Intelligence (not ICP) |
| `gate_reason` | Why relevant or not |
| `enrich_eligible` | Worth paid enrich — typically only if `fi_relevant` and identity is usable |

## Enrichment → `scoring_inputs` (account facts for GTM, not a score)

| Field | Meaning |
|---|---|
| `domain` | |
| `linkedin_url` | |
| `cik` | |
| `employees` | Count or band |
| `industry` | Vertical / NAICS as vendor or Form D industry group provides |
| `hq_country` | |
| `hq_region` | |
| `company_type` | private / public / other if known |
| `enrichment_source` | apollo \| clay \| deepline \| formd_xml \| … |
| `enriched_at` | ISO timestamp |
| `enrichment_status` | `ok` \| `partial` \| `failed` \| `skipped` |

Form D XML industry/size may **seed** facts; vendor enrich still fills GTM-shaped fields. Do not treat Form D industry as an ICP verdict.

## Confidence (event quality / signals only)

| Field | Meaning |
|---|---|
| `funding_confidence` | Numeric (0–100) |
| `confidence_why` | Short rationale |
| `confidence_flags` | e.g. amount_missing, rss_only, possible_duplicate, amendment_only, not_operating_company, thin_parse |

Signals: genuine offering, recent, amount meaningful, evidence strength, private/exempt offering — **not** account fit. Do not require a named `round` for Form D.
