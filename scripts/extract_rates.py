#!/usr/bin/env python3
"""Pass A: scripted extraction of the top-line F&A rate from each cached source document.

Reads data/work/sources.csv and .cache/docs/<unitid>.{pdf,html}; runs `pdftotext -layout`
and parses the Section I rate table of an HHS "Colleges and Universities Rate Agreement"
(also the ONR "Negotiation Agreement" row style and plain web pages that state a rate).
Writes data/work/pass_a.csv. Image-only PDFs have no text layer; for those pass A is
read visually and recorded by hand in data/manual/pass_a_vision.csv (merged here).

Selection rules (see docs/PIPELINE.md):
  * headline = on-campus "Organized Research" row (or on-campus "All Programs"/"Research"
    when the agreement has no separate OR row); DoD-only / VA / named sub-unit rows skipped.
  * the row whose effective period contains AS_OF; if every predetermined/fixed period has
    ended and there is a "PROV ... Until Amended" row, the latest-ending row is carried
    forward (carry_forward=yes).
Never invents a value: anything the parser cannot read is left blank.
"""
import re, sys
from datetime import date
from common import AS_OF, DATA, DOCS, WORK, pdftotext, read_csv, write_csv

FIELDS = ["unitid", "status", "rate_pct", "rate_basis", "rate_type", "rate_effective_start", "rate_effective_end",
          "carry_forward", "agreement_date", "superseded_agreement_date", "off_campus_rate_pct",
          "instruction_rate_pct", "other_sponsored_rate_pct", "page", "extraction_method", "notes"]

MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
                                            "nov", "dec"])}
D = r"\d{1,2}\s?/\s?\d{1,2}\s?/\s?\d{2,4}"
TYPE = r"(PRED(?:ETERMINED)?|PROV(?:ISIONAL)?|FIXED|FINAL|FIX)\.?"
ROW = re.compile(r"^\s*" + TYPE + r"\s+(" + D + r")\s+(" + D + r"|until(?:\s+amended|\s+further\s+notice)?)\s*"
                 r"(\d{1,3}(?:\.\d{1,3})?)?\s*%?\s*(.*)$", re.I)
TYPE_NAME = {"PRED": "predetermined", "PROV": "provisional", "FIXED": "fixed", "FIX": "fixed", "FINAL": "final"}


def clean(t):
    t = t.replace("ﬀ", "ff").replace("ﬁ", "fi").replace("ﬂ", "fl").replace("ﬃ", "ffi")
    t = t.replace("–", "-").replace("—", "-").replace("\xa0", " ")
    # OCR spaced digits: "0 2 / 0 2 / 2 0 2 3" -> "02/02/2023"
    t = re.sub(r"(?<!\d)(\d) (\d) ?/ ?(\d) (\d) ?/ ?(\d) (\d) (\d) (\d)(?!\d)", r"\1\2/\3\4/\5\6\7\8", t)
    t = re.sub(r"(?<=\d) \.(?=\d{2}\b)", ".", t)  # "44 .50" -> "44.50"
    return t


def iso(s):
    """'07/01/2024' or '7/1/24' or 'June 17, 2026' -> '2024-07-01'; '' if unparseable."""
    if not s:
        return ""
    s = s.strip().replace(" ", "")
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{2,4})$", s)
    if m:
        mo, d, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        y = y + 2000 if y < 100 else y
    else:
        m = re.match(r"([A-Za-z]{3})[a-z]*\.?(\d{1,2}),?(\d{4})$", s)
        if not m or m.group(1).lower() not in MONTHS:
            return ""
        mo, d, y = MONTHS[m.group(1).lower()], int(m.group(2)), int(m.group(3))
    if not 1990 <= y <= 2100:  # OCR noise such as "0202"
        return ""
    try:
        return date(y, mo, d).isoformat()
    except ValueError:
        return ""


