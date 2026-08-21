#!/usr/bin/env python3
"""
Funding Intelligence pipeline runner.

Implements the module contracts in CORE.md / */CONTRACT.md as a real,
stdlib-only, runnable CLI. Every stage reads/writes JSON artifacts under
artifacts/<stage>/ exactly as described there; this file is the "how", the
CONTRACT.md files are the "why" and the source of truth if the two disagree.

Usage:
    python3 pipeline.py run-once            # ingest -> ... -> export, once
    python3 pipeline.py listen --every 6h   # run-once forever on an interval
    python3 pipeline.py <stage>             # run a single stage
                                             #   ingest-rss | ingest-formd |
                                             #   parse-formd | normalize |
                                             #   classify | merge |
                                             #   qualify-gate | confidence |
                                             #   export
No third-party dependencies. Python 3.9+.
"""
import argparse
import csv
import difflib
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

REPO = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(REPO, "artifacts")
CONFIG_PATH = os.path.join(REPO, "config.json")
UA = "Mozilla/5.0 (funding-intelligence-radar/1.0)"


def load_config():
    with open(CONFIG_PATH) as f:
        return json.load(f)


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def item_id(*parts):
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:16]


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=2, default=str)
        f.write("\n")


def read_all_json(stage):
    d = os.path.join(ART, stage)
    out = {}
    if not os.path.isdir(d):
        return out
    for fn in sorted(os.listdir(d)):
        if fn.endswith(".json"):
            with open(os.path.join(d, fn)) as f:
                out[fn[:-5]] = json.load(f)
    return out


def already_ingested_sources():
    """source URLs already sitting in ingest-rss/ingest-formd, so reruns don't refetch."""
    seen = set()
    for stage in ("ingest-rss", "ingest-formd"):
        for obj in read_all_json(stage).values():
            if obj.get("source"):
                seen.add(obj["source"])
    return seen


# ---------------------------------------------------------------------------
# ingest-rss: Google News RSS -> artifacts/ingest-rss/{id}.json
# ---------------------------------------------------------------------------
def stage_ingest_rss(cfg):
    fetched_at = datetime.now(timezone.utc).isoformat()
    seen = already_ingested_sources()
    n_new = 0
    for query in cfg["news_queries"]:
        url = (
            "https://news.google.com/rss/search?q="
            + urllib.parse.quote(query)
            + f"&hl={cfg.get('news_hl', 'en-US')}&gl={cfg.get('news_gl', 'US')}"
            + f"&ceid={cfg.get('news_ceid', 'US:en')}"
        )
        data = fetch(url).decode("utf-8", errors="replace")
        items = re.findall(r"<item>(.*?)</item>", data, re.S)
        for it in items:
            title = html.unescape(re.search(r"<title>(.*?)</title>", it, re.S).group(1))
            link = re.search(r"<link>(.*?)</link>", it, re.S).group(1)
            pub = re.search(r"<pubDate>(.*?)</pubDate>", it).group(1)
            src_m = re.search(r'<source url="(.*?)">(.*?)</source>', it, re.S)
            if link in seen:
                continue
            iid = item_id(link)
            write_json(
                os.path.join(ART, "ingest-rss", f"{iid}.json"),
                {
                    "source": link,
                    "source_kind": "rss",
                    "query": query,
                    "fetched_at": fetched_at,
                    "title": title,
                    "pub_date": pub,
                    "source_name": html.unescape(src_m.group(2)) if src_m else None,
                },
            )
            seen.add(link)
            n_new += 1
    print(f"ingest-rss: {n_new} new item(s)")


