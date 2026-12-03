# Indirect Cost Rates

**Live:** https://indirect-costs-suck.now

The negotiated federal indirect cost (F&A, "overhead") rate for every Carnegie
2025 R1 and R2 university (326 schools): a searchable, clickable US map, a
clickable histogram of rates, and a card per school showing the top-line
on-campus research rate, **the dates it covers**, and a link to the agreement
it was read from.

A static single-page app: `webapp/build.js` inlines the data, D3,
topojson-client and the US map into one HTML file. No dependencies, no runtime
requests. Deployed to Cloudflare Workers (static assets) by GitHub Actions on
every push to `main`.

```sh
make help        # all commands
make schools     # data/schools.csv from IPEDS HD2024 (326 R1/R2)
make build test  # build webapp/out/ and run the checks
make serve       # preview at http://localhost:8000
```

## Data
- **Schools:** IPEDS HD2024 directory file (`CARNEGIERSCH` 1 = R1, 2 = R2), which
  matches the 2025 Carnegie research designations exactly.
- **Rates:** each school's own negotiated indirect cost rate agreement, found via
  the FDP Expanded Clearinghouse, the school's research office, or search. Two
  independent readings of each document must agree before a rate is published.
  Schools without a findable agreement are listed as "not found".
- See `docs/DATA-SOURCES.md` (source research) and `docs/PIPELINE.md` (how the
  rate pipeline runs). **No number is ever invented or estimated.**

## Deploy
Push to `main`. `.github/workflows/deploy.yml` builds, checks, and runs
`wrangler deploy` with the `CLOUDFLARE_API_TOKEN` / `CLOUDFLARE_ACCOUNT_ID`
repo secrets. The custom domain is declared in `wrangler.jsonc`.
