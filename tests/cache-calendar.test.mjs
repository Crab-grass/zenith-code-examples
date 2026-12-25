// --cache, earnings and dividends. Synthetic data only; no network.
import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { cacheKey, cached, demoRequester, moreRowsNote, requestRows, runExample, tableRows, toCsv } from '../javascript/zenith-examples.mjs';

test('cache reuses identical requests, matches Python keys and stores no key', async () => {
  const folder = mkdtempSync(join(tmpdir(), 'zenith-cache-'));
  try {
    let calls = 0;
    const stats = {};
    const get = cached(async () => { calls += 1; return [{ v: 1 }]; }, folder, 24, stats);
    await get('/quote', { symbol: 'DEMO' }, 'secret-key');
    assert.deepEqual(await get('/quote', { symbol: 'DEMO' }, 'secret-key'), [{ v: 1 }]);
    assert.equal(calls, 1);
    assert.deepEqual(stats, { requested: 1, reused: 1 });
    const saved = readdirSync(folder).map(f => readFileSync(join(folder, f), 'utf8')).join('');
    assert.ok(!saved.includes('secret-key'));
    assert.equal(cacheKey('/search-name', { query: 'トヨタ 自動車', limit: 10 }),
      '337feba986e4f77b26dc8cff0edb4af38df5e0cf0b34c2402d5da8f7e5087900');
    const failing = cached(async () => { throw new Error('HTTP 429.'); }, join(folder, 'errors'));
    await assert.rejects(failing('/quote', { symbol: 'X' }, 'k'));
    assert.ok(!readdirSync(folder).includes('errors'));
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
});

test('earnings validates ranges and sends the code', async () => {
  const calls = [];
  const requester = async (...args) => { calls.push(args); return [{ symbol: 'BBBB' }]; };
  const result = await runExample('earnings', '', 'k', '2025-04-01', '2025-06-30', requester, { symbols: 'BBBB' });
  assert.deepEqual(calls[0], ['/earnings-calendar', { limit: 200, from: '2025-04-01', to: '2025-06-30', symbol: 'BBBB' }, 'k']);
  assert.deepEqual(result.earnings, [{ symbol: 'BBBB' }]);
  for (const [start, end] of [['2025-01-01', '2025-12-31'], ['2025-04-01', undefined], ['2025-05-01', '2025-04-01']]) {
    await assert.rejects(runExample('earnings', '', 'k', start, end, requester));
  }
  const demo = await runExample('earnings', '', 'demo', '2025-04-01', '2025-06-30', demoRequester);
  assert.deepEqual(demo.earnings.map(r => r.symbol), ['DEMOB', 'DEMOA']);
});

// A synthetic market of 201 companies in API order; 9999 is the last one.
const MARKET = [...Array.from({ length: 200 }, (_, i) => ({ symbol: String(1000 + i), reportDate: '2025-05-09', estimateEps: null, surpriseRate: null })),
  { symbol: '9999', reportDate: '2025-05-14', estimateEps: null, surpriseRate: null }];

// Real requestRows with a fake fetch, so the response headers are covered too.
function market(calls = []) {
  return (path, params, apiKey) => requestRows(path, params, apiKey, async url => {
    calls.push(Object.fromEntries(url.searchParams));
    const rows = MARKET.filter(r => !params.symbol || r.symbol === params.symbol);
    const start = params.offset ?? 0, end = start + params.limit;
    const headers = end < rows.length ? { 'X-Truncated': 'true', 'X-Next-Offset': String(end) } : {};
    return new Response(JSON.stringify(rows.slice(start, end)), { headers });
  });
}
const earnings = (requester, options) => runExample('earnings', '', 'test-only', undefined, undefined, requester, options);

test('a symbol after row 200 is found', async () => {
  const calls = [];
  const result = await earnings(market(calls), { symbols: '9999,1000,9999' });
  assert.deepEqual(result.earnings.map(r => r.symbol), ['9999', '1000']);
  assert.deepEqual(calls, [{ limit: '200', symbol: '9999' }, { limit: '200', symbol: '1000' }]);
  assert.deepEqual([result.symbols, result.truncated, result.nextOffset], [['9999', '1000'], false, null]);
});

test('whole-market earnings report remaining rows', async () => {
  const calls = [];
  const first = await earnings(market(calls));
  assert.equal(calls.length, 1);
  assert.deepEqual([first.earnings.length, first.truncated, first.nextOffset], [200, true, 200]);
  assert.match(moreRowsNote(first), /more rows remain.*--offset 200/);
  const rest = await earnings(market(), { offset: 200 });
  assert.deepEqual(rest.earnings.map(r => r.symbol), ['9999']);
  assert.deepEqual([rest.truncated, rest.nextOffset, moreRowsNote(rest)], [false, null, null]);
  for (const options of [{ offset: -1 }, { offset: 1, symbols: '9999' }]) {
    const none = [];
    await assert.rejects(earnings(market(none), options));
    assert.equal(none.length, 0);
  }
});

test('symbols report remaining rows without an offset', async () => {
  const result = await earnings(demoRequester, { symbols: 'DEMOB,DEMOA', limit: 1 });
  assert.deepEqual(result.earnings.map(r => r.symbol), ['DEMOB', 'DEMOA']);
  assert.deepEqual([result.truncated, result.nextOffset], [true, null]);
  assert.match(moreRowsNote(result), /more rows remain/);
});

test('cache keeps the truncation mark', async () => {
  const folder = mkdtempSync(join(tmpdir(), 'zenith-cache-'));
  try {
    const calls = [];
    const get = cached(market(calls), folder);
    for (let i = 0; i < 2; i += 1) {
      const result = await earnings(get);
      assert.deepEqual([result.truncated, result.nextOffset], [true, 200]);
    }
    assert.equal(calls.length, 1);
    const file = join(folder, readdirSync(folder)[0]);
    const { truncated, nextOffset, ...old } = JSON.parse(readFileSync(file, 'utf8')); // As written by older versions.
    writeFileSync(file, JSON.stringify(old));
    assert.equal((await earnings(get)).truncated, true);
    assert.equal(calls.length, 2);
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
});

test('null estimates stay in JSON but not in CSV', async () => {
  const result = await earnings(demoRequester);
  assert.equal(result.earnings.length, 4);
  assert.ok(result.earnings.every(r => r.estimateEps === null && r.surpriseRate === null));
  const table = tableRows(result);
  assert.deepEqual(table.fields, ['symbol', 'reportDate', 'fiscalDate', 'beforeAfterMarket', 'actualEps', 'retrievedAt']);
  const lines = toCsv(table).trimEnd().split('\r\n');
  assert.equal(lines.length, 5);
  assert.equal(lines[3], `DEMOA,2025-05-14,2025-03,before,10.25,${result.retrievedAt}`);
  assert.equal(lines[4], `DEMOA,2025-08-06,2025-06,,,${result.retrievedAt}`);
});

test('CLI prints one line when rows remain', () => {
  const script = fileURLToPath(new URL('../javascript/zenith-examples.mjs', import.meta.url));
  for (const [limit, count] of [['2', 1], ['4', 0]]) {
    const run = spawnSync(process.execPath, [script, 'earnings', '--demo', '--limit', limit], { encoding: 'utf8' });
    assert.equal(run.status, 0);
    assert.equal(run.stderr.split('more rows remain').length - 1, count);
    assert.equal(JSON.parse(run.stdout).truncated, count === 1);
  }
});

test('dividends request and demo rows', async () => {
  const calls = [];
  await runExample('dividends', 'DEMO', 'k', undefined, undefined, async (...args) => { calls.push(args); return []; });
  assert.deepEqual(calls, [['/dividends', { symbol: 'DEMO', limit: 40 }, 'k']]);
  const rows = (await runExample('dividends', 'DEMOA', 'demo', undefined, undefined, demoRequester)).dividends;
  assert.equal(rows[0].forecastOrActual, 'forecast');
  assert.deepEqual([...new Set(rows.map(r => r.dividendType))].sort(), ['annual', 'final', 'interim']);
});
