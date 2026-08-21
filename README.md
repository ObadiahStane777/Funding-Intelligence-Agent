# Funding Intelligence Radar

Watches Google News + SEC EDGAR Form D filings, turns raw mentions into
qualified capital-event signals (company, amount, round, confidence score),
and exports a CSV your GTM engine can consume. No paid APIs required to get
signal flowing — enrichment (owner name + email) is a separate, optional,
paid step you run on demand.

**Setup:** copy this repo's link and paste it into Claude Code, Codex, or
any coding agent with the instruction to set it up for you — it'll clone the
repo locally and walk you through the rest.

Full architecture and the rules each pipeline stage follows: [`CORE.md`](CORE.md)
and the `CONTRACT.md` file in each stage folder (`ingest-rss/`, `classify/`,
`qualify-gate/`, etc). `pipeline.py` is the implementation of those contracts —
read `CORE.md` first if you want to understand *why* a stage behaves the way
it does before changing *how*.

---

## If you are an AI agent setting this up for someone

Follow these steps in order. Don't skip the questions — this repo is
useless without knowing what the user actually wants to detect.

1. **Confirm Python 3.9+ is available** (`python3 --version`). No pip installs,
   no virtualenv — `pipeline.py` is stdlib-only on purpose.
2. **Ask the user what they want to detect.** At minimum: what News search
   terms describe their ICP or watch-list (e.g. `"seed funding fintech"`,
   `"Series A healthtech"`, a competitor name, an investor name). Put the
   answer(s) in `config.json` → `news_queries` (a list — add as many as they
   want, one query per line item). EDGAR Form D ingestion needs no
   configuration; it watches all new filings system-wide.
3. **Run it once and show them the output:**
   ```bash
   python3 pipeline.py run-once
   ```
   Then open `artifacts/export/funding_events.csv` and walk them through a
   few rows — company, round, amount, `funding_confidence`, `confidence_why`.
   This is the file their GTM system/CRM should read.
