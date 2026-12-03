# Project Instructions for AI Agents

**Indirect Cost Rates** — F&A rates for the 326 Carnegie 2025 R1/R2 universities,
with dates and a source link per school. Live at https://indirect-costs-suck.now.
See README.md for layout and commands.

Issue tracking is **bd (beads)** — run `bd ready` before asking what to work on.

## Rules that matter
1. **Never invent a number.** Every published rate traces to a retrieved document
   whose URL is in `data/rates.csv`. If a value can't be read with confidence,
   the school is `not_found` or `needs_review`, never estimated.
2. Only `status=found` rows (both independent extractions agreed) publish a rate;
   `webapp/build.js` and `webapp/qa.js` enforce this.
3. Dates are first-class: effective period, agreement date, carry-forward.
4. Non-comparable rates (different base, all-programs, sub-unit, system-wide)
   stay on the card with a note but out of the histogram (hollow dots).
5. Zero dependencies in the webapp; vendored libs live in `webapp/src/vendor/`.

## Commands
```sh
make build test   # must pass before pushing; CI runs the same
git push          # deploys (GitHub Actions -> wrangler deploy)
```
