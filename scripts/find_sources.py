#!/usr/bin/env python3
"""Find and cache the negotiated F&A rate agreement for every school in data/schools.csv.

Stages (each re-runnable; network responses are cached under .cache/):

  fdp     Download the FDP Expanded Clearinghouse profile list and every profile page;
          parse EIN / UEI / IPEDS id / F&A-agreement link / sponsored-programs link;
          match profiles to schools (UEI, EIN, IPEDS id, exact name, then hand overrides
          in data/manual/fdp_overrides.csv). Writes data/work/fdp.csv.
  fetch   For every school, pick the candidate source URL in priority order:
            1. data/manual/sources.csv (hand-curated: rate page / agreement URL found by
               browsing the research office's site or a targeted web search)
            2. the FDP profile's F&A-agreement field
          download it; if it is an HTML page, follow links that look like a rate
          agreement (PDF). The chosen document is copied to .cache/docs/<unitid>.<ext>.
          Writes data/work/sources.csv.

Usage: python3 scripts/find_sources.py [fdp] [fetch]
"""
import html, re, sys, urllib.parse
from common import (DATA, DOCS, WORK, fetch, is_pdf, norm_name, pdftotext, read_csv,
                    schools, write_csv)

FDP = "https://fdpclearinghouse.org"
MANUAL = DATA / "manual"