# ---------------------------------------------------------------------------
# ingest-formd: EDGAR "get current filings" feed (type=D) -> artifacts/ingest-formd/
# ---------------------------------------------------------------------------
def stage_ingest_formd(cfg):
    fetched_at = datetime.now(timezone.utc).isoformat()
    seen = already_ingested_sources()
    url = (
        "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=D"
        f"&company=&dateb=&owner=include&count={cfg.get('formd_count', 100)}&output=atom"
    )
    data = fetch(url).decode("utf-8", errors="replace")
    ns = {"a": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(data)
    n_new = 0
    for entry in root.findall("a:entry", ns):
        title = entry.findtext("a:title", default="", namespaces=ns)
        link_el = entry.find("a:link", ns)
        link = link_el.get("href") if link_el is not None else None
        updated = entry.findtext("a:updated", default=None, namespaces=ns)
        if not link or link in seen:
            continue
        # title looks like: "D - ISSUER NAME (0001234567) (Filer)"
        m = re.match(r"^(D(?:/A)?)\s*-\s*(.+?)\s*\((\d{10})\)", title)
        form_type = m.group(1) if m else ("D/A" if "D/A" in title else "D")
        issuer = m.group(2) if m else title
        cik = m.group(3) if m else None
        accession_m = re.search(r"/(\d{10}-\d{2}-\d{6})-index\.htm", link)
        accession = accession_m.group(1) if accession_m else None
        iid = accession or item_id(link)
        write_json(
            os.path.join(ART, "ingest-formd", f"{iid}.json"),
            {
                "source": link,
                "source_kind": "formd",
                "form_type": form_type,
                "pipeline_lane": "update" if form_type == "D/A" else "new_event",
                "accession": accession,
                "previous_accession": None,
                "cik": cik,
                "issuer": issuer,
                "filing_timestamp": (updated or "")[:10] or None,
            },
        )
        seen.add(link)
        n_new += 1
    print(f"ingest-formd: {n_new} new filing(s)")


# ---------------------------------------------------------------------------
# parse-formd: retrieve the filing index, find the XML, parse it deterministically
# ---------------------------------------------------------------------------
def _xml_text(el, path, ns=None):
    found = el.find(path, ns) if ns else el.find(path)
    return found.text.strip() if found is not None and found.text else None


def parse_formd_xml(xml_bytes):
    root = ET.fromstring(xml_bytes)
    issuer = root.find("primaryIssuer")
    offering = root.find("offeringData")

    related = []
    rp_list = root.find("relatedPersonsList")
    if rp_list is not None:
        for rp in rp_list.findall("relatedPersonInfo"):
            name = rp.find("relatedPersonName")
            rels = [
                r.text for r in rp.findall("relatedPersonRelationshipList/relationship")
                if r.text
            ]
            related.append(
                {
                    "first_name": _xml_text(name, "firstName") if name is not None else None,
                    "last_name": _xml_text(name, "lastName") if name is not None else None,
                    "relationships": rels,
                }
            )

    industry_group = None
    if offering is not None:
        industry_group = _xml_text(offering, "industryGroup/industryGroupType")

    exemptions = []
    if offering is not None:
        exemptions = [
            e.text for e in offering.findall("federalExemptionsExclusions/item") if e.text
        ]

    is_amendment = None
    if offering is not None:
        is_amendment = (_xml_text(offering, "typeOfFiling/newOrAmendment/isAmendment") or "").lower() == "true"

    date_of_first_sale = None
    if offering is not None:
        date_of_first_sale = _xml_text(offering, "typeOfFiling/dateOfFirstSale/value")

    def amt(tag):
        if offering is None:
            return None
        v = _xml_text(offering, f"offeringSalesAmounts/{tag}")
        return v

    return {
        "submission_type": _xml_text(root, "submissionType"),
        "cik": _xml_text(issuer, "cik") if issuer is not None else None,
        "entity_name": _xml_text(issuer, "entityName") if issuer is not None else None,
        "jurisdiction_of_inc": _xml_text(issuer, "jurisdictionOfInc") if issuer is not None else None,
        "entity_type": _xml_text(issuer, "entityType") if issuer is not None else None,
        "related_persons": related,
        "industry_group": industry_group,
        "federal_exemptions": exemptions,
        "is_amendment": is_amendment,
        "date_of_first_sale": date_of_first_sale,
        "total_offering_amount": amt("totalOfferingAmount"),
        "total_amount_sold": amt("totalAmountSold"),
        "total_remaining": amt("totalRemaining"),
    }


def stage_parse_formd(cfg):
    n_ok, n_fail = 0, 0
    for iid, obj in read_all_json("ingest-formd").items():
        out_path = os.path.join(ART, "parse-formd", f"{iid}.json")
        if os.path.exists(out_path):
            continue
        result = {
            "accession": obj.get("accession"),
            "form_type": obj.get("form_type"),
            "pipeline_lane": obj.get("pipeline_lane"),
            "source": obj.get("source"),
            "raw_filing_ref": obj.get("source"),
        }
        try:
            index_html = fetch(obj["source"]).decode("utf-8", errors="replace")
            # EDGAR lists both the raw primary_doc.xml and an XSLT-viewer path
            # (.../xslFormDX01/primary_doc.xml) that also ends in .xml but is
            # not parseable as plain XML -- skip the viewer path.
            xml_candidates = [
                m for m in re.findall(r'href="([^"]+\.xml)"', index_html, re.I)
                if "/xsl" not in m.lower()
            ]
            if not xml_candidates:
                raise ValueError("no raw .xml link found on filing index page")
            xml_url = xml_candidates[0]
            if xml_url.startswith("/"):
                xml_url = "https://www.sec.gov" + xml_url
            xml_bytes = fetch(xml_url)
            xml_name = f"{iid}.xml"
            with open(os.path.join(ART, "parse-formd", xml_name), "wb") as f:
                f.write(xml_bytes)
            parsed = parse_formd_xml(xml_bytes)
            result.update(parsed)
            result["parse_status"] = "ok"
            result["raw_xml_ref"] = xml_name
            n_ok += 1
        except Exception as e:  # noqa: BLE001 - deliberately broad, this stage must not crash the batch
            result["parse_status"] = "failed"
            result["parse_error"] = str(e)
            n_fail += 1
        write_json(out_path, result)
    print(f"parse-formd: {n_ok} ok, {n_fail} failed")


# ---------------------------------------------------------------------------
# normalize: map one ingest-rss or parse-formd record -> canonical pack fields
# ---------------------------------------------------------------------------
AMOUNT_RE = re.compile(
    r"([$€£]|Rs\.?|₹)\s?([\d,.]+)\s?(million|billion|thousand|[MBK]|crore|cr)?", re.I
)
ROUND_RE = re.compile(
    r"\b(pre-seed|seed|series\s+[a-e]|series\s+[1-9])\b", re.I
)


def extract_amount_text(title):
    m = AMOUNT_RE.search(title)
    if not m:
        return None
    symbol, num, unit = m.groups()
    unit = (unit or "").strip()
    unit_map = {
        "million": "M", "billion": "B", "thousand": "K",
        "m": "M", "b": "B", "k": "K", "crore": "Cr", "cr": "Cr",
    }
    unit_out = unit_map.get(unit.lower(), unit)
    return f"{symbol}{num}{unit_out}"


def extract_round(title):
    m = ROUND_RE.search(title)
    if not m:
        return None
    return m.group(1).title().replace("Series ", "Series ")


# ponytail: regex-only headline NER, no ML model. Ceiling is any title whose
# company name isn't the capitalized run immediately before the raise verb
# (e.g. mid-sentence names, lowercase brand names). Upgrade to an LLM/NER
# pass in classify/CONTRACT.md if coverage on your queries is too thin.
COMPANY_BEFORE_VERB_RE = re.compile(
    r"([A-Z][\w&.\-]*(?:['’][\w]+)?(?:\s[A-Z][\w&.\-]*){0,3})\s+"
    r"(?:has\s+|have\s+)?"
    r"(?:raises?|raised|secures?|secured|lands?|landed|closes?|closed|nets?|netted|bags?|grabs?|scores?)\b",
    re.I,
)


def extract_company(title):
    m = COMPANY_BEFORE_VERB_RE.search(title)
    if not m:
        return None
    name = m.group(1).strip()
    # drop a leading possessive ("Sachin Bansal's fintech Navi" -> keep last run only
    # is already handled by the capitalized-run match); reject 1-letter junk.
    return name if len(name) > 1 else None


def stage_normalize(cfg):
    n = 0
    for iid, obj in read_all_json("ingest-rss").items():
        out_path = os.path.join(ART, "normalize", f"{iid}.json")
        if os.path.exists(out_path):
            continue
        title = obj["title"]
        try:
            announced = datetime.strptime(
                obj["pub_date"], "%a, %d %b %Y %H:%M:%S %Z"
            ).strftime("%Y-%m-%d")
        except ValueError:
            announced = None
        company = extract_company(title)
        write_json(
            out_path,
            {
                "source": obj["source"],
                "source_kind": "rss",
                "form_type": None,
                "pipeline_lane": "new_event",
                "accession": None,
                "previous_accession": None,
                "cik": None,
                "issuer": company,
                "filing_timestamp": None,
                "event_id": None,
                "event_type": None,
                "company": company,
                "legal_name": None,
                "round": extract_round(title),
                "amount": extract_amount_text(title),
                "amount_offered": None,
                "announced": announced,
                "announced_kind": "article",
                "investors": None,
                "capital_event_type": None,
                "title": title,
                "source_name": obj.get("source_name"),
            },
        )
        n += 1

    for iid, obj in read_all_json("parse-formd").items():
        out_path = os.path.join(ART, "normalize", f"{iid}.json")
        if os.path.exists(out_path):
            continue
        is_amendment = obj.get("is_amendment") or obj.get("form_type") == "D/A"
        write_json(
            out_path,
            {
                "source": obj.get("source"),
                "source_kind": "formd",
                "form_type": obj.get("form_type"),
                "pipeline_lane": "update" if is_amendment else "new_event",
                "accession": obj.get("accession"),
                "previous_accession": None,
                "cik": obj.get("cik"),
                "issuer": obj.get("entity_name"),
                "filing_timestamp": None,
                "raw_xml_ref": obj.get("raw_xml_ref"),
                "raw_filing_ref": obj.get("raw_filing_ref"),
                "event_id": None if is_amendment else obj.get("accession"),
                "event_type": "capital_event",
                "company": obj.get("entity_name"),
                "legal_name": obj.get("entity_name"),
                "round": None,
                "amount": obj.get("total_amount_sold"),
                "amount_offered": obj.get("total_offering_amount"),
                "announced": obj.get("date_of_first_sale"),
                "announced_kind": "first_sale" if obj.get("date_of_first_sale") else "filing",
                "investors": obj.get("related_persons"),
                "capital_event_type": None,
                "parse_status": obj.get("parse_status"),
                "industry_group": obj.get("industry_group"),
                "entity_type": obj.get("entity_type"),
            },
        )
        n += 1
    print(f"normalize: {n} new record(s)")


# ---------------------------------------------------------------------------
# classify: rule-based capital_event_type. Headline-only heuristic for News;
# structured XML flags for Form D. Swap the News half for an LLM pass if you
# need better precision than regex/keyword rules give you.
# ponytail: keyword heuristic, ceiling is headline ambiguity -> add an LLM
# classify pass (see CORE.md / classify/CONTRACT.md) when precision matters.
# ---------------------------------------------------------------------------
NON_TARGET_WORDS = re.compile(
    r"\b(weekly|round-?up|daily funding report|podcast|according to|"
    r"biggest|most promising|listicle|top \d+|the \d+|accelerator|"
    r"grant funding|programme|program|competition|opens applications|"
    r"apply now|snapshot|explainer|opinion|advises on|policy|questions over)\b",
    re.I,
)
RAISE_VERB = re.compile(
    r"\b(raises?|raised|secures?|lands?|closes?|nets?|announces? \$)\b", re.I
)
FUND_OF_FUNDS = re.compile(r"\bfund\s+(i{1,3}v?|[0-9]+)\b", re.I)


def classify_news(obj):
    title = obj["title"]
    if NON_TARGET_WORDS.search(title):
        return "other_non_target"
    if FUND_OF_FUNDS.search(title) and RAISE_VERB.search(title):
        return "investment_venture_fund_raise"
    if RAISE_VERB.search(title) and (obj.get("amount") or obj.get("round")):
        return "operating_company_financing"
    if RAISE_VERB.search(title):
        return "operating_company_financing"
    return "unknown_ambiguous"


def classify_formd(obj):
    industry = (obj.get("industry_group") or "").lower()
    if "pooled investment fund" in industry:
        return "pooled_investment_vehicle"
    if not obj.get("industry_group"):
        return "unknown_ambiguous"
    return "operating_company_financing"


def stage_classify(cfg):
    n = 0
    for iid, obj in read_all_json("normalize").items():
        out_path = os.path.join(ART, "classify", f"{iid}.json")
        if os.path.exists(out_path):
            continue
        cet = classify_news(obj) if obj["source_kind"] == "rss" else classify_formd(obj)
        cls = dict(obj)
        cls["capital_event_type"] = cet
        cls["event_type"] = "capital_event" if cet != "other_non_target" else "not_capital_event"
        write_json(out_path, cls)
        n += 1
    print(f"classify: {n} new record(s)")


# ---------------------------------------------------------------------------
# merge: dedupe by company_key; D/A amends the parent event instead of forking a new one
# ---------------------------------------------------------------------------
def company_key(obj):
    if obj.get("cik"):
        return f"cik-{obj['cik']}"
    name = obj.get("company") or obj.get("issuer")
    return slug(name) if name else None


def stage_merge(cfg):
    classified = read_all_json("classify")
    existing = read_all_json("merge")

    groups = {}
    for iid, obj in classified.items():
        key = company_key(obj)
        if not key:
            continue
        groups.setdefault(key, []).append(obj)

    n = 0
    for key, group in groups.items():
        formd_events = [g for g in group if g["source_kind"] == "formd"]
        news_events = [g for g in group if g["source_kind"] == "rss"]

        new_ds = [g for g in formd_events if g.get("pipeline_lane") == "new_event"]
        amendments = [g for g in formd_events if g.get("pipeline_lane") == "update"]

        if new_ds:
            primary = new_ds[-1]
            event_id = primary["event_id"] or primary["accession"]
        elif formd_events:
            event_id = f"formd_{key}_pending"  # amendment with no parent yet: park it
        else:
            primary = news_events[-1]
            event_id = f"news_{key}"

        amounts = {g["amount"] for g in group if g.get("amount")}
        rounds = {g["round"] for g in group if g.get("round")}
        source_refs = list(dict.fromkeys(g["source"] for g in group if g.get("source")))
        primary = (new_ds or formd_events or news_events)[-1]

        merged = {
            "event_id": event_id,
            "company": primary.get("company") or primary.get("issuer"),
            "legal_name": primary.get("legal_name"),
            "company_key": key,
            "cik": primary.get("cik"),
            "round": next(iter(rounds), None),
            "amount": next(iter(amounts), None),
            "amount_offered": primary.get("amount_offered"),
            "investors": primary.get("investors"),
            "announced": min((g["announced"] for g in group if g.get("announced")), default=None),
            "announced_kind": primary.get("announced_kind"),
            "capital_event_type": primary.get("capital_event_type"),
            "event_type": primary.get("event_type"),
            "form_type": primary.get("form_type"),
            "pipeline_lane": "update" if amendments and not new_ds else "new_event",
            "latest_accession": (amendments[-1] if amendments else primary).get("accession"),
            "source": source_refs[0] if source_refs else None,
            "source_kind": primary.get("source_kind"),
            "source_refs": source_refs,
            "possible_duplicate": len(amounts) > 1,
        }
        out_path = os.path.join(ART, "merge", f"{event_id}.json")
        if os.path.exists(out_path):
            with open(out_path) as f:
                prev = json.load(f)
            if prev == merged:
                continue
        write_json(out_path, merged)
        n += 1
    print(f"merge: {n} event(s) written/updated")


# ---------------------------------------------------------------------------
# qualify-gate: is this an in-scope operating-company capital event?
# ---------------------------------------------------------------------------
def stage_qualify_gate(cfg):
    n = 0
    for event_id, m in read_all_json("merge").items():
        out_path = os.path.join(ART, "qualify-gate", f"{event_id}.json")
        if os.path.exists(out_path):
            continue
        cet = m["capital_event_type"]
        if cet == "operating_company_financing":
            fi_relevant, reason = True, "single operating company reporting a capital-raise event"
        elif cet == "investment_venture_fund_raise":
            fi_relevant, reason = False, "investment/venture fund raising its own vehicle, not an operating company"
        elif cet == "pooled_investment_vehicle":
            fi_relevant, reason = False, "pooled investment vehicle, not an operating company"
        else:
            fi_relevant, reason = False, "capital_event_type unresolved (unknown_ambiguous/other_non_target)"
        qg = dict(m)
        qg["fi_relevant"] = fi_relevant
        qg["gate_reason"] = reason
        qg["enrich_eligible"] = fi_relevant and bool(m.get("company"))
        write_json(out_path, qg)
        n += 1
    print(f"qualify-gate: {n} new record(s)")


# ---------------------------------------------------------------------------
# confidence: event-quality score, independent of enrich
# ---------------------------------------------------------------------------
def stage_confidence(cfg):
    n = 0
    for event_id, m in read_all_json("merge").items():
        out_path = os.path.join(ART, "confidence", f"{event_id}.json")
        if os.path.exists(out_path):
            continue
        flags = []
        score = 50
        if m["source_kind"] == "formd":
            score += 20
            if m.get("pipeline_lane") == "update":
                flags.append("amendment_only")
        else:
            flags.append("rss_only")
        n_sources = len(m.get("source_refs") or [])
        if n_sources > 1:
            score += min(15, 5 * (n_sources - 1))
            flags.append("corroborated_multi_source")
        if m.get("amount"):
            score += 10
        else:
            flags.append("amount_missing")
        if m.get("possible_duplicate"):
            flags.append("possible_duplicate")
            score -= 5
        if m["capital_event_type"] != "operating_company_financing":
            flags.append("not_operating_company")
            score -= 10
        score = max(0, min(100, score))
        write_json(
            out_path,
            {
                "event_id": event_id,
                "company": m.get("company"),
                "funding_confidence": score,
                "confidence_why": (
                    f"{n_sources} source(s), amount {'present' if m.get('amount') else 'missing'}, "
                    f"evidence: {m['source_kind']}"
                ),
                "confidence_flags": flags,
            },
        )
        n += 1
    print(f"confidence: {n} new record(s)")


# ---------------------------------------------------------------------------
# enrich: facts only, from vendors. Unattended runs SKIP this stage on purpose
# -- it costs real money and Deepline's own policy requires a human approval
# gate before spend. Run it interactively through your agent when you want it
# (see README "Enrichment" section); this stage just records the skip.
# ---------------------------------------------------------------------------
def stage_enrich(cfg):
    n = 0
    for event_id, qg in read_all_json("qualify-gate").items():
        out_path = os.path.join(ART, "enrich", f"{event_id}.json")
        if os.path.exists(out_path):
            continue
        en = dict(qg)
        en["scoring_inputs"] = {
            "domain": None, "linkedin_url": None, "cik": qg.get("cik"),
            "employees": None, "industry": None, "hq_country": None, "hq_region": None,
            "company_type": None, "enrichment_source": None, "enriched_at": None,
            "enrichment_status": "skipped" if qg["enrich_eligible"] else "skipped",
        }
        write_json(out_path, en)
        n += 1
    print(f"enrich: {n} new record(s) (vendor calls skipped by default; see README)")


# ---------------------------------------------------------------------------
# export: one row per event_id -> artifacts/export/funding_events.csv
# ---------------------------------------------------------------------------
COLS = [
    "event_id", "event_type", "capital_event_type", "form_type", "pipeline_lane",
    "company", "round", "amount", "amount_offered", "announced", "announced_kind",
    "investors", "source", "source_kind", "source_refs", "accession", "latest_accession",
    "company_key", "cik", "fi_relevant", "gate_reason", "funding_confidence",
    "confidence_why", "confidence_flags", "domain", "employees", "industry",
    "hq_country", "hq_region", "enrichment_status", "enrichment_source",
]


def stage_export(cfg):
    qg_all = read_all_json("qualify-gate")
    conf_all = read_all_json("confidence")
    enrich_all = read_all_json("enrich")

    export_path = os.path.join(ART, "export", "funding_events.csv")
    os.makedirs(os.path.dirname(export_path), exist_ok=True)
    n = 0
    with open(export_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for event_id in sorted(qg_all):
            qg = qg_all[event_id]
            if not qg["fi_relevant"]:
                continue
            conf = conf_all.get(event_id, {})
            en = enrich_all.get(event_id, {}).get("scoring_inputs", {})
            w.writerow(
                {
                    "event_id": event_id,
                    "event_type": qg.get("event_type"),
                    "capital_event_type": qg.get("capital_event_type"),
                    "form_type": qg.get("form_type"),
                    "pipeline_lane": qg.get("pipeline_lane"),
                    "company": qg.get("company"),
                    "round": qg.get("round"),
                    "amount": qg.get("amount"),
                    "amount_offered": qg.get("amount_offered"),
                    "announced": qg.get("announced"),
                    "announced_kind": qg.get("announced_kind"),
                    "investors": qg.get("investors"),
                    "source": qg.get("source"),
                    "source_kind": qg.get("source_kind"),
                    "source_refs": "; ".join(qg.get("source_refs") or []),
                    "accession": qg.get("accession"),
                    "latest_accession": qg.get("latest_accession"),
                    "company_key": qg.get("company_key"),
                    "cik": qg.get("cik"),
                    "fi_relevant": qg.get("fi_relevant"),
                    "gate_reason": qg.get("gate_reason"),
                    "funding_confidence": conf.get("funding_confidence"),
                    "confidence_why": conf.get("confidence_why"),
                    "confidence_flags": "; ".join(conf.get("confidence_flags") or []),
                    "domain": en.get("domain"),
                    "employees": en.get("employees"),
                    "industry": en.get("industry"),
                    "hq_country": en.get("hq_country"),
                    "hq_region": en.get("hq_region"),
                    "enrichment_status": en.get("enrichment_status"),
                    "enrichment_source": en.get("enrichment_source"),
                }
            )
            n += 1
    print(f"export: {n} row(s) -> {export_path}")


STAGES = [
    ("ingest-rss", stage_ingest_rss),
    ("ingest-formd", stage_ingest_formd),
    ("parse-formd", stage_parse_formd),
    ("normalize", stage_normalize),
    ("classify", stage_classify),
    ("merge", stage_merge),
    ("qualify-gate", stage_qualify_gate),
    ("confidence", stage_confidence),
    ("enrich", stage_enrich),
    ("export", stage_export),
]
STAGE_MAP = dict(STAGES)


def run_once(cfg):
    for name, fn in STAGES:
        fn(cfg)


def parse_interval(s):
    m = re.match(r"^(\d+)\s*([smhd])$", s.strip().lower())
    if not m:
        raise ValueError(f"bad interval {s!r}, use e.g. 30m, 6h, 1d")
    n, unit = int(m.group(1)), m.group(2)
    return n * {"s": 1, "m": 60, "h": 3600, "d": 86400}[unit]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run-once", help="run every stage once, ingest through export")
    p_listen = sub.add_parser("listen", help="run-once on a repeating interval (the listening frequency)")
    p_listen.add_argument("--every", required=True, help="e.g. 30m, 6h, 1d")
    for name, _ in STAGES:
        sub.add_parser(name, help=f"run only the {name} stage")

    args = ap.parse_args()
    cfg = load_config()

    if args.cmd == "run-once":
        run_once(cfg)
    elif args.cmd == "listen":
        interval = parse_interval(args.every)
        print(f"listening every {args.every} ({interval}s) — Ctrl-C to stop")
        while True:
            run_once(cfg)
            time.sleep(interval)
    else:
        STAGE_MAP[args.cmd](cfg)


if __name__ == "__main__":
    main()