def header_dates(raw):
    """agreement date and preceding-agreement date from the NICRA header."""
    t = re.sub(r"\s+", " ", raw[:6000])
    ad = ""
    t = re.sub(r"\[?\s*Supersedes[^\]]{0,80}\]?", " ", t)  # ONR "[Supersedes Agreement Dated: ...]"
    for pat in (r"Agreement Dated\s*:\s*([A-Z][a-z]+\.? \d{1,2}, ?\d{4}|" + D + ")",
                r"\bDATE\s*:\s*(" + D + ")", r"Agreement Date\s*:?\s*([A-Z][a-z]+\.? \d{1,2}, ?\d{4}|" + D + ")",
                r"\bDate\s*:\s*([A-Z][a-z]+\.? \d{1,2}, ?\d{4})"):
        m = re.search(pat, t, re.I)
        if m:
            ad = iso(m.group(1))
            if ad:
                break
    pd = ""
    m = re.search(r"preceding\s+agreement\s+(?:was\s+)?dated\s*:?\s*(" + D + r"|[A-Z][a-z]+\.? \d{1,2}, ?\d{4})",
                  t, re.I)
    if not m:  # two-column layout splits "The preceding agreement" ... "was dated X"
        m = re.search(r"FILING REF\.?:?.{0,200}?dated\s*:?\s*(" + D + r"|[A-Z][a-z]+\.? \d{1,2}, ?\d{4})", t, re.I)
    if m:
        pd = iso(m.group(1))
    return ad, pd


def parse_rows(text):
    lines = text.split("\n")
    rows = []
    for i, ln in enumerate(lines):
        m = ROW.match(ln)
        if not m:
            continue
        typ = _tkey(m.group(1))
        start, end, rate, rest = m.group(2), m.group(3), m.group(4), m.group(5)
        nxt = []
        if re.search(r"(organized|\borg\.?|other sponsored|other|sponsored|all)\s*$", rest.strip(), re.I):
            for j in range(i + 1, min(i + 3, len(lines))):  # label obviously cut mid-phrase
                if lines[j].strip():
                    if not ROW.match(lines[j]):
                        nxt.append(lines[j].strip())
                    break
        for j in range(i + 1, min(i + 3, len(lines))):  # wrapped label continuation
            if nxt:
                break
            ln2 = lines[j]
            if ROW.match(ln2) or not ln2.strip() or re.match(r"^\s*\(?[A-Z]\)|^\s*\*|^\s*BASE", ln2):
                break
            # a wrapped line sitting directly above the next row belongs to that row
            if j + 1 < len(lines) and ROW.match(lines[j + 1]):
                break
            if len(ln2) - len(ln2.lstrip()) >= 25:
                nxt.append(ln2.strip())
        prev = ""
        if i > 0 and not ROW.match(lines[i - 1]) and len(lines[i - 1]) - len(lines[i - 1].lstrip()) >= 40:
            prev = lines[i - 1].strip()
        label = " ".join([rest.strip()] + nxt)
        if prev and not re.search(r"research|instruction|sponsored|all programs", rest, re.I):
            label = prev + " " + label
        rows.append({"type": typ, "start": iso(start), "end": "" if re.match(r"until", end, re.I) else iso(end),
                     "until_amended": bool(re.match(r"until", end, re.I)),
                     "rate": rate or "", "loc": rest.strip(), "label": label, "prev": prev, "line": i})
    return rows


def _tkey(s):
    s = re.sub(r"[^A-Za-z]", "", s).upper()
    for k in ("PRED", "PROV", "FIXED", "FINAL", "FIX"):
        if s.startswith(k):
            return k
    return "PRED"


SUBUNIT = re.compile(r"\bDO[DO]\b|defense|\bVA\b|VA@|veteran|hospital|\bCMHC\b|marine|station|institute|"
                     r"laboratory|\blab\b|center|centre|scripps|\bARL\b|\bAPL\b|clinical|extension|"
                     r"\(?\b[A-Z]\)?\s*$|\d\s*$|agricultur|experiment|IPA|\bfoundation", re.I)


