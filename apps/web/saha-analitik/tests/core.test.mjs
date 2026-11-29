import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { filterPlayers, sortPlayers, metricValue, historyBySeason, toggleCompare, normalizeSearch, playerCSV, escapeHTML } from '../dist/core.mjs';

const base = { profile_id: 'p1', player_id: 'id1', player_name: 'Çağlar Söyüncü', clubs: ['Atlético Madrid'], league: 'La Liga', season: '2024/2025', position_families: ['DF'], minutes: 900, goals: 2, assists: 1, expected_goals: 1.5, core_quality_ok: true, identity_status: 'provisional_name_birth' };
const filters = { query: '', league: '', position: '', minimumMinutes: 600, includeReview: false };

test('search finds Turkish letters and accented club names without losing filters', () => {
  assert.equal(normalizeSearch('ÇAĞLAR IŞIK'), 'caglar isik');
  assert.equal(filterPlayers([base], { ...filters, query: 'caglar' }).length, 1);
  assert.equal(filterPlayers([base], { ...filters, query: 'atletico' }).length, 1);
  assert.equal(filterPlayers([base], { ...filters, query: 'caglar', league: 'Serie A' }).length, 0);
});

test('quality quarantine and low minutes are respected independently', () => {
  const bad = { ...base, profile_id: 'bad', core_quality_ok: false };
  const low = { ...base, profile_id: 'low', minutes: 50 };
  assert.deepEqual(filterPlayers([base, bad, low], filters).map(row => row.profile_id), ['p1']);
  assert.equal(filterPlayers([base, bad, low], { ...filters, includeReview: true }).length, 2);
});

test('per-90 conversion does not transform minutes or existing percentages', () => {
  assert.equal(metricValue(base, 'goals', 'per90'), 0.2);
  assert.equal(metricValue(base, 'minutes', 'per90'), 900);
  assert.equal(metricValue({ ...base, pass_completion_pct: 84.1 }, 'pass_completion_pct', 'per90'), 84.1);
  assert.equal(metricValue({ ...base, minutes: 0 }, 'goals', 'per90'), null);
  assert.equal(metricValue({ ...base, expected_goals: null }, 'expected_goals'), null);
});

test('sorting updates for the selected scale and puts missing values last both ways', () => {
  const many = { ...base, profile_id: 'many', goals: 10, minutes: 3000 };
  const few = { ...base, profile_id: 'few', goals: 5, minutes: 600 };
  const missing = { ...base, profile_id: 'missing', goals: null };
  assert.equal(sortPlayers([many, few, missing], 'goals', 'desc', 'total')[0].profile_id, 'many');
  assert.equal(sortPlayers([many, few, missing], 'goals', 'desc', 'per90')[0].profile_id, 'few');
  assert.equal(sortPlayers([many, few, missing], 'goals', 'asc', 'total').at(-1).profile_id, 'missing');
});

test('comparison is capped at three profiles, and repeated selection removes one', () => {
  const selected = [base, { ...base, profile_id: 'p2' }, { ...base, profile_id: 'p3' }];
  assert.equal(toggleCompare(selected, { ...base, profile_id: 'p4' }).full, true);
  assert.equal(toggleCompare(selected, base).players.length, 2);
  assert.equal(toggleCompare([base], { ...base, profile_id: 'other-season', season: '2023/2024' }).players.length, 2);
});

test('cross-league history sums counts before computing rates and propagates missing stats', () => {
  const first = { ...base, goals: 1, minutes: 90, appearances: 1, progressive_passes: 4 };
  const second = { ...base, league: 'Premier League', clubs: ['Club B'], goals: 0, minutes: 180, appearances: 2, progressive_passes: 2 };
  const merged = historyBySeason([second, first])[0];
  assert.equal(merged.minutes, 270);
  assert.equal(metricValue(merged, 'goals', 'per90'), 1 / 3);
  assert.equal(merged.leagues.length, 2);
  assert.equal(historyBySeason([first, { ...second, expected_goals: null }])[0].expected_goals, null);
});

test('source text and CSV output cannot become HTML or spreadsheet formulas', () => {
  assert.equal(escapeHTML('<img src=x onerror="bad">'), '&lt;img src=x onerror=&quot;bad&quot;&gt;');
  const csv = playerCSV([{ ...base, player_name: '=1+1' }]);
  assert.ok(csv.startsWith('\uFEFF'));
  assert.ok(csv.includes('"\'=1+1"'));
  assert.ok(csv.includes('"2024/2025"'));
});

test('current and historical shipped season files and histories match the real-data manifest', async () => {
  const root = new URL('../dist/', import.meta.url);
  const manifest = JSON.parse(await readFile(new URL('data/manifest.json', root), 'utf8'));
  assert.equal(manifest.seasons.length, 10);
  assert.equal(manifest.total_profiles, 25558);
  assert.equal(manifest.historical_profiles, 20575);
  assert.equal(manifest.latest_season, '2026/2027');
  assert.equal(manifest.cost_status, 'typed_source_or_model_values');
  let total = 0;
  for (const file of [...manifest.seasons, manifest.history]) {
    const bytes = await readFile(new URL(file.path, root));
    assert.equal(createHash('sha256').update(bytes).digest('hex'), file.sha256);
    const parsed = JSON.parse(bytes);
    if (file.season) {
      assert.equal(parsed.length, file.profiles);
      assert.ok(parsed.every(row => row.season === file.season));
      total += parsed.length;
    }
  }
  assert.equal(total, manifest.total_profiles);
});
