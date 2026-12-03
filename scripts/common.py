"""Shared helpers for the rate-collection pipeline (stdlib only).

All network fetches go through `fetch()`, which caches the response body under
.cache/ (gitignored) so every script is re-runnable offline once the cache is warm.
"""
import csv, hashlib, pathlib, re, subprocess, time, urllib.error, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache"
DATA = ROOT / "data"
WORK = DATA / "work"
DOCS = CACHE / "docs"
AS_OF = "2026-12-02"

BROWSER_UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/124.0 Safari/537.36")
_last = {}


def url_key(url):
    return hashlib.sha1(url.encode()).hexdigest()[:16]


def fetch(url, dest=None, refresh=False, delay=1.0, timeout=60):
    """Return (status, content_type, body_bytes, final_url). Cached in .cache/http/.

    status is the HTTP status (or 0 on network error). Cached responses keep the
    status and content type in a sidecar .meta file.
    """
    store = CACHE / "http"
    store.mkdir(parents=True, exist_ok=True)
    k = url_key(url)
    body_p, meta_p = store / k, store / (k + ".meta")
    if meta_p.exists() and not refresh:
        status, ctype, final = (meta_p.read_text().split("\n") + ["", "", ""])[:3]
        body = body_p.read_bytes() if body_p.exists() else b""
        if dest and body:
            pathlib.Path(dest).write_bytes(body)
        return int(status), ctype, body, final or url
    host = urllib.parse.urlparse(url).netloc
    wait = delay - (time.time() - _last.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    _last[host] = time.time()
    req = urllib.request.Request(url, headers={
        "User-Agent": BROWSER_UA,
        "Accept": "text/html,application/xhtml+xml,application/pdf,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9"})
    status, ctype, body, final = 0, "", b"", url
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status, ctype, body, final = r.status, r.headers.get("Content-Type", ""), r.read(), r.geturl()
    except urllib.error.HTTPError as e:
        status, ctype = e.code, e.headers.get("Content-Type", "") if e.headers else ""
    except Exception as e:  # network error, TLS, timeout
        status, ctype = 0, f"error: {type(e).__name__}"
    # urllib fails on some TLS setups / bot filters where curl works; fall back to curl.
    if status in (0, 403, 406) or (status == 200 and not body):
        try:
            out = subprocess.run(["curl", "-sSL", "--max-time", str(timeout), "-A", BROWSER_UA,
                                  "-H", "Accept-Language: en-US,en;q=0.9",
                                  "-w", "\n%{http_code}\n%{content_type}\n%{url_effective}",
                                  "-o", str(body_p) + ".tmp", url], capture_output=True, text=True)
            lines = out.stdout.strip().split("\n")
            if len(lines) >= 3 and lines[-3].isdigit() and lines[-3] != "000":
                status, ctype, final = int(lines[-3]), lines[-2], lines[-1]
                body = pathlib.Path(str(body_p) + ".tmp").read_bytes()
            pathlib.Path(str(body_p) + ".tmp").unlink(missing_ok=True)
        except Exception:
            pass
    body_p.write_bytes(body)
    meta_p.write_text(f"{status}\n{ctype}\n{final}")
    if dest and body:
        pathlib.Path(dest).write_bytes(body)
    return status, ctype, body, final


def is_pdf(body):
    return body[:5] == b"%PDF-" or b"%PDF-" in body[:1024]


def pdftotext(path, layout=True, first=None, last=None):
    args = ["pdftotext"] + (["-layout"] if layout else [])
    if first:
        args += ["-f", str(first)]
    if last:
        args += ["-l", str(last)]
    try:
        return subprocess.run(args + [str(path), "-"], capture_output=True, timeout=120).stdout.decode("utf-8", "replace")
    except Exception:
        return ""


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, fields):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", newline="") as f:
        w = csv.DictWriter(f, fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)


def norm_name(s):
    s = s.lower().replace("&", " and ")
    s = re.sub(r"\bthe\b", " ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def schools():
    return read_csv(DATA / "schools.csv")
