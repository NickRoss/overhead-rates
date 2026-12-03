#!/usr/bin/env node
// Checks the built page without a browser: the inlined data is well formed,
// every published rate has a source, and the page's own script parses.
// Usage: node webapp/qa.js   (after node webapp/build.js)

const fs = require('fs');
const path = require('path');

const html = fs.readFileSync(path.join(__dirname, 'out', 'index.html'), 'utf8');
const fail = [];
const check = (ok, msg) => { if (!ok) fail.push(msg); };

const m = html.match(/const DATA = (\{.*?\});\nconst STATES = /s);
check(m, 'inlined DATA not found');
const data = m ? JSON.parse(m[1]) : { schools: [], totals: {} };
const s = data.schools;

check(s.length === 326, `expected 326 schools, got ${s.length}`);
check(new Set(s.map((x) => x.id)).size === s.length, 'duplicate unitids');
for (const x of s) {
  check(Number.isFinite(x.lat) && Number.isFinite(x.lon), `${x.n}: missing coordinates`);
  if (x.s === 'found') {
    check(x.rate > 0 && x.rate < 100, `${x.n}: implausible rate ${x.rate}`);
    check(/^https?:\/\//.test(x.url || ''), `${x.n}: rate without a source URL`);
    for (const k of ['from', 'to', 'ad', 'got']) {
      check(x[k] == null || /^\d{4}-\d{2}-\d{2}$/.test(x[k]), `${x.n}: ${k} is not an ISO date (${x[k]})`);
    }
  } else {
    check(x.rate == null, `${x.n}: status ${x.s} must not publish a rate`);
  }
}
const t = data.totals;
check(t.found + t.notFound + t.review + t.pending === t.all, 'totals do not add up');

// Every inline script must at least parse.
for (const [, body] of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) {
  try { new Function(body); } catch (e) { fail.push(`script does not parse: ${e.message}`); }
}
for (const marker of ['/*__DATA__*/', '/*__STATES__*/', '/*__D3__*/', '/*__TOPOJSON__*/']) {
  check(!html.includes(marker), `template marker ${marker} was not replaced`);
}

if (fail.length) {
  console.error(`✗ ${fail.length} problem(s):\n  ` + fail.slice(0, 40).join('\n  '));
  process.exit(1);
}
console.log(`✓ qa: ${s.length} schools, ${t.found} sourced rates, all checks passed`);