def classify(r):
    lab = r["label"]
    on = re.search(r"\bon[\s-]*campus\b|\bon[\s-]*site\b", lab, re.I)
    off = re.search(r"\boff[\s-]*campus\b|\boff[\s-]*site\b", lab, re.I)
    lab = re.sub(r"\borg(?:anized)?\.?\s*res(?:earch|\.|\b)", "organized research", lab, flags=re.I)
    if re.search(r"organized\s+research|\bresearch\b", lab, re.I) and not re.search(r"instruction", lab, re.I) \
            or re.search(r"all\s+prog(?:rams|\.)", lab, re.I):
        kind = "research" if not re.search(r"all\s+prog(?:rams|\.)", lab, re.I) or re.search(r"research", lab, re.I) \
            else "allprog"
    elif re.search(r"instruction", lab, re.I) and re.search(r"research", lab, re.I):
        kind = "allprog"
    elif re.search(r"instruction", lab, re.I):
        kind = "instruction"
    elif re.search(r"other\s+sponsored", lab, re.I):
        kind = "osa"
    else:
        kind = "other"
    if re.search(r"research.*instruction|instruction.*research|all\s+prog(?:rams|\.)", lab, re.I) \
            and kind == "research":
        kind = "allprog"
    where = "on" if on else ("off" if off else "")
    return where, kind


def is_clean_label(r):
    """True when the row is the plain institution-wide rate (no DoD / VA / sub-unit qualifier)."""
    lab = re.sub(r"\(\s*[A-Za-z1-9]\s*\)|\*|%", "", r["label"])
    lab = re.sub(r"\bexc(?:ept|l)?\.?\s*DO[DO]\b\.?\s*\w*\.?", "", lab, flags=re.I)
    lab = re.sub(r"\b(on|off)[\s-]*(campus|site)\b", "", lab, flags=re.I)
    lab = re.sub(r"organized research|other sponsored (?:activities|activity|programs)|\bOSP\b|\bOSA\b|/|all prog(?:rams|\.)?|instruction|research|"
                 r"and|,|\s|\.|\d$|^\d", " ", lab, flags=re.I)
    plain = re.sub(r"\bexc(?:ept|l)?\.?\s*DO[DO]\b\.?\s*\w*\.?", "", r["label"], flags=re.I)
    return not re.search(r"\bDO[DO]\b|defense|\bVA\b|VA@|CMHC|contract", plain, re.I) and \
        len(lab.strip()) < 3


def pick(rows, where, kinds, as_of=AS_OF):
    cand = [r for r in rows if r["rate"] and classify(r)[0] == where and classify(r)[1] in kinds]
    if not cand:
        return None, False, ""
    clean_c = [r for r in cand if is_clean_label(r)]
    note = ""
    if clean_c:
        cand = clean_c
    else:
        note = "headline row has a qualifier: " + cand[0]["label"][:80]
    # rows in effect on as_of; an open-ended "PROV ... Until Amended" row is a carry-forward marker,
    # not the headline (convention: report the last ended period and carry_forward=yes)
    cur = [r for r in cand if r["start"] and r["start"] <= as_of and r["end"] and r["end"] >= as_of
           and r["type"] != "FINAL"]
    if cur:
        cur.sort(key=lambda r: (r["type"] == "PROV", r["start"]), reverse=False)
        best = sorted(cur, key=lambda r: (r["type"] == "PROV", -int(r["start"].replace("-", ""))))[0]
        return best, False, note
    ended = [r for r in cand if r["end"] and r["end"] < as_of]
    if not ended:
        future = sorted([r for r in cand if r["start"] > as_of], key=lambda r: r["start"])
        return (future[0] if future else None), False, (note + "; period starts after as-of date").strip("; ")
    last = max(ended, key=lambda r: (r["end"], r["type"] != "FINAL"))
    carry = any(r["until_amended"] and r["start"] and r["start"] > last["end"] for r in rows)
    return last, carry, note


def basis(text):
    """Distribution base of the F&A rates: the first BASE paragraph that is not the fringe-benefit base."""
    t = re.sub(r"\s+", " ", text)
    for m in re.finditer(r"\bBASES?\b", t):
        before = t[max(0, m.start() - 60):m.start()].lower()
        if "fringe" in before or "description of" in before:
            continue
        seg = t[m.end():m.end() + 600].lower()
        if re.search(r"modified total direct cost", seg[:450]):
            return "MTDC"
        if re.search(r"total direct costs?,? (excluding|less|exclusive)", seg[:300]):
            return "TDC-minus"
        if re.search(r"^\W{0,10}(direct )?salaries and wages", seg):
            return "S&W"
    return ""


