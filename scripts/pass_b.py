#!/usr/bin/env python3
"""Record pass B (manual reading) results in data/manual/pass_b.csv (upsert by unitid).

Pass B is a person/agent reading the cached source document directly (show_doc.py --compact
for text PDFs and web pages, or the rendered PDF pages for image-only PDFs) WITHOUT looking at
pass A's parsed values.

Usage:
  python3 scripts/pass_b.py set <unitid> key=value [key=value ...]
  python3 scripts/pass_b.py show <unitid>
  python3 scripts/pass_b.py todo [STATE ...]      # schools with no pass-B row yet

Defaults filled on `set`: source_url / page_url / source_type from data/work/sources.csv,
retrieved_date = AS_OF, extraction_method = text.
Dates are ISO (YYYY-MM-DD); rates are plain numbers (55.5, not 55.5%).

Convention for an expired period that continues "PROV ... Until Amended": rate_type and
rate_effective_start/end describe the last fixed/predetermined row whose period has ended, and
carry_forward=yes. A provisional row with its own explicit end date (e.g. ONR one-year PROV) is
rate_type=provisional with those dates and carry_forward=no.
"""
import fcntl
import sys
from common import AS_OF, DATA, WORK, read_csv, schools, write_csv

PATH = DATA / "manual" / "pass_b.csv"
FIELDS = ["unitid", "status", "rate_pct", "rate_basis", "rate_type", "rate_effective_start", "rate_effective_end",
          "carry_forward", "agreement_date", "superseded_agreement_date", "off_campus_rate_pct",
          "instruction_rate_pct", "other_sponsored_rate_pct", "comparable", "comparability_note",
          "organization_on_agreement", "source_url", "page_url", "source_type", "page", "extraction_method",
          "retrieved_date", "notes"]


def load():
    return {r["unitid"]: r for r in read_csv(PATH)} if PATH.exists() else {}


def source_type(src):
    u = src.get("source_url", "")
    if "fdpclearinghouse.org/file" in u:
        return "fdp_upload"
    if src.get("doc_kind") == "pdf":
        return "nicra_pdf"
    return "web_page" if u else ""


def main(argv):
    cmd = argv[0]
    rows = load()
    if cmd == "set":
        u = argv[1]
        src = {r["unitid"]: r for r in read_csv(WORK / "sources.csv")}.get(u, {})
        row = rows.get(u) or {k: "" for k in FIELDS}
        row["unitid"] = u
        for kv in argv[2:]:
            k, v = kv.split("=", 1)
            if k not in FIELDS:
                sys.exit(f"unknown field {k}")
            row[k] = v
        row["source_url"] = row["source_url"] or src.get("source_url", "")
        row["page_url"] = row["page_url"] or src.get("page_url", "")
        row["source_type"] = row["source_type"] or source_type({**src, "source_url": row["source_url"]})
        row["retrieved_date"] = row["retrieved_date"] or AS_OF
        if row["status"] != "not_found":
            row["extraction_method"] = row["extraction_method"] or "text"
        rows[u] = row
        write_csv(PATH, sorted(rows.values(), key=lambda r: r["unitid"]), FIELDS)
        print(f"{u}: {row['status']} {row['rate_pct']}")
    elif cmd == "show":
        print(rows.get(argv[1]))
    elif cmd == "todo":
        states = set(argv[1:])
        for s in schools():
            if s["unitid"] not in rows and (not states or s["state"] in states):
                print(s["unitid"], s["state"], s["carnegie"], s["name"])


if __name__ == "__main__":
    # Several agents record pass B in parallel: hold an exclusive lock across
    # the read-modify-write so no one's row is lost.
    PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(PATH.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        main(sys.argv[1:])
