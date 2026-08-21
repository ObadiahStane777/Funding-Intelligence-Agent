# confidence

Emit **funding confidence and signals** for this capital event: genuine offering, recent, amount meaningful, evidence strength, private/exempt context. The only score this agent owns — **event quality**, not account/ICP.

Does **not** require enrich. Does **not** output `scoring_inputs`.

## requires

`merge` (preferred) or `classify` if no merge yet.

## parallel_with

`qualify-gate`, `enrich`. Other events.

## forbidden

- Do not wait for employees / industry / GTM facts.
- Do not output `icp_score`.
- Do not call enrich vendors.
- Do not rank the account as a customer.
- Do not require a named `round` for Form D (usually absent).

## allowed paths

- This folder
- `shared/PACK.md`
- Read: `artifacts/merge/` (or classify)
- Write: `artifacts/confidence/`

## do

- Score 0–100 `funding_confidence`.
- Write `confidence_why` and `confidence_flags` (amount_missing, rss_only, possible_duplicate, amendment_only, not_operating_company, thin_parse, xml_parse_failed, …).
- Structured XML + accession generally **raises evidence** vs RSS-only; still score recency and amount honestly (including Indefinite offerings).
- `D/A` should score as an **update to evidence**, not as a second raise, if merge attached it correctly.

## don't

- Penalize missing headcount (GTM).
- Collapse confidence with commercial fit.

## input

Merged (or classified) pack + source(s) + raw refs.

## output

`artifacts/confidence/{event_id}.json` — `funding_confidence` + `confidence_why` + `confidence_flags`. Separate from enrich.
