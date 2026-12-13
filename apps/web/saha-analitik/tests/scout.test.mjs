import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { cardMetrics, percentileReport, rate, valueSeries, toggleShortlist, SHORTLIST_LIMIT, nationCode, peerMinutes } from '../dist/scout.mjs';
import { filterPlayers, sortPlayers } from '../dist/core.mjs';

const player = (id, extra = {}) => ({ profile_id: `ps_${id}`, player_id: `p_${id}`, player_name: `Oyuncu ${id}`, season: '2025/2026', league: 'La Liga', clubs: ['Kulüp'], position_families: ['FW'], minutes: 1800, goals: 10, assists: 4, shots: 50, core_quality_ok: true, ...extra });

test('rates are per 90 for counts, unchanged for percentages and null when missing', () => {
  assert.equal(rate(player(1, { goals: 20, minutes: 1800 }), { key: 'goals' }), 1);
  assert.equal(rate(player(1, { pass_completion_pct: 81.5 }), { key: 'pass_completion_pct', percent: true }), 81.5);
  assert.equal(rate(player(1, { expected_goals: null }), { key: 'expected_goals' }), null);
});

test('card metrics skip metrics missing in reduced seasons', () => {
  const metrics = cardMetrics(player(1, { expected_goals: null }));
  assert.equal(metrics.length, 3);
  assert.ok(metrics.every(metric => metric.value !== null));
  assert.ok(!metrics.some(metric => metric.key === 'expected_goals'));
});

test('percentiles compare against same-family peers and invert lower-is-better metrics', () => {
  const peers = Array.from({ length: 40 }, (_, i) => player(i, { goals: i, shots: 40 }));
  const star = player('star', { goals: 39, shots: 40 });
  const report = percentileReport(star, [...peers, star]);
  assert.ok(report.eligible);
  assert.ok(report.metrics.find(m => m.key === 'goals').percentile >= 95);
  assert.ok(report.strengths.some(m => m.key === 'goals'));
  const keepers = Array.from({ length: 30 }, (_, i) => player(`g${i}`, { position_families: ['GK'], goals_against: 10 + i, saves: 50, clean_sheets: 5 }));
  const wall = player('wall', { position_families: ['GK'], goals_against: 5, saves: 50, clean_sheets: 5 });
  const keeperReport = percentileReport(wall, [...keepers, wall]);
  assert.ok(keeperReport.metrics.find(m => m.key === 'goals_against').percentile >= 95);
  assert.equal(percentileReport(player('few', { minutes: 100 }), peers).eligible, false);
  assert.equal(peerMinutes('2026/2027'), 270);
});

test('value series and shortlist toggling', () => {
  assert.deepEqual(valueSeries([['2025/2026', 9, 'm'], ['2024/2025', 5, 's'], ['bad']]).map(p => [p.season, p.estimated]), [['2024/2025', false], ['2025/2026', true]]);
  let state = toggleShortlist([], player(1, { market_value: { value_eur: 1e6, kind: 'model_estimate' } }));
  assert.ok(state.added);
  assert.equal(state.list[0].value_eur, 1e6);
  assert.equal(toggleShortlist(state.list, player(1)).list.length, 0);
  const full = Array.from({ length: SHORTLIST_LIMIT }, (_, i) => ({ profile_id: `x${i}` }));
  assert.ok(toggleShortlist(full, player(2)).full);
  assert.equal(nationCode({ nation_labels: ['se SWE'] }), 'SWE');
  assert.equal(nationCode({}), '');
});

test('new explore filters (age, foot, value ceiling) and value sorting', () => {
  const players = [player(1, { age_reported: 19, foot: 'left', market_value: { value_eur: 5e6 } }), player(2, { age_reported: 27, foot: 'right', market_value: { value_eur: 40e6 } }), player(3, { age_reported: 22, foot: 'left' })];
  const base = { query: '', league: '', position: '', minimumMinutes: 0, includeReview: false };
  assert.deepEqual(filterPlayers(players, { ...base, ageMin: 18, ageMax: 24 }).map(p => p.profile_id), ['ps_1', 'ps_3']);
  assert.deepEqual(filterPlayers(players, { ...base, foot: 'left', maxValue: 10e6 }).map(p => p.profile_id), ['ps_1']);
  assert.deepEqual(sortPlayers(players, 'value_eur', 'desc').map(p => p.profile_id), ['ps_2', 'ps_1', 'ps_3']);
});

test('value history export, when built, matches the season export', async () => {
  let history;
  try { history = JSON.parse(await readFile(new URL('../dist/data/value_history.json', import.meta.url), 'utf8')); } catch { return; }
  const manifest = JSON.parse(await readFile(new URL('../dist/data/manifest.json', import.meta.url), 'utf8'));
  assert.equal(history.dataset_version, manifest.dataset_version);
  const arda = history.players.p_1bb7805fac36d00c11cc;
  if (arda) assert.ok(arda.every(([season, value, kind]) => /^\d{4}\/\d{4}$/.test(season) && value > 0 && ['s', 'm'].includes(kind)));
});

test('season extras fill the reduced-season metric grid, per 90 only for counts', async () => {
  const { seasonExtraRows } = await import('../dist/scout.mjs');
  const player = { minutes: 900, season_extras: { shots_on_target: 10, yellow_cards: 2, plus_minus: 5, gk_save_pct: 80 } };
  const total = seasonExtraRows(player);
  assert.deepEqual(total.map(r => r.key), ['shots_on_target', 'yellow_cards', 'plus_minus', 'gk_save_pct']);
  assert.ok(total.find(r => r.key === 'plus_minus').signed);
  const per90 = seasonExtraRows(player, 'per90');
  assert.equal(per90.find(r => r.key === 'shots_on_target').value, 1);
  assert.equal(per90.find(r => r.key === 'yellow_cards').value, 2);
  assert.equal(per90.find(r => r.key === 'gk_save_pct').label, 'Kurtarış oranı (%)');
  assert.deepEqual(seasonExtraRows({ minutes: 900 }), []);
});
