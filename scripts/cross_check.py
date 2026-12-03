#!/usr/bin/env python3
"""Cross-check pass A (data/work/pass_a.csv) against pass B (data/manual/pass_b.csv) and
build the final outputs:

  data/rates.csv                    one row per school (all 326; unprocessed = pending)
  data/review/disagreements.csv     every compared field where A and B differ
  data/review/sample30.csv          fixed-seed random sample of 30 found schools to spot-check
  data/review/single_reading.csv    found rows where pass A could not read the document at all
                                    (image-only PDF / web page without a parseable rate), so the
                                    published values rest on one reading (pass B)

Rules
  * A school with no pass-B row is `pending` (not yet reviewed).
  * pass B status not_found -> not_found (source_url / notes say what was searched).
  * Where both passes read a field and the values differ -> the school is needs_review, the field is
    left blank in rates.csv, and both values go to disagreements.csv (kind=mismatch).
  * rate_pct read by B but not by A on a text document A should have parsed -> needs_review
    (kind=missing_in_A). On an image-only PDF (extraction_method=vision), a web page or a secondary
    data sheet the parser abstains; such rows are listed in single_reading.csv and held at
    needs_review (review_reason "single reading") until a second independent reading is added to
    data/manual/pass_a_vision.csv (FA_ALLOW_SINGLE=1 publishes them anyway).
  * Other fields read by only one pass are published from that pass (kind=single_pass).
  * pass B may itself set needs_review (ambiguous / stale / conflicting sources).

Safe to re-run at any time; writes are atomic.
"""
import os, random, re
from common import AS_OF, DATA, WORK, read_csv, schools, write_csv

COMPARE = ["rate_pct", "rate_basis", "rate_type", "rate_effective_start", "rate_effective_end", "carry_forward",
           "agreement_date", "superseded_agreement_date", "off_campus_rate_pct", "instruction_rate_pct",
           "other_sponsored_rate_pct"]
OUT = ["unitid", "status", "public_note", "rate_pct", "rate_basis", "rate_type", "rate_effective_start", "rate_effective_end",
       "carry_forward", "agreement_date", "superseded_agreement_date", "off_campus_rate_pct",
       "instruction_rate_pct", "other_sponsored_rate_pct", "comparable", "comparability_note", "source_url",
       "source_type", "extraction_method", "retrieved_date", "notes",
       # extras (after the spec columns)
       "name", "state", "carnegie", "control", "page", "page_url", "organization_on_agreement", "review_reason"]
# A found rate needs two independent readings (CLAUDE.md rule 2). Rows that rest on one reading
# (pass A cannot parse image-only PDFs / web pages) are held at needs_review until a second, independent
# reading is recorded in data/manual/pass_a_vision.csv. Set FA_ALLOW_SINGLE=1 to publish them anyway.
ALLOW_SINGLE = os.environ.get("FA_ALLOW_SINGLE") == "1"


def norm(field, v):
    v = (v or "").strip()
    if field.endswith("_pct") and v:
        try:
            return f"{float(v.rstrip('%')):.2f}"
        except ValueError:
            return v
    return v.lower()


def load(path):
    return {r["unitid"]: r for r in read_csv(path)} if path.exists() else {}


