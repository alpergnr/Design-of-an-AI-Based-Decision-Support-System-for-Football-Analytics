import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { valueCell, valuePanel, valueLabel } from '../dist/values.mjs';
import { metricValue, playerCSV, sortPlayers } from '../dist/core.mjs';

test('estimated and sourced values have separate labels, intervals and escaped metadata', () => {
  const value = { kind: 'model_estimate', value_eur: 1e6, lower_eur: 2e5, upper_eur: 5e6, warnings: ['low_minutes'] };
  assert.match(valueCell(value), /Model tahmini/);
  assert.match(valuePanel(value), /kapsama garantisi değildir/);
  assert.match(valuePanel(value), /600 dakikadan az/);
  assert.equal(valueLabel({kind: 'verified_source'}), 'Kaynak değeri');
  assert.equal(valueLabel({kind: 'archival_source'}), 'Arşiv değeri');
  assert.equal(valueLabel({kind: 'dated_source_reference'}), 'Son kaynak kaydı');
  assert.match(valuePanel({...value, kind:'verified_source', valuation_date:'<img>'}), /&lt;img&gt;/);
});

test('prices are never divided by minutes and CSV preserves source vs estimate provenance', () => {
  const player = { player_name: 'A', profile_id: '1', season: '2026/2027', clubs: ['B'], position_families: ['MF'], minutes:90, valuation_eur: 1e6, market_value: { kind:'model_estimate', value_eur: 1e6, lower_eur:2e5, upper_eur:5e6, model_id:'m1' } };
  assert.equal(metricValue(player, 'valuation_eur', 'per90'), 1e6);
  assert.match(playerCSV([player], 'per90'), /"model_estimate"/);
  assert.match(playerCSV([player]), /"m1"/);
  assert.equal(sortPlayers([player, {...player, profile_id:'2', valuation_eur: 2e6}], 'valuation_eur')[0].profile_id, '2');
});

test('every shipped profile has a typed price and every current estimate has an interval', async () => {
  const root = new URL('../dist/', import.meta.url);
  const manifest = JSON.parse(await readFile(new URL('data/manifest.json', root), 'utf8'));
  let profiles = 0, current = 0;
  for (const file of manifest.seasons) {
    const rows = JSON.parse(await readFile(new URL(file.path, root), 'utf8'));
    for (const player of rows) {
      const value = player.market_value;
      assert.ok(value && value.value_eur > 0);
      assert.equal(player.valuation_eur, value.value_eur);
      if (value.kind === 'model_estimate') {
        assert.ok(value.lower_eur >= 0 && value.lower_eur <= value.value_eur && value.upper_eur >= value.value_eur);
        assert.equal(value.is_verified_current, false);
      }
      if (file.season === '2026/2027') { current++; assert.equal(player.expected_goals, null); assert.equal(player.progressive_passes, null); }
      profiles++;
    }
  }
  assert.equal(profiles, 25558);
  assert.equal(current, 2210);
});

test('Arda and every dated reference retain the recorded price without claiming current verification', async () => {
  const root = new URL('../dist/', import.meta.url);
  const rows = JSON.parse(await readFile(new URL('data/players_2026_2027.json', root), 'utf8'));
  const arda = rows.find(player => player.player_name === 'Arda Güler');
  assert.equal(arda.market_value.kind, 'dated_source_reference');
  assert.equal(arda.valuation_eur, 90_000_000);
  assert.equal(arda.market_value.valuation_date, '2026-06-05');
  assert.equal(arda.market_value.experimental_estimate.method_version, 'role-value-v2');
  assert.equal(arda.market_value.experimental_estimate.known_price_eur, 90_000_000);
  assert.equal(arda.market_value.experimental_estimate.forecast_origin, '2026-07-26');
  assert.equal(arda.market_value.experimental_estimate.horizon_days, 90);
  const exported = playerCSV([arda]);
  assert.match(exported, /"90000000"/);
  assert.ok(exported.includes(`"${arda.market_value.experimental_estimate.value_eur}"`));
  assert.match(exported, /"dated_source_reference"/);
  assert.match(exported, /"false"/);
  for (const player of rows.filter(item => item.market_value.kind === 'dated_source_reference')) {
    const value = player.market_value;
    assert.equal(value.value_eur, value.archive_value_eur);
    assert.equal(value.valuation_date, value.archive_valuation_date);
    assert.equal(value.is_verified_current, false);
    assert.match(valuePanel(value), /Bugünkü piyasa değeri olduğu doğrulanmadı/);
  }
});

test('v2 current forecasts expose past-only dates, history and defender-specific inputs', async () => {
  const root = new URL('../dist/', import.meta.url);
  const manifest = JSON.parse(await readFile(new URL('data/manifest.json', root), 'utf8'));
  const report = JSON.parse(await readFile(new URL(manifest.market_values.manifest_path, root), 'utf8'));
  assert.equal(report.schema_version, 'role-value-report-v2');
  assert.equal(report.model_id, manifest.market_values.model_id);
  assert.ok(Math.max(...report.config.selection_target_dates.map(date => Date.parse(date))) < Math.min(...report.config.evaluation_target_dates.map(date => Date.parse(date))));
  const rows = JSON.parse(await readFile(new URL('data/players_2026_2027.json', root), 'utf8'));
  for (const player of rows) {
    const value = player.market_value.experimental_estimate || player.market_value;
    assert.equal(value.method_version, 'role-value-v2');
    assert.equal(value.model_id, report.model_id);
    assert.equal((Date.parse(value.forecast_target) - Date.parse(value.forecast_origin)) / 86400000, 90);
    assert.ok(value.statistics_available_at.every(date => date <= value.forecast_origin));
    assert.ok(value.known_price_date === null || value.known_price_date <= value.forecast_origin);
    if (value.family === 'DF') assert.ok(value.model_feature_names.every(name => !/goals|assists|shots/.test(name)));
  }
});
