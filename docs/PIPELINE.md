# Rate-collection pipeline

How `data/rates.csv` is built: one row per Carnegie 2025 R1/R2 school (326), each with the
negotiated F&A rate, its dates and the URL of the document it came from. Beads issue
`overhead-rates-d1h.3`. Scripts are Python 3 stdlib only, plus poppler (`pdftotext`,
`pdftoppm`); Pillow is optional (used only to stitch page renders). There is no OCR on this
host: image-only PDFs are read visually.

**Rule:** never invent, estimate or infer a number. Every value traces to a document we
retrieved, named by `source_url`. If a value can't be read with confidence, the school is
`needs_review` or `not_found`.

## Files

| Path | What |
|---|---|
| `data/schools.csv` | Master list (IPEDS HD2024 + Carnegie 2025), from `scripts/fetch_schools.py` |
| `data/manual/fdp_overrides.csv` | Hand fixes for FDP-profile matching (`none` = force no match) |
| `data/manual/sources.csv` | Hand-curated source per school: `url`, `doc` (`pdf` / `page` / blank = follow links), `status=not_found`, `note` |
| `data/manual/pass_b.csv` | Pass B: a person/agent's own reading of each document (written only via `scripts/pass_b.py set`) |
| `data/manual/pass_a_vision.csv` | Second independent reading for documents the parser can't read (written via `scripts/pass_b.py second`) |
| `data/work/fdp.csv`, `fdp_profiles.csv` | FDP Expanded Clearinghouse crawl and matches |
| `data/work/sources.csv` | Chosen source per school and the cached document name |
| `data/work/pass_a.csv` | Pass A: scripted parse |
| `data/rates.csv` | **Output.** Spec columns first, then extras (`name, state, carnegie, control, page, page_url, organization_on_agreement, review_reason`) |
| `data/review/disagreements.csv` | Every field where pass A and pass B differ (`mismatch`, `missing_in_A`, `missing_in_B`), plus `single_pass` fields |
| `data/review/single_reading.csv` | Rows that rest on one reading (pass A can't parse the document) |
| `data/review/sample30.csv` | Fixed-seed (20261202) random sample of 30 `found` rows for a human spot-check |
| `.cache/` (gitignored) | `http/` = every fetched response; `docs/<unitid>.pdf/.html` = the document used |

## Steps

```sh
cd scripts
python3 find_sources.py fdp            # FDP profile list + pages -> data/work/fdp.csv (cached)
python3 find_sources.py fetch          # pick and cache a document for every school
python3 find_sources.py fetch 123456   # re-fetch only some schools (others keep their row)
python3 extract_rates.py               # pass A -> data/work/pass_a.csv
python3 show_doc.py 123456 --compact   # what a pass-B reader looks at for a text PDF / web page
python3 render.py 123456 [page] [dpi]  # PNG of an image-only PDF (page + top of next) to read visually
python3 pass_b.py set 123456 status=found rate_pct=55.5 ...   # record pass B
python3 pass_b.py todo MA MD           # schools still without pass B
python3 pass_b.py second-todo          # single-reading rows still needing a second reading
python3 cross_check.py                 # -> data/rates.csv + data/review/*
```

Everything is re-runnable. Network responses are cached in `.cache/http/`, so a re-run is
offline unless a URL is new. `pass_b.py` takes an `fcntl` lock, so several readers can record
at once. `cross_check.py` writes atomically, and a school without a pass-B row is `pending`,
so `rates.csv` is valid at any point.

### 1. Finding the document (`find_sources.py`)

The candidate order is `data/manual/sources.csv`, then the FDP profile's "Most Recent Negotiated F&A
Rate Agreement" field. A PDF is cached as is. For an HTML page, the script follows the
best-scoring agreement-looking link: it scores keywords (rate agreement, NICRA, F&A, indirect),
favors recent years in the link text or URL (`FY27`, `2026`), and penalizes fringe-only and
"superseded" links. If no PDF turns up, the page itself is cached. Google Drive and Box share links
are rewritten to direct downloads. Soft-404 pages (status 200 but a "Page not found" title) are
rejected. Requests use a browser User-Agent and fall back to `curl`.

Hand-curation (via web search and the research office's rate page) was needed for about
120 schools. Typical reasons: the FDP link was stale, a fringe-only memo, the wrong campus
or a login-only SharePoint; the school had no FDP profile; or the site blocks scripts.
`sources.csv` notes say why.

### 2. Pass A (`extract_rates.py`)

The script parses the Section I table of HHS "Colleges and Universities Rate Agreements" and the
ONR "Negotiation Agreement" row style from `pdftotext -layout`. It handles labels that wrap or are
cut mid-phrase ("Organized" / "Research"), OCR-spaced digits, "Org Res" abbreviations,
`(A)`/`(1)` footnotes, DoD-only and "All Prog. exc. DOD" rows, and rows that combine research and
instruction. The headline is the on-campus organized-research row with no qualifier; failing
that, the on-campus all-programs row.

For web pages and secondary data sheets, pass A reports a rate only when exactly one percentage
is directly labelled as on-campus or organized research. Otherwise it abstains. It also abstains
on image-only PDFs, which have no text layer.

### 3. Pass B (manual)

A reader opens the cached document (`show_doc.py --compact`, or `render.py` and visual reading for
image-only PDFs), never looks at `pass_a.csv`, and records every field with `pass_b.py set`.

### 4. Cross-check (`cross_check.py`)

* A field read by both passes is published only when the two agree. If they differ, the field is
  left blank, the school becomes `needs_review`, and both values go to `disagreements.csv`.
* `rate_pct` read by only one pass on a text NICRA the parser should handle: `needs_review`.
* **Single reading.** Where pass A cannot read the document (image-only PDF, web page, data sheet),
  the row rests on pass B alone. Under the two-reading rule (CLAUDE.md rule 2) it is held at
  `needs_review` with `review_reason = single reading`. A second reader who has not seen pass B
  records an independent reading with `pass_b.py second <unitid> key=value ...`; that becomes
  pass A for the school, and the normal comparison applies. `FA_ALLOW_SINGLE=1 python3 cross_check.py`
  publishes single-reading rows anyway, which is useful for previews.
* Pass B can itself flag `needs_review`, for example when the rate is ambiguous, two campus rates
  have no institution-wide figure, or the document is stale or blocked.

## Field conventions

* Dates are ISO. `agreement_date` is the agreement's header "Date:" (ONR: "Agreement Date") and is
  often a fringe-rate reissue, not the negotiation date. `superseded_agreement_date` is the "preceding
  agreement was dated" / "Supersedes" date.
* `rate_*` describe the row in effect on 2026-12-02. If every predetermined/fixed period has ended and
  the agreement has a "PROV ... Until Amended, use same rates" row, the dates and type describe the
  **last ended period** and `carry_forward=yes`. A provisional row with its own end date (for example a
  one-year ONR provisional) has `rate_type=provisional` and `carry_forward=no`. Stepped agreements
  report the step in effect today.
* `rate_basis`: `MTDC`; `TDC-minus` (base worded as total direct costs less capital expenditures,
  subawards over threshold, patient care, tuition, which is MTDC-equivalent in practice); or `S&W`.
* `comparable=no`, with a `comparability_note`, for an all-programs agreement, an S&W base, a
  foundation, auxiliary or research-corporation agreement, a system-wide agreement, a hospital
  agreement, or a sub-unit headline (for example main campus vs health-sciences campus). TDC-minus is
  treated as comparable, with a note.
* `source_type`: `nicra_pdf` (the agreement itself), `fdp_upload` (the agreement as uploaded to the FDP
  Clearinghouse), or `web_page` (school page or data sheet; secondary).
* `extraction_method`: `text` (pdftotext or HTML) or `vision` (rendered page read visually). Two methods
  are joined with `/`.

## Known gaps / next steps

* Do second readings for `data/review/single_reading.csv` (`pass_b.py second-todo`). This is the bulk
  of `needs_review`.
* Several sites block scripts or have moved documents: Harvard (403), UMass Boston (404),
  Einstein (403), USM/EMU/Dearborn (403/404). A human with a browser can download these.
* Rows noting "a newer agreement may exist" use an older FDP upload. Re-check them yearly.
