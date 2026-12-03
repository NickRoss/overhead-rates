#!/usr/bin/env python3
"""Print a compact, unparsed excerpt of a cached source document for manual (pass B) reading.

Shows the raw pdftotext lines of the header and the Section I rate table (or, for web
pages, the sentences that mention a percentage near F&A keywords). It deliberately does
not show pass A's parsed values, so the manual reading stays independent.

Usage: python3 scripts/show_doc.py <unitid> [<unitid> ...] [--full | --compact]
"""
import html, re, sys
from common import DOCS, WORK, pdftotext, read_csv, schools


def squeeze(t):
    out = []
    for ln in t.split("\n"):
        ln = re.sub(r" {3,}", "  ", ln.rstrip())
        if ln.strip():
            out.append(ln)
    return "\n".join(out)


KEY = re.compile(r"\b(PRED|PROV|FIXED|FINAL|FIX)\b|organized\s+research|on[\s-]*campus|off[\s-]*campus|all\s+programs|"
                 r"instruction|other\s+sponsored|^\s*DATE\b|agreement\s+date|preceding|\bdated\b|BASE|until\s+amended|"
                 r"ORGANIZATION|EIN\b|\d{1,2}\.\d{1,2}\s*%|research.*\d\s*%", re.I)


def compact(u):
    """Only the lines a reader needs: header dates, rate rows, base. ~1-2 KB per school."""
    s = next(x for x in schools() if x["unitid"] == u)
    src = {r["unitid"]: r for r in read_csv(WORK / "sources.csv")}.get(u, {})
    print(f"=== {u} {s['name']} ({s['state']} {s['carnegie']} EIN {s['ein']}) {src.get('doc_kind')} {src.get('source_url')}")
    p = DOCS / src["doc_path"] if src.get("doc_path") else None
    if not p or not p.exists():
        print("  (no document)"); return
    if p.suffix != ".pdf":
        show(u); return
    t = pdftotext(p, layout=True).replace("\ufb00", "ff").replace("\ufb01", "fi")
    pages = t.split("\f")
    nchars = len(re.sub(r"\s", "", t))
    print(f"  pages {len(pages)} chars {nchars}")
    hdr = re.compile(r"^\s*(EIN|DATE|ORGANIZATION|AGREEMENT DATE)\b|preceding|was dated|agreement\s+dated|"
                     r"Agreement Date|^\s*\d{1,2}/\d{1,2}/\d{2,4}\s*$", re.I)
    row = re.compile(r"^\s*\S{0,3}\s*(PRED|PROV|FIXED|FINAL|FIX|Pred|Prov|Fixed|Final)\b|organized\s+research|"
                     r"on[\s-]*campus|off[\s-]*campus|all\s+programs|instruction|other\s+sponsored|\d\s*%", re.I)
    out, seen_hdr = [], set()
    for n, pg in enumerate(pages, 1):
        if re.search(r"FRINGE BENEFIT RATES|SECTION II\b", pg) and not re.search(r"SECTION I\b", pg, re.I):
            break  # fringe / boilerplate sections follow
        lines = pg.split("\n")
        for i, ln in enumerate(lines):
            t2 = re.sub(r" {3,}", "  ", ln.strip())
            if not t2:
                continue
            if (hdr.search(ln) or (n == 1 and i < 14)) and t2 not in seen_hdr:
                seen_hdr.add(t2); out.append(f"p{n}| {t2[:150]}")
            elif row.search(ln) and len(t2) < 200:
                out.append(f"p{n}| {t2[:150]}")
            elif re.match(r"\s*\*?\s*(BASE|\(?[A-Z]\)\s)", ln) or re.search(r"modified total direct|salaries and wages", ln, re.I):
                nxt = " ".join(x.strip() for x in lines[i + 1:i + 3])
                out.append(f"p{n}| BASE: {nxt[:220]}")
        if len(out) > 45:
            break
    print("\n".join("  " + x for x in out[:45]))


def show(u, full=False):
    s = next(x for x in schools() if x["unitid"] == u)
    src = {r["unitid"]: r for r in read_csv(WORK / "sources.csv")}.get(u, {})
    print(f"=== {u} {s['name']} ({s['state']}, {s['carnegie']}, EIN {s['ein']})")
    print(f"    source: {src.get('source_url')}  page: {src.get('page_url')}  kind: {src.get('doc_kind')}")
    p = DOCS / src.get("doc_path", "-") if src.get("doc_path") else None
    if not p or not p.exists():
        print("    (no document)"); return
    if p.suffix == ".pdf":
        t = pdftotext(p, layout=True).replace("ﬀ", "ff").replace("ﬁ", "fi")
        pages = t.split("\f")
        print(f"    pages: {len(pages)}  text chars: {len(re.sub(chr(92)+'s', '', t))}")
        if full:
            print(squeeze(t)); return
        # header + section I up to the base paragraph, on the page(s) that have it
        for n, pg in enumerate(pages, 1):
            if re.search(r"SECTION I\b|RATE\s*\(%\)|EFFECTIVE PERIOD|Negotiation Agreement|Agreement Date|"
                         r"preceding agreement|Organized Research", pg, re.I):
                m = re.search(r"\*?\s*BASE\b", pg)
                cut = pg[:m.end() + 500] if m else pg[:3500]
                print(f"--- page {n}")
                print(squeeze(cut)[:4000])
                if n >= 3:
                    break
    else:
        t = p.read_text(errors="replace")
        t = re.sub(r"<(script|style)\b.*?</\1>", " ", t, flags=re.S | re.I)
        t = html.unescape(re.sub(r"<[^>]+>", "\n", t))
        lines = [re.sub(r"\s+", " ", x).strip() for x in t.split("\n")]
        lines = [x for x in lines if x]
        keep = set()
        for i, x in enumerate(lines):
            if re.search(r"\d\s*%|rate agreement|negotiat|effective|F&A|indirect|MTDC|until amended|provisional|"
                         r"predetermined", x, re.I):
                keep.update(range(max(0, i - 1), i + 2))
        print("\n".join(lines[i] for i in sorted(keep))[:2500])


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    for u in args:
        if "--compact" in sys.argv:
            compact(u)
        else:
            show(u, "--full" in sys.argv)
