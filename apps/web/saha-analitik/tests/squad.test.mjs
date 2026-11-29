import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { checkSquadResult, squadCSV } from '../dist/squad.mjs';

const result = () => ({ scenario_id: 'case-1', pool_version: 'pool-1', decision_date: '2025-07-01', season: '2024/2025',
  cost_type: 'historical_market_value_proxy_eur', score_type: 'human_weighted_reference', slots: { GK: 1, DF: 1 },
  parameters: { budget_eur: 5000000, formation: 'test' }, optimized: { status: 'optimal', mip_gap: 0, total_cost_eur: 3000000, total_score: 150,
  selected: [{ player_id: 'a', transfermarkt_id: 1, player_name: 'Player A', assigned_role: 'GK', cost_eur: 1000000, score: 70, clubs: ['Club A'], league: 'La Liga', valuation_date: '2025-06-01' },
             { player_id: 'b', transfermarkt_id: 2, player_name: 'Player B', assigned_role: 'DF', cost_eur: 2000000, score: 80, clubs: ['Club B'], league: 'Serie A', valuation_date: '2025-05-01' }] } });

test('squad totals reconcile with selected rows and the actual budget', () => {
  assert.deepEqual(checkSquadResult(result()), { cost: 3000000, score: 150, remaining: 2000000 });
  const empty = result(); empty.optimized.selected = [];
  assert.equal(checkSquadResult(empty), null);
});

test('duplicate identities, role counts, budget excess and inconsistent scores are rejected', () => {
  for (const mutate of [data => data.optimized.selected[1].transfermarkt_id = 1, data => data.optimized.selected[1].player_id = 'a',
    data => data.optimized.selected[1].assigned_role = 'GK', data => data.parameters.budget_eur = 1, data => data.optimized.total_score = 999]) {
    const data = result(); mutate(data); assert.throws(() => checkSquadResult(data));
  }
});

test('squad CSV preserves scenario, cost type, valuation date and solver status', () => {
  const data = result(); data.optimized.selected[0].player_name = '=1+1';
  const csv = squadCSV(data);
  assert.ok(csv.startsWith('\uFEFF'));
  assert.equal(csv.split('\r\n').length, 3);
  assert.ok(csv.includes('"historical_market_value_proxy_eur"'));
  assert.ok(csv.includes('"2025-06-01"'));
  assert.ok(csv.includes('"case-1"'));
  assert.ok(csv.includes('"\'=1+1"'));
});

test('real squad pool contains only dated positive proxies and reconciled role scores', async () => {
  const pool = JSON.parse(await readFile(new URL('../dist/data/squad_pool.json', import.meta.url), 'utf8'));
  assert.equal(pool.candidates.length, pool.coverage.usable_profiles);
  assert.equal(new Set(pool.candidates.map(row => row.transfermarkt_id)).size, pool.coverage.usable_players);
  assert.equal(pool.config.decision_date, '2025-07-01');
  assert.ok(pool.config.score_reference_seasons.every(season => season < pool.config.season));
  for (const player of pool.candidates) {
    assert.equal(player.identity_method, 'unique_exact_name_birth_year');
    assert.ok(player.cost_eur > 0 && Number.isInteger(player.cost_eur));
    assert.ok(player.minutes >= 600);
    assert.ok(player.valuation_date <= pool.config.decision_date);
    assert.ok(player.valuation_age_days >= 0 && player.valuation_age_days <= 365);
    for (const [role, score] of Object.entries(player.scores)) {
      assert.ok(player.position_families.includes(role));
      assert.ok(score >= 0 && score <= 100);
      const sum = player.score_terms[role].reduce((value, term) => value + term.contribution, 0);
      assert.ok(Math.abs(sum - score) < 1e-6);
    }
  }
});