def extract_pdf(path):
    raw = clean(pdftotext(path, layout=False))
    lay = clean(pdftotext(path, layout=True))
    out = {}
    if len(re.sub(r"\s", "", lay)) < 200:
        return out, "no text layer (image-only PDF)"
    if not any(ROW.match(x) for x in lay.split("\n")):
        vals, note = single_rate(lay)
        return vals, "no rate table; " + note
    ad, pd = header_dates(raw)
    rows = parse_rows(lay)
    best, carry, note = pick(rows, "on", {"research"})
    if not best:
        best, carry, note2 = pick(rows, "on", {"allprog"})
        note = "all-programs rate" + ("; " + note2 if note2 else "")
    if not best:
        return out, "no on-campus research row parsed"
    page = lay[:lay.find("\n".join(lay.split("\n")[best["line"]:best["line"] + 1]))].count("\f") + 1
    out.update(rate_pct=_num(best["rate"]), rate_type=TYPE_NAME[best["type"]], rate_effective_start=best["start"],
               rate_effective_end=best["end"], carry_forward="yes" if carry else "no", agreement_date=ad,
               superseded_agreement_date=pd, rate_basis=basis(lay), page=str(page))
    for key, where, kinds in (("off_campus_rate_pct", "off", {"research", "allprog"}),
                              ("instruction_rate_pct", "on", {"instruction"}), ("other_sponsored_rate_pct", "on", {"osa"})):
        r, _, _ = pick(rows, where, kinds)
        out[key] = _num(r["rate"]) if r and _period_match(r, best) else ""
    return out, note


def _period_match(r, best):
    return r["end"] == best["end"] or (r["start"] <= (best["start"] or "") and (r["end"] >= (best["end"] or "9") or r["until_amended"]))


def _num(s):
    try:
        v = float(s)
    except (TypeError, ValueError):
        return ""
    return f"{v:.2f}".rstrip("0").rstrip(".") if v else ""


def extract_html(path):
    """Web pages: report a rate only when exactly one distinct on-campus research % is stated."""
    import html as h
    t = path.read_text(errors="replace")
    t = re.sub(r"<(script|style)\b.*?</\1>", " ", t, flags=re.S | re.I)
    t = h.unescape(re.sub(r"<[^>]+>", " ", t))
    return single_rate(t)


def single_rate(t):
    t = re.sub(r"\s+", " ", t)
    # only a percentage directly labelled as the on-campus (organized) research rate
    hits = [m.group(1) for m in re.finditer(
        r"(?:organized research|on[\s-]*campus research|research[\s(-]{0,3}on[\s-]*campus)"
        r"[^%\d]{0,25}?(\d{2}(?:\.\d{1,2})?)\s*%", t, re.I)
        if not re.search(r"(other than|except|excluding)\s*$", t[max(0, m.start() - 15):m.start()], re.I)]
    vals = sorted(set(_num(v) for v in hits))
    if len(vals) == 1:
        return {"rate_pct": vals[0]}, "single on-campus research % on page"
    return {}, f"web page: {len(vals)} distinct research % values ({', '.join(vals[:6])})"


def main():
    srcs = read_csv(WORK / "sources.csv")
    vision = {}
    vp = DATA / "manual" / "pass_a_vision.csv"
    if vp.exists():
        vision = {r["unitid"]: r for r in read_csv(vp)}
    out = []
    for s in srcs:
        u = s["unitid"]
        row = {k: "" for k in FIELDS}
        row["unitid"] = u
        if u in vision:
            row.update({k: v for k, v in vision[u].items() if k in FIELDS})
            row["extraction_method"] = vision[u].get("extraction_method") or "vision"
            row["notes"] = ("second independent reading; " + vision[u].get("notes", "")).strip("; ")
        elif s["doc_kind"] == "pdf":
            vals, note = extract_pdf(DOCS / s["doc_path"])
            row.update(vals)
            row["notes"] = note
            row["extraction_method"] = "text"
        elif s["doc_kind"] == "html":
            vals, note = extract_html(DOCS / s["doc_path"])
            row.update(vals)
            row["notes"] = note
            row["extraction_method"] = "text"
        row["status"] = row.get("status") or ("found" if row.get("rate_pct") else "not_found")
        out.append(row)
    write_csv(WORK / "pass_a.csv", out, FIELDS)
    print(f"pass A: {sum(r['status']=='found' for r in out)} with a rate / {len(out)}")


if __name__ == "__main__":
    main()
