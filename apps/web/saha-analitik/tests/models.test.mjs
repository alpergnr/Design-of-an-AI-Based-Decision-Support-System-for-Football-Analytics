import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { featureRate, rankSimilarProfiles } from '../dist/models.mjs';

const anchor = { profile_id: 'query', player_id: 'same', season: '2024/2025', league: 'La Liga', minutes: 900, shots: 10, pass_completion_pct: 80 };
const player = (id, changes = {}) => ({ ...anchor, profile_id: id, player_id: id, ...changes });
const vector = (z, family = 'FW') => ({ z, family, cluster: 0 });

test('model rates normalize counts but retain percentage units', () => {
  assert.equal(featureRate(anchor, { key: 'shots', per90: true }), 1);
  assert.equal(featureRate(anchor, { key: 'pass_completion_pct', per90: false }), 80);
  assert.equal(featureRate({ ...anchor, shots: null }, { key: 'shots', per90: true }), null);
});

test('nearest neighbors exclude self, duplicate identity, other seasons and families', () => {
  const players = [anchor, player('duplicate', { player_id: 'same' }), player('near'), player('far'), player('different-family'), player('past', { season: '2023/2024' })];
  const vectors = { query: vector([0, 0]), duplicate: vector([0, 0]), near: vector([1, 0]), far: vector([3, 4]), 'different-family': vector([0, 0], 'DF'), past: vector([0, 0]) };
  const result = rankSimilarProfiles(players, vectors, anchor);
  assert.deepEqual(result.neighbors.map(item => item.player.profile_id), ['near', 'far']);
  assert.equal(result.neighbors[1].distance, 5);
});

test('cross-league candidates are unique people and optional league filter applies', () => {
  const players = [player('a', { player_id: 'person', league: 'Serie A' }), player('b', { player_id: 'person', league: 'La Liga' }), player('c')];
  const vectors = { query: vector([0]), a: vector([1]), b: vector([2]), c: vector([3]) };
  assert.deepEqual(rankSimilarProfiles(players, vectors, anchor).neighbors.map(item => item.player.profile_id), ['a', 'c']);
  assert.deepEqual(rankSimilarProfiles(players, vectors, anchor, { sameLeague: true }).neighbors.map(item => item.player.profile_id), ['b', 'c']);
});

test('feature contributions reconcile with squared distance, including an exact match', () => {
  const features = [{ key: 'shots', per90: true }, { key: 'pass_completion_pct', per90: false }];
  const result = rankSimilarProfiles([player('a')], { query: vector([0, 0]), a: vector([3, 4]) }, anchor, { features }).neighbors[0];
  assert.equal(result.differences.reduce((sum, value) => sum + value.squaredContribution, 0), result.distance ** 2);
  assert.equal(result.differences.reduce((sum, value) => sum + value.share, 0), 1);
  const exact = rankSimilarProfiles([player('a')], { query: vector([0, 0]), a: vector([0, 0]) }, anchor, { features }).neighbors[0];
  assert.equal(exact.distance, 0);
  assert.ok(exact.differences.every(item => item.share === 0));
});

test('missing query vectors do not fabricate model recommendations', () => {
  assert.deepEqual(rankSimilarProfiles([player('a')], {}, anchor), { neighbors: [], candidateCount: 0 });
});

test('shipped model files match base data, hashes, feature width and chronology', async () => {
  const root = new URL('../dist/', import.meta.url);
  const manifest = JSON.parse(await readFile(new URL('data/model_manifest.json', root), 'utf8'));
  const base = JSON.parse(await readFile(new URL('data/manifest.json', root), 'utf8'));
  assert.equal(manifest.source_dataset_version, base.historical_dataset_version);
  assert.ok(manifest.training_seasons.every(season => season < manifest.validation_season));
  assert.ok(manifest.validation_season < manifest.evaluation_season);
  let count = 0;
  for (const file of manifest.seasons) {
    const bytes = await readFile(new URL(file.path, root));
    assert.equal(createHash('sha256').update(bytes).digest('hex'), file.sha256);
    const data = JSON.parse(bytes);
    assert.equal(data.model_id, manifest.model_id);
    assert.equal(Object.keys(data.profiles).length, file.profiles);
    for (const item of Object.values(data.profiles)) {
      assert.equal(item.z.length, manifest.features.length);
      assert.ok(item.z.every(Number.isFinite));
      assert.ok(item.cluster >= 0 && item.cluster < manifest.families[item.family].k);
    }
    count += file.profiles;
  }
  assert.equal(count, 13762);
});