def main():
    a = load(WORK / "pass_a.csv")
    b = load(DATA / "manual" / "pass_b.csv")
    src = load(WORK / "sources.csv")
    rows, dis, single = [], [], []
    for s in schools():
        u = s["unitid"]
        ra, rb, sr = a.get(u, {}), b.get(u), src.get(u, {})
        row = {k: "" for k in OUT}
        row.update({k: s[k] for k in ("unitid", "name", "state", "carnegie", "control")})
        if rb is None:
            row["status"] = "pending"
            rows.append(row)
            continue
        row["retrieved_date"] = rb.get("retrieved_date") or AS_OF
        for k in ("source_url", "page_url", "source_type", "comparable", "comparability_note",
                  "organization_on_agreement", "page", "notes"):
            row[k] = (rb.get(k) or "").strip()
        bstat = rb.get("status", "")
        if bstat == "not_found":
            row["status"] = "not_found"
            row["notes"] = row["notes"] or "no rate agreement or official rate page found"
            rows.append(row)
            continue
        method_b = rb.get("extraction_method") or "text"
        a_read = bool(ra.get("rate_pct"))
        method_a = ra.get("extraction_method") if a_read else ""
        row["extraction_method"] = "/".join(dict.fromkeys(m for m in (method_a, method_b) if m))
        review = bstat == "needs_review"
        reasons = ["flagged by pass B"] if review else []
        # pass A only parses NICRA rate tables; on image-only PDFs, web pages and secondary data
        # sheets (no rate table) it abstains, and the row rests on the single pass-B reading
        a_impossible = method_b == "vision" or (not a_read and (
            sr.get("doc_kind") in ("html", "", None) or re.match(r"no (rate table|text layer)", ra.get("notes", ""))
            or rb.get("source_type") == "web_page"))
        for f in COMPARE:
            va, vb = norm(f, ra.get(f)), norm(f, rb.get(f))
            if va == vb:
                row[f] = (rb.get(f) or "").strip()
                continue
            if va and vb:
                kind, review = "mismatch", True
            elif f == "rate_pct" and vb and not a_impossible:
                kind, review = "missing_in_A", True
            elif f == "rate_pct" and va and not vb:
                kind, review = "missing_in_B", True
            elif f == "rate_pct":
                kind = "single_reading"
                row[f] = (rb.get(f) or "").strip()
            else:
                kind = "single_pass"
                row[f] = (rb.get(f) or ra.get(f) or "").strip()
            if kind == "mismatch":
                row[f] = ""
            if kind in ("mismatch", "missing_in_A", "missing_in_B"):
                reasons.append(f"{f} {kind}")
            if kind != "single_reading" and not (kind == "single_pass" and not a_read):
                dis.append({"unitid": u, "name": s["name"], "field": f, "kind": kind, "pass_a": ra.get(f, ""),
                            "pass_b": rb.get(f, ""), "source_url": row["source_url"], "page": row["page"]})
        if not row["rate_pct"]:
            review = True
            reasons.append("no rate")
        # The second reader can flag a row too (e.g. the period has ended with no
        # carry-forward stated); that holds it just like a pass-B flag.
        if ra.get("status") == "needs_review":
            review = True
            reasons.append("flagged by second reader")
        # Every published rate must link to its source.
        if not row["source_url"]:
            review = True
            reasons.append("no source URL")
        if not review and not a_read:
            single.append({k: row[k] for k in ("unitid", "name", "state", "rate_pct", "source_url", "page",
                                               "extraction_method")})
            if not ALLOW_SINGLE:
                review = True
                reasons.append("single reading (awaiting second independent reading)")
        row["status"] = "needs_review" if review else "found"
        row["review_reason"] = "; ".join(dict.fromkeys(reasons))
        rows.append(row)
    # Schools with several research rates and no institution-wide figure: the
    # user's rule (2026-12-03) is to headline the main campus, mark the school
    # not comparable (unless the override says otherwise, e.g. a split by
    # sponsor rather than campus), and name the other rates in the note. Values come from the
    # agreement, read by pass B and re-checked (see the checked_by column).
    ov_path = DATA / "manual" / "headline_overrides.csv"
    overrides = {r["unitid"]: r for r in read_csv(ov_path)} if ov_path.exists() else {}
    for row in rows:
        ov = overrides.get(row["unitid"])
        if not ov:
            continue
        for k, v in ov.items():
            if k in row and k != "unitid" and v != "":
                row[k] = v
        row["comparable"] = ov.get("comparable") or "no"
        row["status"] = "found"
        row["review_reason"] = ""
    # Decided statuses (e.g. a school that merged away, or a rate whose only
    # source we don't accept): publish no rate, just the explanation.
    st_path = DATA / "manual" / "status_overrides.csv"
    for so in (read_csv(st_path) if st_path.exists() else []):
        for row in rows:
            if row["unitid"] == so["unitid"]:
                for k in COMPARE:
                    row[k] = ""
                row.update(status=so["status"], public_note=so["public_note"], review_reason="")
    write_csv(DATA / "rates.csv", rows, OUT)
    write_csv(DATA / "review" / "disagreements.csv", dis,
              ["unitid", "name", "field", "kind", "pass_a", "pass_b", "source_url", "page"])
    write_csv(DATA / "review" / "single_reading.csv", single,
              ["unitid", "name", "state", "rate_pct", "source_url", "page", "extraction_method"])
    found = sorted([r for r in rows if r["status"] == "found"], key=lambda r: r["unitid"])
    rng = random.Random(20261202)
    sample = rng.sample(found, min(30, len(found)))
    sample.sort(key=lambda r: (r["state"], r["name"]))
    sfields = ["unitid", "name", "state", "carnegie", "rate_pct", "rate_basis", "rate_type", "rate_effective_start",
               "rate_effective_end", "carry_forward", "agreement_date", "comparable", "source_url", "page",
               "extraction_method", "checked_ok", "checker_note"]
    write_csv(DATA / "review" / "sample30.csv", sample, sfields)
    cnt = {}
    for r in rows:
        cnt[(r["status"], r["carnegie"])] = cnt.get((r["status"], r["carnegie"]), 0) + 1
    print("status by tier:", dict(sorted(cnt.items())))
    real = [d for d in dis if d["kind"] not in ("single_pass",)]
    print(f"disagreements: {len(real)} fields in {len({d['unitid'] for d in real})} schools "
          f"(+{len(dis) - len(real)} single-pass fields); single-reading found rows: {len(single)}")


if __name__ == "__main__":
    main()