4. **Ask for their listening frequency** — how often should this check for
   new signals? (Common answers: every 6 hours, daily, every 30 minutes if
   they're chasing hot leads.) Set `listening_frequency` in `config.json` to
   whatever they say, then set up automation using **whatever scheduling
   mechanism you have available in this environment** — don't assume any
   specific one. In order of preference:
   - If you (the agent) have your own native recurring/scheduled-task
     capability (a cron-like tool, a scheduled cloud run, etc.), use it to
     run `python3 pipeline.py run-once` on the interval the user gave you.
   - Otherwise, background the built-in loop yourself:
     `nohup python3 pipeline.py listen --every <interval> > listen.log 2>&1 &`
   - Otherwise, add an OS-level cron entry or systemd timer (see
     "Deployment" below) — use this when the process needs to survive a
     reboot and nothing else is watching it.
   Whichever you pick, tell the user what you set up and how to check it's
   still running.
5. **Do not run enrichment automatically.** It costs real money per contact
   and needs a human in the loop to approve spend and pick which companies
   matter (see "Enrichment" below). Mention it's available; don't run it
   unless asked.
6. **Point them at the export file and stop.** Your job is: configured,
   running once successfully, scheduled at their stated frequency, and they
   know where the CSV lives. Don't build anything beyond that unless asked.

---

## Quick start (human-run)

```bash
python3 pipeline.py run-once
```

That's it — no install step, no API keys, no auth. It fetches Google News RSS
for the queries in `config.json`, fetches new SEC Form D filings from EDGAR,
normalizes both into one schema, classifies each as a real operating-company
financing event (vs. a fund raising its own vehicle, a roundup article, a
grant program, etc.), dedupes by company, scores evidence confidence, and
writes `artifacts/export/funding_events.csv`.

Rerunning is safe and cheap — every stage checks what's already on disk and
only processes what's new (see "How dedup works" below).

### Configuration

Edit `config.json`:

```json
{
  "news_queries": ["startup funding"],
  "news_hl": "en-US",
  "news_gl": "US",
  "news_ceid": "US:en",
  "formd_count": 100,
  "listening_frequency": "6h"
}
```

- `news_queries` — one Google News search per list item. Add as many as you
  want; each runs as a separate query per cycle.
- `news_hl` / `news_gl` / `news_ceid` — language/country/edition for Google
  News (defaults to US English; see Google News' own URL params if you want
  another locale).
- `formd_count` — how many recent EDGAR Form D filings to pull per cycle
  (EDGAR's "current filings" feed, type D, all filers).
- `listening_frequency` — documentation only; it's not read by the code.
  It's there so anyone opening this repo (human or agent) can see what
  cadence this deployment is *supposed* to run at, next to the `listen`
  command that actually implements it.

### Run a single stage

Useful for debugging or re-running just one step:

```bash
python3 pipeline.py ingest-rss
python3 pipeline.py ingest-formd
python3 pipeline.py parse-formd
python3 pipeline.py normalize
python3 pipeline.py classify
python3 pipeline.py merge
python3 pipeline.py qualify-gate
python3 pipeline.py confidence
python3 pipeline.py enrich
python3 pipeline.py export
```

`run-once` just calls all ten in order.

### Output

`artifacts/export/funding_events.csv` — one row per capital event that
passed the relevance gate (`fi_relevant: true`). Key columns:

| Column | Meaning |
|---|---|
| `company` | Issuer / company name |
| `capital_event_type` | Always `operating_company_financing` for exported rows (fund raises and non-target filings are gated out — see `qualify-gate/CONTRACT.md`) |
| `round`, `amount` | From the filing (Form D) or parsed from the headline (News) — `null` when not stated, never guessed |
| `funding_confidence` | 0–100, evidence quality only — not an ICP/account score |
| `confidence_why`, `confidence_flags` | Why it scored that way (`rss_only`, `amount_missing`, `possible_duplicate`, ...) |
| `source`, `source_refs` | Where this came from — always traceable back to the original filing/article |
| `enrichment_status` | `skipped` unless you've run enrichment (see below) |

This is the handoff file. Your GTM system reads this CSV; this repo never
computes an `icp_score` or ranks accounts — that's a downstream decision
(see "Boundary with GTM" in `CORE.md`).

### Known gap: News items with no company name in the headline

`normalize` extracts the company name from the headline text only (regex,
no ML model, no network call beyond the RSS fetch itself). When a headline
doesn't put the company name right before a raise verb ("X raises $Y"),
`company` comes back `null` and that item gets filtered out at `merge` (no
key to dedupe on) — it never reaches the export CSV.

The obvious fix — follow the link, read the real article, extract from the
body — doesn't work cheaply here: Google News RSS links
(`news.google.com/rss/articles/...`) aren't real article URLs or plain
redirects. They resolve client-side via an internal, undocumented, signed
Google RPC call that third-party "link decoder" scripts reverse-engineer;
there's no `href`/meta tag anywhere in the page pointing at the real URL.
Building against that means depending on an undocumented internal API that
can break silently, for a feed Google's own copyright notice restricts to
"personal, non-commercial use." The alternative — a paid search API to
resolve the real URL — breaks this pipeline's no-API-key, no-recurring-cost
design.

Left as a documented gap on purpose. If missed coverage turns out to matter,
the cleanest real fix is swapping `ingest-rss` to pull directly from
publisher RSS feeds (TechCrunch, Crunchbase News, EU-Startups, etc.) instead
of Google News — those give real article links with no redirect problem,
still free, and you get the article body when you want it.

### How dedup works

No database, no extra CSV — just the JSON artifacts already on disk:

- `ingest-rss` / `ingest-formd` skip any item whose `source` URL already
  exists in `artifacts/ingest-rss/` or `artifacts/ingest-formd/`.
- `merge` groups everything in `artifacts/classify/` by `company_key`
  (CIK if known, else the company name), so the same company reported by
  five different outlets becomes one event, and a Form D amendment (`D/A`)
  updates its parent event instead of creating a second one.
- Every other stage checks `if the output file already exists, skip it`
  before doing any work — safe to rerun `run-once` as often as you want.

---

## Deployment

Pick whichever fits where you're hosting this. All of them just need
`python3 pipeline.py run-once` to run on a schedule somewhere.

**Simplest — built-in loop, no external scheduler:**
```bash
nohup python3 pipeline.py listen --every 6h > listen.log 2>&1 &
```
Runs forever, sleeping between cycles, until the process is killed. Fine on
a small VM, a container, or a background terminal. Restart it after a reboot
(or wrap it in the systemd unit below so that's automatic).

**systemd (Linux server, survives reboots):**
```ini
# /etc/systemd/system/funding-radar.service
[Unit]
Description=Funding Intelligence Radar
After=network.target

[Service]
WorkingDirectory=/path/to/funding-intelligence-radar
ExecStart=/usr/bin/python3 pipeline.py listen --every 6h
Restart=always

[Install]
WantedBy=multi-user.target
```
```bash
sudo systemctl enable --now funding-radar
```

**Plain OS cron (each run is a separate process, no long-running loop):**
```cron
0 */6 * * * cd /path/to/funding-intelligence-radar && /usr/bin/python3 pipeline.py run-once >> cron.log 2>&1
```

**Any CI/scheduler that supports cron syntax** (GitHub Actions, GitLab CI,
etc.) — add a scheduled workflow that checks out the repo and runs
`python3 pipeline.py run-once`, then commits or uploads
`artifacts/export/funding_events.csv` as an artifact/output. No secrets
needed for the base pipeline (News + EDGAR are both public, unauthenticated
feeds).

**Your coding agent's own scheduler** (Claude Code, Codex, etc.) — if it has
a native recurring-task feature, point it at `python3 pipeline.py run-once`
on your stated listening frequency instead of standing up any of the above.

---

## Listening frequency

"Listening frequency" = how often the pipeline checks News and EDGAR for new
filings/articles. There's no server, no webhook, no push — it's a poll
loop, so the frequency is however often you're willing to run it.

Guidance:
- **News** moves fast; if you're chasing warm leads same-day, 30 min–1 hour
  is reasonable. For general monitoring, 6 hours is plenty.
- **EDGAR Form D** filings post throughout the US business day; daily is
  usually enough unless you're specifically racing other outbound teams to
  be first to a fresh filing, in which case hourly is fine — EDGAR has no
  rate limit that matters at this volume.
- There's no cost to polling more often (both sources are free/public) other
  than noise — set it low if speed matters, high if it doesn't.

Set it in `config.json` (`listening_frequency`, documentation) and pass the
same value to whichever scheduling mechanism you picked above (`--every`,
the cron expression, the systemd timer, etc).

---

## Enrichment (optional, paid, manual)

`enrich` is skipped by default — `pipeline.py` never spends money on its
own. Once you have events in `artifacts/export/funding_events.csv` you care
about, hand the company names to a coding agent with
[Deepline](https://deepline.com) access and ask it to find the founder/owner
name and a work email for the companies you pick. It'll look up the company,
find a decision-maker, run a verified-email waterfall across providers, and
report cost before spending anything — that's a human-approved, per-company
decision, not something this pipeline does unattended.

---

## Repo layout

```
CORE.md                  the pipeline's architecture, principles, and boundary with GTM
pipeline.py               the whole runnable pipeline (stdlib-only)
config.json               your queries + listening frequency
<stage>/CONTRACT.md        one file per stage: what it must/must not do
shared/PACK.md            canonical field definitions used across every stage
artifacts/<stage>/         JSON artifacts per stage (empty until you run it)
artifacts/export/          the final CSV
```

If you want to change *behavior* (e.g. better company-name extraction from
headlines, a different confidence formula, a new EDGAR form type), read the
relevant `CONTRACT.md` first, then edit the matching function in
`pipeline.py`. If you want to change what "in scope" means (ICP, verticals,
geographies), that's a downstream GTM decision by design — see "Boundary
with GTM" in `CORE.md` — don't bake it into `qualify-gate`.
