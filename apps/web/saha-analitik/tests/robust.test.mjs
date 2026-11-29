import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { checkRobustResult, robustCSV, worstCase, PITCH_ROWS } from '../dist/robust.mjs';
import { renderFindings } from '../dist/findings.mjs';
import { filterPlayers, subroleText } from '../dist/core.mjs';

const player = (id, slot, cost, deviation, score) => ({ player_id: id, profile_id: 'ps_' + id, transfermarkt_id: id.length, player_name: 'Player ' + id, clubs: ['Club'], league: 'Serie A',
  slot, slot_tr: slot, subrole: 'CB', subrole_tr: 'Stoper', subrole_basis: 'transfermarkt_snapshot', cost_eur: cost, deviation_eur: deviation, lower_eur: cost - 1, upper_eur: cost + deviation,
  known_price_eur: cost, known_price_date: '2026-06-01', slot_score: score, stats_season: '2025/2026' });
const result = () => ({ scenario_id: 'current-1', pool_version: 'pool-1', decision_date: '2026-10-24', slots: { GK: 1, CB: 1 },
  parameters: { budget_eur: 10_000_000, formation: 'test', gamma: 1 },
  robust: { status: 'optimal', nominal_cost_eur: 7_000_000, worst_case_cost_eur: 9_000_000, upper_cost_eur: 10_000_000, total_score: 150,
            selected: [player('a', 'GK', 3_000_000, 1_000_000, 70), player('bb', 'CB', 4_000_000, 2_000_000, 80)] } });

test('worst case adds only the Gamma largest deviations', () => {
  const selected = result().robust.selected;
  assert.equal(worstCase(selected, 0), 7_000_000);
  assert.equal(worstCase(selected, 1), 9_000_000);
  assert.equal(worstCase(selected, 11), 10_000_000);
});

test('robust result is rejected when it breaks counts, identities or the robust budget', () => {
  assert.equal(checkRobustResult(result()).worst, 9_000_000);
  for (const mutate of [d => d.robust.selected[1].player_id = 'a', d => d.robust.selected[1].slot = 'GK', d => d.parameters.budget_eur = 8_000_000, d => d.robust.worst_case_cost_eur = 1]) {
    const data = result(); mutate(data);
    assert.throws(() => checkRobustResult(data));
  }
});

test('robust CSV carries range, sub-role basis and Gamma', () => {
  const csv = robustCSV(result());
  assert.match(csv, /Gamma/); assert.match(csv, /Kaynak etiketi/); assert.equal(csv.trim().split('\r\n').length, 3);
});

test('every formation slot has a place on the pitch', async () => {
  const placed = new Set(PITCH_ROWS.flat());
  for (const slot of ['GK', 'CB', 'LB', 'RB', 'LWB', 'RWB', 'DM', 'CM', 'AM', 'LW', 'RW', 'LM', 'RM', 'ST']) assert.ok(placed.has(slot), slot);
});

test('sub-role filter and labels distinguish estimates from source labels', () => {
  const players = [{ player_name: 'A', clubs: [], position_families: ['DF'], subrole: 'CB', core_quality_ok: true, minutes: 900 },
                   { player_name: 'B', clubs: [], position_families: ['DF'], subrole: 'FB', side: 'L', subrole_basis: 'classifier_full', subrole_probability: .71, core_quality_ok: true, minutes: 900 }];
  assert.deepEqual(filterPlayers(players, { position: 'sub:FB' }).map(p => p.player_name), ['B']);
  assert.equal(filterPlayers(players, { position: 'DF' }).length, 2);
  assert.equal(subroleText(players[1]), '≈ Bek (sol)');
  assert.match(subroleText(players[1], true), /istatistiksel tahmin %71/);
});

test('shipped findings summary renders every experiment section from recorded numbers', async () => {
  const data = JSON.parse(await readFile(new URL('../dist/data/research_summary.json', import.meta.url), 'utf8'));
  const html = renderFindings(data);
  for (const text of ['Konformal öngörü aralıkları', 'Sağlamlığın bedeli', 'Stoper, bek', 'Mevkiye göre 90 günlük değer modeli']) assert.ok(html.includes(text), text);
  assert.ok(data.conformal.final[data.conformal.chosen].coverage > data.conformal.final.split.coverage);
  assert.equal(data.value_model.rows, 4335);
});

test('shipped current squad pool contains priced, sub-role labelled candidates only', async () => {
  const pool = JSON.parse(await readFile(new URL('../dist/data/squad_pool_current.json', import.meta.url), 'utf8'));
  assert.equal(pool.candidates.length, pool.coverage.usable_players);
  for (const c of pool.candidates) {
    assert.ok(c.cost_eur > 0 && c.upper_eur >= c.cost_eur && c.lower_eur <= c.cost_eur && c.deviation_eur === c.upper_eur - c.cost_eur);
    assert.ok(['GK', 'CB', 'FB', 'DM', 'CM', 'AM', 'W', 'ST'].includes(c.subrole));
    assert.ok(c.stats_minutes >= 900);
  }
});
