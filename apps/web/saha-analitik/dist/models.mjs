export function featureRate(player, feature) {
  const value = player[feature.key];
  if (value === null || value === undefined || !Number.isFinite(value)) return null;
  return feature.per90 ? (player.minutes > 0 ? value * 90 / player.minutes : null) : value;
}

export function rankSimilarProfiles(players, embeddings, anchor, { sameLeague = false, limit = 5, features = [] } = {}) {
  const query = embeddings[anchor.profile_id];
  if (!query) return { neighbors: [], candidateCount: 0 };
  const unique = new Map();
  for (const player of players) {
    const vector = embeddings[player.profile_id];
    if (!vector || vector.family !== query.family || player.season !== anchor.season || player.player_id === anchor.player_id) continue;
    if (sameLeague && player.league !== anchor.league) continue;
    if (vector.z.length !== query.z.length || vector.z.some(value => !Number.isFinite(value))) continue;
    const terms = vector.z.map((value, index) => (value - query.z[index]) ** 2);
    const squaredDistance = terms.reduce((sum, value) => sum + value, 0);
    const result = { player, distance: Math.sqrt(squaredDistance), differences: features.map((feature, index) => ({
      ...feature, anchor: featureRate(anchor, feature), candidate: featureRate(player, feature),
      squaredContribution: terms[index], share: squaredDistance > 0 ? terms[index] / squaredDistance : 0,
    })).sort((a, b) => b.squaredContribution - a.squaredContribution) };
    const previous = unique.get(player.player_id);
    if (!previous || result.distance < previous.distance || (result.distance === previous.distance && player.profile_id < previous.player.profile_id)) unique.set(player.player_id, result);
  }
  const results = [...unique.values()].sort((a, b) => a.distance - b.distance || a.player.profile_id.localeCompare(b.player.profile_id));
  return { neighbors: results.slice(0, limit), candidateCount: results.length };
}
