#!/usr/bin/env node
// Build the static site into webapp/out/ — the directory Cloudflare serves.
//
// The site is one self-contained HTML file: the school list, the rates, D3,
// topojson-client and the US states geometry are inlined at build time, so the
// page makes no network requests at runtime.
//
// Inputs:  data/schools.csv  (scripts/fetch_schools.py, IPEDS HD2024)
//          data/rates.csv    (rate pipeline; optional — every school is
//                             "pending" until it exists)
// Usage:   node webapp/build.js

const fs = require('fs');
const path = require('path');

const HERE = __dirname;
const ROOT = path.join(HERE, '..');
const OUT = path.join(HERE, 'out');
const VENDOR = path.join(HERE, 'src', 'vendor');

// RFC 4180 CSV -> array of objects. Small enough not to need a dependency.
function readCsv(file) {
  const text = fs.readFileSync(file, 'utf8').replace(/^﻿/, '');
  const rows = [];
  let row = [], field = '', quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (c === '"') quoted = false;
      else field += c;
    } else if (c === '"') quoted = true;
    else if (c === ',') { row.push(field); field = ''; }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && text[i + 1] === '\n') i++;
      row.push(field); field = '';
      if (row.length > 1 || row[0] !== '') rows.push(row);
      row = [];
    } else field += c;
  }
  if (field !== '' || row.length) { row.push(field); rows.push(row); }
  const [header, ...body] = rows;
  return body.map((r) => Object.fromEntries(header.map((h, i) => [h.trim(), (r[i] || '').trim()])));
}

const num = (v) => (v === '' || v == null || isNaN(+v) ? null : +v);
const str = (v) => (v ? v : null);

const schools = readCsv(path.join(ROOT, 'data', 'schools.csv'));
const ratesPath = path.join(ROOT, 'data', 'rates.csv');
const rates = fs.existsSync(ratesPath) ? readCsv(ratesPath) : [];
const byId = new Map(rates.map((r) => [r.unitid, r]));

// Only cross-checked rows ("found") publish a number. needs_review rows are
// shown as under review, never with their unconfirmed value.
const records = schools.map((s) => {
  const r = byId.get(s.unitid) || {};
  const status = ['found', 'not_found', 'needs_review'].includes(r.status) ? r.status : 'pending';
  const rec = {
    id: s.unitid,
    n: s.name,
    c: s.city,
    st: s.state,
    lat: +s.lat,
    lon: +s.lon,
    k: s.carnegie,
    ctl: s.control,
    web: s.website,
    s: status,
    pn: str(r.public_note),
  };
  if (status === 'found') {
    Object.assign(rec, {
      rate: num(r.rate_pct),
      basis: str(r.rate_basis),
      type: str(r.rate_type),
      from: str(r.rate_effective_start),
      to: str(r.rate_effective_end),
      cf: r.carry_forward === 'yes',
      ad: str(r.agreement_date),
      off: num(r.off_campus_rate_pct),
      ins: num(r.instruction_rate_pct),
      osa: num(r.other_sponsored_rate_pct),
      cmp: r.comparable !== 'no',
      note: str(r.comparability_note),
      url: str(r.source_url),
      src: str(r.source_type),
      got: str(r.retrieved_date),
    });
    if (rec.rate == null || !rec.url) {
      throw new Error(`${s.unitid} ${s.name}: status=found needs rate_pct and source_url`);
    }
  }
  return rec;
});

const count = (st) => records.filter((r) => r.s === st).length;
const payload = {
  generated: new Date().toISOString().slice(0, 10),
  totals: { all: records.length, found: count('found'), notFound: count('not_found'),
    review: count('needs_review'), pending: count('pending') },
  schools: records,
};

const html = fs
  .readFileSync(path.join(HERE, 'src', 'index.template.html'), 'utf8')
  .replace('/*__DATA__*/', () => JSON.stringify(payload))
  .replace('/*__STATES__*/', () => fs.readFileSync(path.join(VENDOR, 'states-10m.json'), 'utf8'))
  .replace('/*__D3__*/', () => fs.readFileSync(path.join(VENDOR, 'd3.v7.min.js'), 'utf8'))
  .replace('/*__TOPOJSON__*/', () => fs.readFileSync(path.join(VENDOR, 'topojson-client.min.js'), 'utf8'));

fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });
fs.writeFileSync(path.join(OUT, 'index.html'), html);
for (const entry of fs.readdirSync(path.join(HERE, 'public'))) {
  fs.cpSync(path.join(HERE, 'public', entry), path.join(OUT, entry), { recursive: true });
}

const t = payload.totals;
console.log(
  `✓ webapp/out/index.html — ${t.all} schools: ${t.found} with a sourced rate, ` +
    `${t.notFound} not found, ${t.review} under review, ${t.pending} pending · ` +
    `${(html.length / 1024).toFixed(0)} KB`
);
