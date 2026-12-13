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

// First-half 2025/26 advanced statistics (FBref removed these fields on 20 January 2026).
export const FIRST_HALF_FIELDS = [
  ['xg', 'Beklenen gol (xG)'], ['npxg', 'Penaltısız xG'], ['xag', 'Beklenen asist (xA)'], ['shots', 'Şut'], ['key_passes', 'Kilit pas'],
  ['shot_creating_actions', 'Şut yaratan aksiyon'], ['passes_penalty_area', 'Ceza sahasına pas'], ['progressive_passes', 'İlerletici pas'],
  ['progressive_carries', 'İlerletici taşıma'], ['progressive_receptions', 'İlerletici pas alma'], ['pass_completion_pct', 'Pas isabeti (%)', true],
  ['tackles', 'Müdahale'], ['tackles_won', 'Kazanılan müdahale'], ['interceptions', 'Pas arası'], ['clearances', 'Uzaklaştırma'],
  ['blocks', 'Blok'], ['recoveries', 'Top kazanma'], ['aerials_won_pct', 'Hava topu (%)', true], ['takeons_won', 'Başarılı dripling'], ['touches', 'Topla buluşma'],
];

export function firstHalfRows(advanced, mode = 'total') {
  if (!advanced || !advanced.minutes) return [];
  return FIRST_HALF_FIELDS.filter(([key]) => Number.isFinite(advanced[key])).map(([key, label, percent]) => {
    const raw = advanced[key];
    const value = percent || mode !== 'per90' ? raw : 90 * raw / advanced.minutes;
    return { key, label, value, digits: percent ? 1 : mode === 'per90' ? 2 : Number.isInteger(raw) ? 0 : 1 };
  });
}

// Basic season-end statistics that survived FBref's Opta removal (2025/26, 2026/27). [key, label, rate, unit]
export const SEASON_EXTRA_FIELDS = [
  ['shots_on_target', 'İsabetli şut', true], ['crosses', 'Orta', true], ['tackles_won', 'Kazanılan müdahale', true],
  ['fouls_drawn', 'Kazanılan faul', true], ['fouls_committed', 'Yapılan faul', true], ['offsides', 'Ofsayt', true],
  ['yellow_cards', 'Sarı kart', false], ['red_cards', 'Kırmızı kart', false], ['starts', 'İlk 11', false],
  ['complete_matches', 'Tam maç', false], ['sub_appearances', 'Yedekten giriş', false],
  ['on_goals_for', 'Sahadayken atılan gol', true], ['on_goals_against', 'Sahadayken yenilen gol', true], ['plus_minus', 'Artı/eksi', true],
  ['gk_saves', 'Kurtarış', true], ['gk_shots_on_target_against', 'Kaleye isabetli şut', true], ['gk_save_pct', 'Kurtarış oranı', false, '%'],
  ['gk_goals_against', 'Yenilen gol', true], ['gk_clean_sheets', 'Gol yememe', false], ['gk_penalties_saved', 'Kurtarılan penaltı', false],
];

export function seasonExtraRows(player, mode = 'total') {
  const extras = player?.season_extras;
  if (!extras) return [];
  return SEASON_EXTRA_FIELDS.filter(([key]) => Number.isFinite(extras[key])).map(([key, label, rate, unit]) => {
    const perMatch = mode === 'per90' && rate && player.minutes > 0;
    const value = perMatch ? 90 * extras[key] / player.minutes : extras[key];
    return { key, label: unit ? `${label} (${unit})` : label, value, digits: perMatch ? 2 : Number.isInteger(value) ? 0 : 1, signed: key === 'plus_minus' };
  });
}

// "se SWE" -> "SWE"; FBref nation labels carry a lowercase ISO-2 prefix.
export const nationCode = player => String((player?.nation_labels || [])[0] || '').split(' ').pop() || '';
