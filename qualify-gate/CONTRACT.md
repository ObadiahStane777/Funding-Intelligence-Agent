# qualify-gate

**Qualification layer** — the first place filings may be treated as out of scope for Funding Intelligence.

Decide whether this is a **relevant capital-event signal for this system’s purpose**. Not a global ICP/account score. Not GTM fit.

Filtering happens **here**, not in ingest, parse, or classify.

## requires

`merge` for this event (or classified singleton if merge has nothing to join — prefer merge first, including `D/A` applied).

## parallel_with

`confidence` (same event). Other events. Do **not** enrich until this writes `enrich_eligible`.

## forbidden

- Do not call Apollo / Clay / Deepline.
- Do not output `icp_score` or a GTM account score.
- Do not fail solely because employees/industry are missing (those come after enrich, or from XML as facts only).
- Do not re-parse XML.
- Do not drop the artifact — always write `fi_relevant` true or false.

## allowed paths

- This folder
- `shared/PACK.md`
- Read: `artifacts/merge/`
- Write: `artifacts/qualify-gate/`

## do

- Set `fi_relevant`: is this in scope as a **funding-intelligence capital event** (typically `operating_company_financing` that looks like a real exempt offering / raise signal), vs fund vehicles, non-target offerings, trackers, etc.
- Write `gate_reason`.
- Set `enrich_eligible` true only if `fi_relevant` **and** identity is usable (name and/or CIK/domain). Paid enrich is not for out-of-scope Form D.
- `confidence` may still run on non-relevant events if export wants an audit trail; it must not wait on this gate. Export to GTM as a **signal** should prefer `fi_relevant: true`.

## don't

- Gate on GTM ICP lists (persona, employee bands as *fit*). That is central GTM after `scoring_inputs` exist.
- Equate “relevant to FI” with “good account.”

## input

One merge artifact.

## output

`artifacts/qualify-gate/{event_id}.json` — pack + `fi_relevant` + `enrich_eligible` + `gate_reason`.
