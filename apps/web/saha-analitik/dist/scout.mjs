// Pure helpers behind the scouting cards, spotlight and value trend. No DOM access here.

// Per-position metrics shown on cards and used for strengths / development areas.
// `lowerIsBetter` metrics are inverted when ranking (a goalkeeper conceding less is better).
export const SCOUT_METRICS = {
  GK: [
    { key: 'saves', label: 'Kurtarış', short: 'Kurtarış' },
    { key: 'clean_sheets', label: 'Gol yemeden bitirme', short: 'Gol yemeden' },
    { key: 'goals_against', label: 'Yenilen gol', short: 'Yenilen gol', lowerIsBetter: true },
  ],
  DF: [
    { key: 'tackles_won', label: 'Kazanılan müdahale', short: 'Müdahale' },
    { key: 'interceptions', label: 'Top kesme', short: 'Top kesme' },
    { key: 'clearances', label: 'Uzaklaştırma', short: 'Uzaklaştırma' },
    { key: 'progressive_passes', label: 'İlerletici pas', short: 'İleri pas' },
    { key: 'assists', label: 'Asist', short: 'Asist' },
    { key: 'pass_completion_pct', label: 'Pas isabeti', short: 'Pas %', percent: true },
  ],
  MF: [
    { key: 'key_passes', label: 'Kilit pas', short: 'Kilit pas' },
    { key: 'progressive_passes', label: 'İlerletici pas', short: 'İleri pas' },
    { key: 'assists', label: 'Asist', short: 'Asist' },
    { key: 'goals', label: 'Gol', short: 'Gol' },
    { key: 'tackles_won', label: 'Kazanılan müdahale', short: 'Müdahale' },
    { key: 'interceptions', label: 'Top kesme', short: 'Top kesme' },
    { key: 'pass_completion_pct', label: 'Pas isabeti', short: 'Pas %', percent: true },
  ],
  FW: [
    { key: 'goals', label: 'Gol', short: 'Gol' },
    { key: 'expected_goals', label: 'Beklenen gol (xG)', short: 'xG' },
    { key: 'shots', label: 'Şut', short: 'Şut' },
    { key: 'assists', label: 'Asist', short: 'Asist' },
    { key: 'key_passes', label: 'Kilit pas', short: 'Kilit pas' },
    { key: 'progressive_carries', label: 'İlerletici taşıma', short: 'Taşıma' },
  ],
};

export const family = player => (player?.position_families || [])[0] || player?.reported_primary_position || 'MF';

// Rate of a metric: counts per 90 minutes, percentages as-is. Null when unavailable.
export function rate(player, metric) {
  const value = player?.[metric.key];
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return null;
  if (metric.percent) return Number(value);
  return player.minutes > 0 ? 90 * Number(value) / player.minutes : null;
}

// First three metrics with data for this player's position (the current season lacks xG/passing).
export function cardMetrics(player) {
  return (SCOUT_METRICS[family(player)] || SCOUT_METRICS.MF)
    .map(metric => ({ ...metric, value: rate(player, metric) }))
    .filter(metric => metric.value !== null)
    .slice(0, 3);
}

// Minimum minutes for a fair comparison group: lower in the in-progress season.
export const peerMinutes = season => (season === '2026/2027' ? 270 : 900);

// Percentile rank (0-100, mid-rank for ties) of every position metric against same-season peers.
export function percentileReport(player, players, minimumMinutes = peerMinutes(player?.season)) {
  const fam = family(player);
  const peers = players.filter(other => family(other) === fam && (other.minutes ?? 0) >= minimumMinutes && other.core_quality_ok !== false);
  const metrics = [];
  if ((player?.minutes ?? 0) < minimumMinutes) return { peers: peers.length, minimumMinutes, metrics, eligible: false };
  for (const metric of SCOUT_METRICS[fam] || []) {
    const own = rate(player, metric);
    if (own === null) continue;
    const values = peers.map(other => rate(other, metric)).filter(value => value !== null);
    if (values.length < 20) continue;
    const below = values.filter(value => value < own).length;
    const equal = values.filter(value => value === own).length;
    let percentile = 100 * (below + 0.5 * equal) / values.length;
    if (metric.lowerIsBetter) percentile = 100 - percentile;
    metrics.push({ ...metric, value: own, percentile: Math.round(percentile), compared: values.length });
  }
  metrics.sort((a, b) => b.percentile - a.percentile);
  return {
    peers: peers.length, minimumMinutes, eligible: true, metrics,
    strengths: metrics.filter(metric => metric.percentile >= 75).slice(0, 3),
    weaknesses: metrics.filter(metric => metric.percentile <= 30).reverse().slice(0, 3),
  };
}

// Value history rows: [season, value_eur, kind] where kind 's' = source record, 'm' = model estimate.
export function valueSeries(rows) {
  return (rows || [])
    .filter(row => Array.isArray(row) && Number.isFinite(row[1]))
    .map(([season, value, kind]) => ({ season, value, estimated: kind === 'm' }))
    .sort((a, b) => a.season.localeCompare(b.season));
}

export const SHORTLIST_KEY = 'saha.shortlist.v1';
export const SHORTLIST_LIMIT = 60;

// Minimal, serialisable snapshot of a player kept in the shortlist.
export function shortlistEntry(player) {
  const value = player.market_value || {};
  return {
    profile_id: player.profile_id, player_id: player.player_id, player_name: player.player_name, season: player.season,
    league: player.league, clubs: player.clubs || [], position_families: player.position_families || [], subrole: player.subrole || null,
    subrole_basis: player.subrole_basis || null, side: player.side || null, age_reported: player.age_reported ?? null, minutes: player.minutes ?? null,
    nation_labels: player.nation_labels || [], value_eur: Number.isFinite(value.value_eur) ? value.value_eur : null, value_kind: value.kind || null,
  };
}

export function toggleShortlist(list, player) {
  if (list.some(item => item.profile_id === player.profile_id)) return { list: list.filter(item => item.profile_id !== player.profile_id), added: false, full: false };
  if (list.length >= SHORTLIST_LIMIT) return { list, added: false, full: true };
  return { list: [...list, shortlistEntry(player)], added: true, full: false };
}

// "se SWE" -> "SWE"; FBref nation labels carry a lowercase ISO-2 prefix.
export const nationCode = player => String((player?.nation_labels || [])[0] || '').split(' ').pop() || '';
