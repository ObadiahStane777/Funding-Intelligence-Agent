# classify

Classify **issuer / capital-event type** after parse+normalize. Hygiene and typology only — not GTM fit, not “drop from the system.”

**`D` is not a funding round.** It is evidence of an exempt securities offering. This module decides *what kind of capital event* the evidence looks like.

## requires

`normalize` for this item.

## parallel_with

Other items. Remaining ingest/parse. Do not wait for enrich or confidence.

## forbidden

- Do not call enrich APIs.
- Do not output `icp_score` or `funding_confidence`.
- Do not discard non-target filings. Always write a classified artifact.
- Do not merge RSS + Form D or apply `D/A` (`merge`).
- Do not filter on ICP / employee bands.

## allowed paths

- This folder
- `shared/PACK.md`
- Read: `artifacts/normalize/`
- Write: `artifacts/classify/`

## do

Set `capital_event_type` to exactly one of:

- `operating_company_financing`
- `investment_venture_fund_raise`
- `pooled_investment_vehicle`
- `other_non_target`
- `unknown_ambiguous`

Use parsed Form D fields (industry group, pooled-fund flags, issuer name patterns, exemption context) and/or News title cues. Prefer XML flags over LLM when they exist; LLM only for ambiguous leftover cases, never to overwrite XML identity/amounts.

For News: also mark listicles / trackers / non-raise as `other_non_target` or `unknown_ambiguous` as appropriate. Set `event_type` consistently (e.g. `capital_event` vs `not_capital_event`) **without** deleting the row.

Keep `pipeline_lane` from upstream (`new_event` vs `update`).

## don't

- Treat `form_type: D` as `operating_company_financing` by default.
- Fill employees / GTM industry from a guess.

## input

One normalize artifact.

## output

`artifacts/classify/{id}.json` — normalized pack + `capital_event_type` + `event_type`.
