# Funding Intelligence Agent

Listens for capital-event **evidence** (Google News RSS + EDGAR Form D), turns it into a **qualified capital-event signal**, fills **account facts** where possible, and emits **funding confidence / signals**. It does not own ICP or GTM fit.

This file is the map. Stage rules live in each module folder. Do not load every `CONTRACT.md` at once — load `CORE.md`, then only the module you are running.

## Principle

EDGAR provides evidence. The Funding Intelligence layer turns that evidence into a qualified capital-event signal. The broader GTM system decides what that signal means commercially.

Keep these as **separate responsibilities**: event detection → parsing → classification → qualification → enrichment → downstream GTM scoring.

## Boundary with GTM

This agent **must not** output `icp_score` or rank accounts for GTM.

This agent outputs:

1. **Funding-event facts** — the normalized capital-event pack (company, amounts, dates, source, `capital_event_type`, …).
2. **`scoring_inputs`** — account facts GTM may use (employees, industry, domain, geo, identifiers). Nulls are valid. Produced by `enrich`.
3. **`funding_confidence` + flags** — event quality / evidence strength only. Produced by `confidence`. Does not require enrich.

GTM later interprets those alongside other buying signals. This repo never asserts a global account score.

## EDGAR / Form D (logic, not implementation)

Treat EDGAR as a **raw capital-event signal source**, not a funding database.

- **`D` ≠ funding round.** A Form D is evidence of an exempt securities offering. Classification decides what kind of capital event it is.
- Ingest **new Form D (`D`)** into the **new-event** pipeline.
- Treat **amendments (`D/A`)** as **updates to an existing filing/event**. They must not create a duplicate new funding event.
- Initial record = **filing metadata**: issuer, filing timestamp, form type, accession/reference, source.
- Follow the filing to **structured Form D XML**. Do not rely on the RSS payload alone for numbers/identity.
- Parse XML **deterministically** into the internal schema. **Do not use an LLM** to extract structured numerical or identity fields the XML already provides.
- **Preserve raw filing/XML** beside the normalized pack (traceability, reprocessing).
- **Do not discard** non-target filings at parse. Parse and classify first; **qualification** filters.

## Modules

| ID | Folder | Responsibility |
|---|---|---|
| `ingest-rss` | [`ingest-rss/`](ingest-rss/CONTRACT.md) | Detect Google News RSS items |
| `ingest-formd` | [`ingest-formd/`](ingest-formd/CONTRACT.md) | Detect EDGAR RSS; `D` vs `D/A`; metadata event |
| `parse-formd` | [`parse-formd/`](parse-formd/CONTRACT.md) | Retrieve filing; deterministic XML parse; keep raw |
| `normalize` | [`normalize/`](normalize/CONTRACT.md) | Map parsed/RSS → canonical pack (no LLM on XML fields) |
| `classify` | [`classify/`](classify/CONTRACT.md) | Issuer / capital-event type (not GTM fit) |
| `merge` | [`merge/`](merge/CONTRACT.md) | Dedupe News+Form D; apply `D/A` as updates |
| `qualify-gate` | [`qualify-gate/`](qualify-gate/CONTRACT.md) | Relevant to this system? Worth enriching? Not ICP |
| `enrich` | [`enrich/`](enrich/CONTRACT.md) | Account facts → `scoring_inputs` |
| `confidence` | [`confidence/`](confidence/CONTRACT.md) | Funding confidence + signals |
| `export` | [`export/`](export/CONTRACT.md) | Structured funding signal (CSV example) → GTM |

Canonical fields: [`shared/PACK.md`](shared/PACK.md).  
Artifacts: [`artifacts/`](artifacts/).

## Form D core flow

```
EDGAR RSS
   ↓
ingest-formd     D / D/A from metadata
   ↓
D  → new-event pipeline
D/A → existing-event update (same offering / prior accession)
   ↓
parse-formd      retrieve filing → structured XML (deterministic)
   ↓
normalize        pack + preserve raw evidence
   ↓
classify         issuer / capital-event type
   ↓
qualify-gate     relevant funding event for this system?
   ↓
enrich           account facts (if eligible)
   ↓
confidence ∥    event signals (does not wait on enrich)
   ↓
export           structured funding signal
   ↓
Central GTM architecture
```

Google News stays a **parallel detect path** (`ingest-rss` → `normalize` → `classify` → `merge`). It does not use `parse-formd`.

## Graph (both sources)

```
ingest-rss ──────────────────────────────────► normalize ──► classify ──┐
                                                                        ├──► merge ──► qualify-gate ──► enrich ──► scoring_inputs
ingest-formd ──► parse-formd ──► normalize ──► classify ──┘     │
     D → new event                                              └──► confidence ──► funding_confidence
     D/A → update lane (merge applies to existing event_id)              │
                                                    export ◄── facts + confidence (enrich may be null)
                                                    ↓
                                              Central GTM
```

**Parallel:** `ingest-rss` ∥ `ingest-formd`; many filings in flight; `confidence` ∥ `enrich` after identity exists.

**Do not:** treat `D` as a round; discard at parse; enrich before qualify; emit ICP; invent XML numbers with an LLM; create a new event for `D/A`.

## CSV (this example)

One row per **event** (`D` offering), not per amendment. Amendments update that row. Enrichment columns may be empty.

See [`export/CONTRACT.md`](export/CONTRACT.md).

## Tools (mapped, not implemented)

| Module | Tools (later) |
|---|---|
| `ingest-rss` | Google News RSS |
| `ingest-formd` | EDGAR RSS / current filings feed |
| `parse-formd` | EDGAR archives: index + Form D XML |
| `enrich` | Apollo / Clay / Deepline (or equivalent) |
| `export` | Write CSV under `artifacts/` |
