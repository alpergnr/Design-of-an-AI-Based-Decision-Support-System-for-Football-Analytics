export const POSITIONS = { GK: 'Kaleci', DF: 'Defans', MF: 'Orta saha', FW: 'Forvet' };
export const LEAGUE_SHORT = { 'Premier League': 'İngiltere', 'La Liga': 'İspanya', 'Serie A': 'İtalya', Bundesliga: 'Almanya', 'Ligue 1': 'Fransa' };
export const METRICS = [
  { key: 'minutes', label: 'Oynama süresi', unit: 'dk', rate: false, digits: 0 },
  { key: 'goals', label: 'Gol', rate: true, digits: 0 },
  { key: 'assists', label: 'Asist', rate: true, digits: 0 },
  { key: 'expected_goals', label: 'Beklenen gol (xG)', rate: true, digits: 1 },
  { key: 'non_penalty_xg', label: 'Penaltısız xG', rate: true, digits: 1 },
  { key: 'shots', label: 'Şut', rate: true, digits: 0 },
  { key: 'progressive_passes', label: 'İlerletici pas', rate: true, digits: 0 },
  { key: 'progressive_carries', label: 'İlerletici taşıma', rate: true, digits: 0 },
  { key: 'key_passes', label: 'Kilit pas', rate: true, digits: 0 },
  { key: 'passes_completed', label: 'Tamamlanan pas', rate: true, digits: 0 },
  { key: 'pass_completion_pct', label: 'Pas isabeti', unit: '%', rate: false, digits: 1 },
  { key: 'tackles', label: 'Müdahale', rate: true, digits: 0 },
  { key: 'interceptions', label: 'Pas arası', rate: true, digits: 0 },
  { key: 'clearances', label: 'Uzaklaştırma', rate: true, digits: 0 },
  { key: 'saves', label: 'Kurtarış', rate: true, digits: 0 },
  { key: 'goals_against', label: 'Yenilen gol', rate: true, digits: 0 },
];
export const normalizeSearch = (value) => String(value ?? '').normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase().replace(/ı/g, 'i');
export const initials = (name) => String(name).split(/\s+/).filter(Boolean).slice(0, 2).map(word => word[0]).join('').toLocaleUpperCase('tr');
export const shortSeason = (value) => String(value).replace(/\/(\d{2})(\d{2})$/, '/$2');
export const escapeHTML = (value) => String(value ?? '').replace(/[&<>"']/g, character => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[character]));

export function metricValue(player, key, mode = 'total') {
  const value = player?.[key];
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return null;
  const metric = METRICS.find(item => item.key === key);
  if (mode === 'per90' && metric?.rate) return player.minutes > 0 ? 90 * Number(value) / player.minutes : null;
  return Number(value);
}

export function formatNumber(value, digits = 0) {
  return value === null || value === undefined || !Number.isFinite(Number(value)) ? '—' : new Intl.NumberFormat('tr-TR', { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(Number(value));
}

export function metricText(player, key, mode) {
  const metric = METRICS.find(item => item.key === key);
  return formatNumber(metricValue(player, key, mode), mode === 'per90' && metric?.rate ? 2 : (metric?.digits ?? 0));
}

export function filterPlayers(players, filters) {
  const query = normalizeSearch(filters.query).trim();
  return players.filter(player => {
    if (filters.league && player.league !== filters.league) return false;
    if (filters.position?.startsWith('sub:')) { if (player.subrole !== filters.position.slice(4)) return false; }
    else if (filters.position && !player.position_families.includes(filters.position)) return false;
    if ((player.minutes ?? 0) < Number(filters.minimumMinutes || 0)) return false;
    if (filters.ageMin && !((player.age_reported ?? -1) >= filters.ageMin)) return false;
    if (filters.ageMax && !((player.age_reported ?? 999) <= filters.ageMax)) return false;
    if (filters.foot && player.foot !== filters.foot) return false;
    if (filters.maxValue && !(Number.isFinite(player.market_value?.value_eur) && player.market_value.value_eur <= filters.maxValue)) return false;
    if (!filters.includeReview && !player.core_quality_ok) return false;
    return !query || normalizeSearch(`${player.player_name} ${player.clubs.join(' ')}`).includes(query);
  });
}

export const marketValue = player => (Number.isFinite(player?.market_value?.value_eur) ? player.market_value.value_eur : null);
const sortValue = (player, key, mode) => key === 'player_name' ? player.player_name : key === 'age_reported' ? player.age_reported : key === 'value_eur' ? marketValue(player) : metricValue(player, key, mode);

export function sortPlayers(players, key, direction = 'desc', mode = 'total') {
  const sign = direction === 'asc' ? 1 : -1;
  return [...players].sort((a, b) => {
    const first = sortValue(a, key, mode);
    const second = sortValue(b, key, mode);
    if (first === null || first === undefined) return second === null || second === undefined ? a.profile_id.localeCompare(b.profile_id) : 1;
    if (second === null || second === undefined) return -1;
    const compared = typeof first === 'string' ? first.localeCompare(second, 'tr') : first - second;
    return compared * sign || a.player_name.localeCompare(b.player_name, 'tr') || a.profile_id.localeCompare(b.profile_id);
  });
}

export function toggleCompare(selected, player, maximum = 3) {
  if (selected.some(item => item.profile_id === player.profile_id)) return { players: selected.filter(item => item.profile_id !== player.profile_id), full: false };
  if (selected.length >= maximum) return { players: selected, full: true };
  return { players: [...selected, player], full: false };
}

export function historyBySeason(history) {
  const grouped = new Map();
  for (const row of history) {
    const group = grouped.get(row.season) ?? { season: row.season, leagues: [], clubs: [], minutes: 0, appearances: 0, goals: 0, assists: 0, expected_goals: 0, progressive_passes: 0, core_quality_ok: true };
    for (const key of ['minutes', 'appearances', 'goals', 'assists', 'expected_goals', 'progressive_passes']) group[key] = group[key] === null || row[key] === null ? null : group[key] + row[key];
    group.leagues = [...new Set([...group.leagues, row.league])];
    group.clubs = [...new Set([...group.clubs, ...row.clubs])];
    group.core_quality_ok &&= Boolean(row.core_quality_ok);
    grouped.set(row.season, group);
  }
  return [...grouped.values()].sort((a, b) => a.season.localeCompare(b.season));
}

export function csvCell(value) {
  let text = value === null || value === undefined ? '' : String(value);
  if (/^[=+@-]/.test(text)) text = "'" + text;
  return '"' + text.replace(/"/g, '""') + '"';
}

export function playerCSV(players, mode = 'total') {
  const metrics = ['minutes', 'goals', 'assists', 'expected_goals', 'progressive_passes', 'progressive_carries', 'key_passes', 'pass_completion_pct'];
  const header = ['Oyuncu', 'Sezon', 'Lig', 'Kulüp', 'Mevki', 'Ölçek', ...metrics, 'Kimlik durumu', 'Değer EUR', 'Değer türü', 'Aralık alt EUR', 'Aralık üst EUR', 'Kaynak değer tarihi', 'Kaynak kontrol tarihi', 'Tahmin hazırlama tarihi', 'Değer model sürümü', 'Son arşiv değeri EUR', 'Son arşiv tarihi', 'Güncellik doğrulandı', 'Deneysel model EUR', 'Deneysel model alt EUR', 'Deneysel model üst EUR', 'Deneysel model sürümü'];
  const rows = players.map(player => { const value = player.market_value || {}; const experimental = value.experimental_estimate || (value.kind === 'model_estimate' ? value : {}); return [player.player_name, player.season, player.league, player.clubs.join(' / '), player.position_families.join(','), mode === 'per90' ? '90 dakika başına (oranlar hariç)' : 'Toplam', ...metrics.map(key => metricValue(player, key, mode)), player.identity_status, value.value_eur, value.kind, value.lower_eur, value.upper_eur, value.valuation_date, value.observed_at, value.estimate_generated_as_of, value.model_id, value.archive_value_eur, value.archive_valuation_date, value.is_verified_current, experimental.value_eur, experimental.lower_eur, experimental.upper_eur, experimental.model_id]; });
  return '\uFEFF' + [header, ...rows].map(row => row.map(csvCell).join(';')).join('\r\n');
}

export const SUBROLE_TR = { GK: 'Kaleci', CB: 'Stoper', FB: 'Bek', DM: 'Ön libero', CM: 'Merkez OS', AM: 'On numara', W: 'Kanat', ST: 'Santrfor' };
const SIDE_TR = { L: 'sol', R: 'sağ' };

export function subroleText(player, detailed = false) {
  if (!player?.subrole) return '';
  const name = SUBROLE_TR[player.subrole] + (player.side ? ` (${SIDE_TR[player.side]})` : '');
  const estimated = player.subrole_basis?.startsWith('classifier');
  if (!detailed) return (estimated ? '≈ ' : '') + name;
  if (estimated) return `${name} · istatistiksel tahmin %${Math.round(100 * (player.subrole_probability || 0))}`;
  return `${name} · kaynak etiketi (Haziran 2026)`;
}