def strip_tags(t):
    t = re.sub(r"<(script|style)\b.*?</\1>", " ", t, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def field_after(text, label, stop):
    m = re.search(re.escape(label) + r"\s*(.*?)\s*" + stop, text)
    return m.group(1).strip() if m else ""


def parse_profile(pid):
    st, _, body, _ = fetch(f"{FDP}/organizations/{pid}")
    if st != 200:
        return None
    raw = body.decode("utf-8", "replace")
    text = strip_tags(raw)
    out = {"fdp_id": pid}
    out["fdp_name"] = field_after(text, "Legal Entity Name", "Common Name")
    out["fdp_ein"] = re.sub(r"\D", "", field_after(text, "EIN", "Federal/SAM.gov UEI"))[:9]
    out["fdp_uei"] = field_after(text, "Federal/SAM.gov UEI", r"(Is entity|IRS)")[:12]
    ipeds = re.search(r"Integrated Postsecondary Education Data System \(IPEDS\) Number\s*(\S+)", text)
    out["fdp_ipeds"] = ipeds.group(1) if ipeds and ipeds.group(1).isdigit() else ""
    osp = re.search(r"Office of Sponsored Programs \(or equivalent\) website\s*(\S+)", text)
    out["fdp_osp_url"] = osp.group(1) if osp and osp.group(1).startswith("http") else ""
    # F&A agreement field: first href inside the block after the label
    i = raw.find("Most Recent Negotiated Facilities &amp; Administrative")
    link = ""
    if i >= 0:
        j = raw.find("Most Recent Negotiated Fringe", i)
        m = re.search(r'href="([^"]+)"', raw[i:j if j > 0 else i + 3000])
        link = html.unescape(m.group(1)) if m else ""
        if not link:  # plain-text URL
            m = re.search(r"(https?://\S+?)[\s<]", raw[i:j if j > 0 else i + 3000])
            link = m.group(1) if m else ""
    out["fdp_fa_link"] = link
    return out


def stage_fdp():
    st, _, body, _ = fetch(f"{FDP}/download-profile-list")
    import csv, io
    plist = [r for r in csv.DictReader(io.StringIO(body.decode("utf-8-sig", "replace"))) if r["name"]]
    profiles = []
    for n, r in enumerate(plist):
        p = parse_profile(r["id"])
        if p:
            p["fdp_list_name"], p["fdp_common_name"] = r["name"], r["common_name"]
            p["fdp_uei"] = p["fdp_uei"] or r["uei"]
            profiles.append(p)
        if n % 50 == 0:
            print(f"  profiles {n}/{len(plist)}", file=sys.stderr)
    write_csv(WORK / "fdp_profiles.csv", profiles, list(profiles[0].keys()))

    overrides = {}
    ov = MANUAL / "fdp_overrides.csv"
    if ov.exists():
        overrides = {r["unitid"]: r["fdp_id"] for r in read_csv(ov)}
    by = {"uei": {}, "ein": {}, "ipeds": {}, "name": {}}
    for p in profiles:
        if p["fdp_uei"]: by["uei"].setdefault(p["fdp_uei"].upper(), []).append(p)
        if p["fdp_ein"]: by["ein"].setdefault(p["fdp_ein"], []).append(p)
        if p["fdp_ipeds"]: by["ipeds"].setdefault(p["fdp_ipeds"], []).append(p)
        for nm in (p["fdp_list_name"], p["fdp_common_name"], p["fdp_name"]):
            if nm: by["name"].setdefault(norm_name(nm), []).append(p)
    pid = {p["fdp_id"]: p for p in profiles}
    rows = []
    for s in schools():
        match, how = None, ""
        if s["unitid"] in overrides:
            match, how = pid.get(overrides[s["unitid"]]), "override"
        for key, val in (("ipeds", s["unitid"]), ("uei", s["uei"].upper()), ("name", norm_name(s["name"])),
                         ("ein", s["ein"][:9])):
            if match or not val:
                continue
            c = by[key].get(val, [])
            if len(c) == 1:
                match, how = c[0], key
        row = {"unitid": s["unitid"], "name": s["name"], "match": how}
        if match and overrides.get(s["unitid"]) != "none":
            row.update(match)
        else:
            row["match"] = ""
        rows.append(row)
    fields = ["unitid", "name", "match", "fdp_id", "fdp_name", "fdp_list_name", "fdp_ein", "fdp_uei",
              "fdp_ipeds", "fdp_osp_url", "fdp_fa_link"]
    write_csv(WORK / "fdp.csv", rows, fields)
    print(f"fdp: matched {sum(1 for r in rows if r['match'])}/{len(rows)}")


# ---------------------------------------------------------------- fetch stage

LINK_WORDS = re.compile(r"(rate[\s_-]*agree|nicra|f\s*&(amp;)?\s*a|f-and-a|fanda|facilities[\s_-]*and[\s_-]*admin|"
                        r"indirect[\s_-]*cost|idc|negotiat|fa[\s_-]*rate|f%26a)", re.I)
FRINGE_ONLY = re.compile(r"fringe|benefit", re.I)


def gdrive_direct(url):
    m = re.search(r"drive\.google\.com/file/d/([^/]+)", url) or re.search(r"[?&]id=([^&]+)", url)
    if "drive.google.com" in url and m:
        return f"https://drive.google.com/uc?export=download&id={m.group(1)}"
    m = re.search(r"https://([\w.-]*box\.com)/(?:s|v)/(\w+)", url)
    if m:
        return f"https://{m.group(1)}/shared/static/{m.group(2)}.pdf"
    m = re.search(r"https://(\w+)\.app\.box\.com/embed/s/(\w+)", url)
    if m:
        return f"https://{m.group(1)}.app.box.com/shared/static/{m.group(2)}.pdf"
    return url


def _latest_year(text):
    """Largest year mentioned in a link (2019, FY27, FY2026, 06-30-25 ...); 0 if none."""
    ys = [int(y) for y in re.findall(r"(?<!\d)(20[0-3]\d)(?!\d)", text)]
    ys += [2000 + int(y) for y in re.findall(r"FY\s*-?(\d{2})(?!\d)", text, re.I)]
    return max(ys) if ys else 0


def pdf_links(page_url, body):
    """Links on an HTML page that look like a rate agreement, best first."""
    t = body.decode("utf-8", "replace")
    out = []
    for m in re.finditer(r'<a\b[^>]*href\s*=\s*["\']([^"\']+)["\'][^>]*>(.*?)</a>', t, re.S | re.I):
        href, label = html.unescape(m.group(1)), strip_tags(m.group(2))
        full = urllib.parse.urljoin(page_url, href)
        blob = href + " " + label
        if not LINK_WORDS.search(blob):
            continue
        score = 0
        if re.search(r"\.pdf", href, re.I): score += 3
        if re.search(r"rate[\s_-]*agree|nicra", blob, re.I): score += 3
        if re.search(r"f\s*&\s*a|f%26a|facilities|indirect|idc", blob, re.I): score += 2
        if FRINGE_ONLY.search(blob) and not re.search(r"f\s*&\s*a|f%26a|facilities|indirect", blob, re.I): score -= 4
        if re.search(r"20(2[4-9])", blob): score += 1
        if re.search(r"supersed|archive|histor", blob, re.I): score -= 3
        y = _latest_year(blob)
        score += 3 if y >= 2024 else 1 if y >= 2022 else -3 if 0 < y < 2020 else 0
        out.append((score, full, label, y))
    # best score first; among equals, the most recent year named in the link (newest agreement)
    out.sort(key=lambda x: (-x[0], -x[3]))
    seen, res = set(), []
    for sc, u, lab, _ in out:
        if u not in seen and sc > 0:
            seen.add(u); res.append((sc, u, lab))
    return res


def is_error_page(body):
    """Soft-404s: sites that answer 200 with a 'page not found' page."""
    head = body[:4000].decode("utf-8", "replace").lower()
    m = re.search(r"<title>(.*?)</title>", head, re.S)
    return bool(m and re.search(r"not found|404|error|access denied|forbidden", m.group(1)))


def save_doc(unitid, body, ctype):
    DOCS.mkdir(parents=True, exist_ok=True)
    ext = "pdf" if is_pdf(body) else "html"
    for old in DOCS.glob(f"{unitid}.*"):
        if old.suffix in (".pdf", ".html"):
            old.unlink()
    p = DOCS / f"{unitid}.{ext}"
    p.write_bytes(body)
    return p


def stage_fetch(only=None):
    fdp = {r["unitid"]: r for r in read_csv(WORK / "fdp.csv")}
    manual = {}
    mp = MANUAL / "sources.csv"
    if mp.exists():
        for r in read_csv(mp):
            manual[r["unitid"]] = r
    prev = {}
    if (WORK / "sources.csv").exists():
        prev = {r["unitid"]: r for r in read_csv(WORK / "sources.csv")}
    rows = []
    for s in schools():
        u = s["unitid"]
        if only and u not in only:
            if u in prev:
                rows.append(prev[u]); continue
        f = fdp.get(u, {})
        m = manual.get(u, {})
        row = {"unitid": u, "name": s["name"], "fdp_id": f.get("fdp_id", ""), "fdp_fa_link": f.get("fdp_fa_link", ""),
               "candidate_url": "", "candidate_from": "", "source_url": "", "page_url": "", "http": "",
               "doc_kind": "", "doc_path": "", "text_chars": "", "note": m.get("note", "")}
        if m.get("status") == "not_found":
            row["candidate_from"] = "manual:not_found"
            rows.append(row); continue
        cand = [(m["url"], "manual")] if m.get("url") else []
        if f.get("fdp_fa_link"):
            cand.append((f["fdp_fa_link"], "fdp"))
        for url, src in cand:
            row["candidate_url"], row["candidate_from"] = url, src
            st, ctype, body, final = fetch(gdrive_direct(url))
            row["http"] = st
            if st == 200 and is_pdf(body):
                p = save_doc(u, body, ctype)
                row.update(source_url=url, doc_kind="pdf", doc_path=p.name)
                break
            if st == 200 and body and m.get("doc") != "page" and src != "manual-page":
                links = pdf_links(final, body)
                got = False
                for sc, lu, lab in links[:4]:
                    st2, ct2, b2, f2 = fetch(gdrive_direct(lu))
                    if st2 == 200 and is_pdf(b2) and not (FRINGE_ONLY.search(lu + lab) and sc < 5):
                        p = save_doc(u, b2, ct2)
                        row.update(source_url=lu, page_url=url, doc_kind="pdf", doc_path=p.name)
                        got = True
                        break
                if got:
                    break
            if st == 200 and body and not is_error_page(body):
                p = save_doc(u, body, ctype)
                row.update(source_url=url, doc_kind="html", doc_path=p.name)
                break
        if row["doc_kind"] == "pdf":
            row["text_chars"] = len(re.sub(r"\s", "", pdftotext(DOCS / row["doc_path"])))
        rows.append(row)
        print(f"{u} {s['name'][:40]:40} {row['candidate_from']:7} {row['http']} {row['doc_kind']} {row['text_chars']}",
              file=sys.stderr)
    write_csv(WORK / "sources.csv", rows, list(rows[0].keys()))
    print(f"fetch: pdf {sum(r['doc_kind']=='pdf' for r in rows)}, html {sum(r['doc_kind']=='html' for r in rows)}, "
          f"none {sum(not r['doc_kind'] for r in rows)}")


if __name__ == "__main__":
    args = sys.argv[1:] or ["fdp", "fetch"]
    if "fdp" in args:
        stage_fdp()
    if "fetch" in args:
        only = set(a for a in args if a.isdigit()) or None
        stage_fetch(only)
