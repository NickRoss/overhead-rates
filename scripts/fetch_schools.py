#!/usr/bin/env python3
"""Build data/schools.csv: every Carnegie 2025 R1/R2 institution from IPEDS HD2024.

Source: NCES IPEDS Institutional Characteristics, Directory information (HD2024).
CARNEGIERSCH 1 = R1, 2 = R2; these sets match the 2025 Carnegie research
designation file exactly (see docs/DATA-SOURCES.md). Stdlib only.
"""
import csv, io, pathlib, sys, urllib.request, zipfile

URL = "https://nces.ed.gov/ipeds/datacenter/data/HD2024.zip"
ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache" / "HD2024.zip"
OUT = ROOT / "data" / "schools.csv"

FIELDS = ["unitid", "name", "city", "state", "lat", "lon", "carnegie", "control",
          "medical", "ein", "uei", "website", "system"]
CONTROL = {"1": "public", "2": "private nonprofit", "3": "private for-profit"}

def fetch():
    if not CACHE.exists():
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(URL, headers={"User-Agent": "overhead-rates/0.1"})
        with urllib.request.urlopen(req, timeout=120) as r:
            CACHE.write_bytes(r.read())
    with zipfile.ZipFile(CACHE) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        return z.read(name).decode("utf-8-sig", errors="replace")

def main():
    rows = []
    for r in csv.DictReader(io.StringIO(fetch())):
        tier = {"1": "R1", "2": "R2"}.get(r["CARNEGIERSCH"].strip())
        if not tier:
            continue
        rows.append({
            "unitid": r["UNITID"], "name": r["INSTNM"].strip(), "city": r["CITY"].strip(),
            "state": r["STABBR"], "lat": r["LATITUDE"], "lon": r["LONGITUD"],
            "carnegie": tier, "control": CONTROL.get(r["CONTROL"], r["CONTROL"]),
            "medical": "yes" if r["MEDICAL"] == "1" else "no", "ein": r["EIN"].strip(),
            "uei": r.get("UEIS", "").strip() if r.get("UEIS", "").strip() not in ("-2", "") else "",
            "website": r["WEBADDR"].strip(), "system": r["F1SYSNAM"].strip() if r["F1SYSNAM"].strip() != "-2" else "",
        })
    rows.sort(key=lambda x: (x["state"], x["name"]))
    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, FIELDS); w.writeheader(); w.writerows(rows)
    r1 = sum(x["carnegie"] == "R1" for x in rows)
    print(f"wrote {OUT.relative_to(ROOT)}: {len(rows)} schools ({r1} R1, {len(rows)-r1} R2)")
    if (r1, len(rows) - r1) != (187, 139):
        sys.exit("unexpected R1/R2 counts vs Carnegie 2025 (187/139)")

if __name__ == "__main__":
    main()
