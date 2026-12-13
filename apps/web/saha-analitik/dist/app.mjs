import { POSITIONS, METRICS, escapeHTML as e, initials, shortSeason, formatNumber as n, metricText, metricValue, filterPlayers, sortPlayers, toggleCompare, historyBySeason, playerCSV } from './core.mjs';
import { rankSimilarProfiles } from './models.mjs';
import { initRobustSquad } from './robust.mjs';
import { initFindings } from './findings.mjs';
import { initAssistant } from './assistant.mjs';
import { subroleText, marketValue } from './core.mjs';
import { cardMetrics, percentileReport, peerMinutes, valueSeries, toggleShortlist, nationCode, family, SHORTLIST_KEY, firstHalfRows, seasonExtraRows } from './scout.mjs';
let showFindings = null;
let assistantApi = null;
let openAssistantOnStart = false;
let openSeasonPlayer = null;
let valueHistoryPromise = null;
import { valueCell, valuePanel, valueLabel, money } from './values.mjs';

const $ = selector => document.querySelector(selector);
const $$ = selector => [...document.querySelectorAll(selector)];
const state = { manifest: null, season: '', players: [], filtered: [], query: '', league: '', position: '', minimumMinutes: 600, includeReview: false, mode: 'total', sort: 'value_eur', direction: 'desc', ageMin: 0, ageMax: 0, foot: '', maxValue: 0, layout: 'grid', spotlight: null, shortlist: [], page: 1, pageSize: 24, selected: [], loading: true, loadError: '', view: 'kesif', activeProfile: null, historyMetric: 'goals' };
const cache = new Map();
const modelSeasonCache = new Map();
const neighborById = new Map();
let modelManifestPromise = null;
let sameLeagueNeighbors = false;
let historyPromise = null;
let requestId = 0;
let toastTimer;
const STORE = 'saha.research.selection.v1';

async function fetchJSON(path) {
  const url = new URL(path, document.baseURI);
  if (state.manifest) url.searchParams.set('v', state.manifest.dataset_version);
  const response = await fetch(url, { cache: 'no-cache' });
  if (!response.ok) throw new Error(`Veri dosyası yüklenemedi (${response.status}).`);
  return response.json();
}

function toast(message) {
  clearTimeout(toastTimer);
  $('#toast').textContent = message;
  $('#toast').hidden = false;
  toastTimer = setTimeout(() => { $('#toast').hidden = true; }, 4000);
}

function persistSelection() {
  try { localStorage.setItem(STORE, JSON.stringify({ version: state.manifest.dataset_version, players: state.selected })); } catch { /* Browser storage may be disabled; the session still works. */ }
}

function restoreSelection() {
  try {
    const stored = JSON.parse(localStorage.getItem(STORE) || 'null');
    if (stored?.version === state.manifest.dataset_version && Array.isArray(stored.players)) {
      state.selected = stored.players.filter(player => /^ps_[a-f0-9]{20}$/.test(player.profile_id) && typeof player.player_name === 'string' && Array.isArray(player.clubs) && Array.isArray(player.position_families)).slice(0, 3);
    }
  } catch { state.selected = []; }
}

function avatar(player, large = false) {
  return `<span class="avatar ${e(player.reported_primary_position)}${large ? ' large' : ''}" aria-hidden="true">${e(initials(player.player_name))}</span>`;
}

function updateModes() {
  $$('[data-mode]').forEach(button => {
    const active = button.dataset.mode === state.mode;
    button.classList.toggle('active', active);
    button.setAttribute('aria-pressed', String(active));
  });
}

function setView() {
  let requested = location.hash.slice(1);
  if (requested === 'asistan') { history.replaceState(null, '', '#' + (state.view || 'kesif')); requested = state.view || 'kesif'; if (assistantApi) assistantApi.open(); else openAssistantOnStart = true; }
  state.view = ['kesif', 'kisa-liste', 'karsilastir', 'veri', 'kadro', 'bulgular'].includes(requested) ? requested : 'kesif';
  const pages = { kesif: ['#explore-view', 'Keşfet'], 'kisa-liste': ['#shortlist-view', 'Kısa liste'], karsilastir: ['#compare-view', 'Karşılaştırma'], veri: ['#data-view', 'Veri ve yöntem'], kadro: ['#squad-view', 'Kadro planla'], bulgular: ['#findings-view', 'Bulgular'] };
  for (const [name, [selector]] of Object.entries(pages)) $(selector).hidden = name !== state.view;
  $$('[data-view]').forEach(link => {
    if (link.dataset.view === state.view) link.setAttribute('aria-current', 'page'); else link.removeAttribute('aria-current');
  });
  document.title = `${pages[state.view][1]} — saha.`;
  if (state.view === 'karsilastir') renderComparison();
  if (state.view === 'bulgular' && showFindings) showFindings();
  if (state.view === 'kisa-liste') renderShortlist();
  renderSelection();
}

async function loadSeason(season) {
  const currentRequest = ++requestId;
  state.season = season;
  state.loading = true;
  state.loadError = '';
  state.page = 1;
  $('#season-select').value = season;
  renderExplore();
  const file = state.manifest.seasons.find(item => item.season === season);
  try {
    if (!file) throw new Error('Sezon veri kapsamı içinde bulunamadı.');
    if (!cache.has(season)) cache.set(season, fetchJSON(file.path).catch(error => { cache.delete(season); throw error; }));
    const players = await cache.get(season);
    if (currentRequest !== requestId) return;
    if (!Array.isArray(players) || players.length !== file.profiles) throw new Error('Sezon kayıt sayısı kaynak bilgisiyle uyuşmuyor.');
    state.players = players;
  } catch (error) {
    if (currentRequest !== requestId) return;
    state.players = [];
    state.loadError = error.message;
  }
  if (currentRequest === requestId) { state.loading = false; renderExplore(); }
}

function renderExplore() {
  $('#result-season').textContent = `${shortSeason(state.season || '2024/2025')} sezonu`;
  const isCurrent = state.season === '2026/2027';
  const isReduced = ['2025/2026', '2026/2027'].includes(state.season);
  $$('[data-unavailable-current]').forEach(element => { element.hidden = isReduced; });
  if ($('#season-data-note')) {
    $('#season-data-note').textContent = isCurrent ? '2026/27 · İstatistik kaynağı: 20 Ekim 2026. Her oyuncuda değer karşılığı var. Son kaynak kaydı tarihiyle gösterilir; güncelliği doğrulanmadıysa açıkça işaretlenir. Kaynak kaydı eksikse deneysel tahmin kullanılır. xG ve ilerletici pas bu sezonun kaynağında yok. Kulüpler sezon içi gözlemlerdir.' : 'Arşiv sezonu · Fiyatlar kendi tarihleriyle gösterilir. Kaynak değeri eksikse geriye dönük model tahmini kullanılır. İstatistik ölçeği parasal değerleri değiştirmez.';
  }
  $('#export-button').disabled = true;
  if (state.loading) {
    $('#result-count').textContent = 'Veriler yükleniyor';
    $('#player-rows').innerHTML = '<tr><td colspan="10" class="table-state"><span class="loading-dot"></span> Sezonun oyuncu profilleri yükleniyor…</td></tr>';
    $('#player-cards').innerHTML = '<div class="cards-state"><span class="loading-dot"></span> Sezonun oyuncu profilleri yükleniyor…</div>';
    applyLayout();
    return;
  }
  if (state.loadError) {
    $('#result-count').textContent = 'Veri yüklenemedi';
    $('#player-rows').innerHTML = `<tr><td colspan="10" class="table-state"><strong class="empty-title">Veriye ulaşılamadı</strong><span class="empty-detail">${e(state.loadError)}</span><br><button class="button secondary" data-retry-season>Tekrar dene</button></td></tr>`;
    $('#player-cards').innerHTML = `<div class="cards-state"><strong class="empty-title">Veriye ulaşılamadı</strong><span class="empty-detail">${e(state.loadError)}</span><button class="button secondary" data-retry-season>Tekrar dene</button></div>`;
    applyLayout();
    return;
  }
  state.filtered = sortPlayers(filterPlayers(state.players, state), state.sort, state.direction, state.mode);
  const count = state.filtered.length;
  const pages = Math.max(1, Math.ceil(count / state.pageSize));
  state.page = Math.max(1, Math.min(state.page, pages));
  const start = (state.page - 1) * state.pageSize;
  const visible = state.filtered.slice(start, start + state.pageSize);
  $('#result-count').textContent = `${n(count)} oyuncu kriterlerle eşleşti`;
  if (!state.spotlight || state.spotlight.season !== state.season || !state.filtered.some(item => item.profile_id === state.spotlight.profile_id)) state.spotlight = state.filtered[0] || null;
  $('#player-cards').innerHTML = visible.map(playerCard).join('');
  applyLayout(); renderSpotlight(); syncSortSelect();
  $('#export-button').disabled = count === 0;
  $('#page-description').textContent = count ? `${n(start + 1)}–${n(Math.min(start + state.pageSize, count))} / ${n(count)} profil` : '0 profil';
  $('#page-number').textContent = `${state.page} / ${pages}`;
  $('#previous-page').disabled = state.page <= 1;
  $('#next-page').disabled = state.page >= pages;
  $('#table-caption').textContent = `${shortSeason(state.season)} oyuncu profilleri. Ölçek: ${state.mode === 'per90' ? 'sayım metriklerinde 90 dakika başına' : 'sezon toplamları'}. Oyuncu adı detayları açar.`;
  $$('[data-sort]').forEach(button => {
    const active = button.dataset.sort === state.sort;
    button.querySelector('span').textContent = active ? (state.direction === 'desc' ? '↓' : '↑') : '';
    if (active) button.closest('th').setAttribute('aria-sort', state.direction === 'desc' ? 'descending' : 'ascending'); else button.closest('th').removeAttribute('aria-sort');
  });
  if (!count) {
    $('#player-rows').innerHTML = '<tr><td colspan="10" class="table-state"><strong class="empty-title">Bu filtrelerde profil bulunamadı.</strong><span class="empty-detail">Aramayı veya minimum dakika filtresini değiştirebilirsin.</span><br><button class="button secondary" data-reset-filters>Filtreleri sıfırla</button></td></tr>';
    $('#player-cards').innerHTML = '<div class="cards-state"><strong class="empty-title">Bu filtrelerde oyuncu bulunamadı.</strong><span class="empty-detail">Yaş, değer veya dakika filtresini gevşetmeyi dene.</span><button class="button secondary" data-reset-filters>Filtreleri sıfırla</button></div>';
    applyLayout(); renderSpotlight();
    return;
  }
  $('#player-rows').innerHTML = visible.map(player => {
    const selected = state.selected.some(item => item.profile_id === player.profile_id);
    return `<tr data-profile="${e(player.profile_id)}" class="${selected ? 'selected-row' : ''}"><td><div class="player-cell">${avatar(player)}<div><button class="player-link" data-open-profile="${e(player.profile_id)}">${e(player.player_name)}</button><span class="player-subline">${e(player.clubs.join(' / '))} <span aria-hidden="true">·</span> ${e(player.league)}</span></div></div></td><td><span class="position-label" title="${e(player.position_families.map(position => POSITIONS[position]).join(', '))}">${e(player.position_families.join(' / '))}</span>${player.subrole && player.subrole !== 'GK' ? `<span class="subrole-label ${player.subrole_basis?.startsWith('classifier') ? 'estimated' : ''}" title="${e(subroleText(player, true))}">${e(subroleText(player))}</span>` : ''}</td><td class="number" title="Kaynakta bildirilen yaş">${n(player.age_reported)}</td><td class="number">${n(player.minutes)}</td><td class="number">${metricText(player, 'goals', state.mode)}</td><td class="number">${metricText(player, 'assists', state.mode)}</td><td class="number valuation-cell">${valueCell(player.market_value)}</td><td class="number metric-emphasis ${isReduced ? 'hidden-stat' : ''}">${metricText(player, 'expected_goals', state.mode)}</td><td class="number progressive-column ${isReduced ? 'hidden-stat' : ''}">${metricText(player, 'progressive_passes', state.mode)}</td><td><button class="compare-add ${selected ? 'selected' : ''}" data-compare="${e(player.profile_id)}" aria-label="${selected ? 'Karşılaştırmadan çıkar' : 'Karşılaştırmaya ekle'}: ${e(player.player_name)}" aria-pressed="${selected}">${selected ? '✓' : '+'}</button></td></tr>`;
  }).join('');
}


// ------------------------------------------------------------------ cards, spotlight, insights, shortlist
const TREND_COLORS = ['#65a30d', '#3b82f6', '#6366f1'];
const VALUE_STEPS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 16, 18, 20, 22, 25, 28, 30, 35, 40, 45, 50, 55, 60, 70, 80, 90, 100, 110, 120, 130, 150, 170, 200, 230, 260, 300, 350, 400];
const isSaved = player => state.shortlist.some(item => item.profile_id === player.profile_id);
const isCompared = player => state.selected.some(item => item.profile_id === player.profile_id);
const metricShown = metric => metric.percent ? `%${n(metric.value, 0)}` : n(metric.value, 2);
const bookmarkIcon = filled => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4h10v16l-5-3.5L7 20z" ${filled ? 'fill="currentColor"' : ''}/></svg>`;

function avatarWithNation(player, large = false) {
  const nation = nationCode(player);
  return `<span class="avatar-wrap">${avatar(player, large)}${nation ? `<span class="nation-tag">${e(nation)}</span>` : ''}</span>`;
}

function roleText(player) {
  return player.subrole && player.subrole !== 'GK' ? subroleText(player) : POSITIONS[family(player)] || '';
}

function playerCard(player) {
  const value = player.market_value;
  const active = state.spotlight?.profile_id === player.profile_id;
  const metrics = cardMetrics(player);
  return `<article class="player-card${active ? ' active' : ''}" data-card="${e(player.profile_id)}" tabindex="0" aria-label="${e(player.player_name)} kartı">
    <div class="card-top">${avatarWithNation(player)}<div class="card-identity"><h3>${e(player.player_name)}</h3><p>${e(roleText(player))}</p><p class="muted">Yaş: ${n(player.age_reported)}</p><p class="card-club" title="${e(player.league)}">${e(player.clubs.join(' / '))}</p></div></div>
    <div class="card-figures"><div><span>Piyasa değeri</span><strong>${value && Number.isFinite(value.value_eur) ? money(value.value_eur) : '—'}</strong><small class="${value?.kind === 'model_estimate' ? 'estimated' : ''}">${value ? e(valueLabel(value)) : 'Değer yok'}</small></div><div><span>Dakika</span><strong>${n(player.minutes)}</strong><small>${n(player.appearances)} maç</small></div></div>
    <div class="card-metrics">${metrics.map(metric => `<div><strong>${metricShown(metric)}</strong><span>${e(metric.short)}${metric.percent ? '' : '/90'}</span></div>`).join('') || '<div class="wide"><span>Bu sezonda yeterli istatistik yok</span></div>'}</div>
    <div class="card-actions"><button class="button card-open${active ? ' lime' : ''}" data-open-profile="${e(player.profile_id)}" type="button">Profili incele <span aria-hidden="true">→</span></button><button class="icon-square${isCompared(player) ? ' on' : ''}" data-compare="${e(player.profile_id)}" type="button" aria-pressed="${isCompared(player)}" title="${isCompared(player) ? 'Karşılaştırmadan çıkar' : 'Karşılaştırmaya ekle'}">${isCompared(player) ? '✓' : '+'}</button><button class="icon-square${isSaved(player) ? ' on' : ''}" data-shortlist="${e(player.profile_id)}" type="button" aria-pressed="${isSaved(player)}" title="${isSaved(player) ? 'Kısa listeden çıkar' : 'Kısa listeye ekle'}">${bookmarkIcon(isSaved(player))}</button></div>
  </article>`;
}

function applyLayout() {
  const grid = state.layout === 'grid';
  $('#player-cards').hidden = !grid;
  $('.table-card').classList.toggle('list-hidden', grid);
  $$('[data-layout]').forEach(button => { const active = button.dataset.layout === state.layout; button.classList.toggle('active', active); button.setAttribute('aria-pressed', String(active)); });
}

function syncSortSelect() {
  const wanted = `${state.sort}:${state.direction}`;
  const select = $('#sort-select');
  if ([...select.options].some(option => option.value === wanted)) select.value = wanted;
}

function renderSpotlight() {
  const player = state.spotlight;
  const button = $('#ask-assistant');
  button.disabled = !player;
  $('#callout-title').textContent = player ? `${player.player_name} hakkında veriye sor` : 'Seçili oyuncu hakkında veriye sor';
  $('#callout-detail').textContent = player ? 'Asistan profil, sezon geçmişi, benzer oyuncular ve değer bilgisini veritabanından getirir; her sayıyı denetler.' : 'Bir oyuncu seç; asistan profil, benzer oyuncular ve değer bilgisini veritabanından getirsin.';
  if (!player) { $('#spotlight-body').innerHTML = '<p class="muted-small">Bir kartı seçtiğinde burada güçlü yönleri ve gelişim alanları görünür.</p>'; $('#spotlight-id').textContent = ''; return; }
  $('#spotlight-id').textContent = `${shortSeason(player.season)} · ${player.league}`;
  const report = percentileReport(player, state.players);
  const item = metric => `<li><span>${e(metric.label)}${metric.percent ? '' : ' / 90'}: <strong>${metricShown(metric)}</strong></span><em>%${metric.percentile} yüzdelik</em></li>`;
  const lists = !report.eligible
    ? `<p class="muted-small">Yüzdelik karşılaştırma için bu sezonda en az ${n(report.minimumMinutes)} dakika gerekir (oyuncu: ${n(player.minutes)} dk).</p>`
    : `<div class="trait-col good"><h4>Güçlü yönleri</h4>${report.strengths.length ? `<ul>${report.strengths.map(item).join('')}</ul>` : '<p class="muted-small">Mevkisinde %75 yüzdeliği geçen metrik yok.</p>'}</div><div class="trait-col warn"><h4>Gelişim alanları</h4>${report.weaknesses.length ? `<ul>${report.weaknesses.map(item).join('')}</ul>` : '<p class="muted-small">%30 yüzdeliğin altında kalan metrik yok.</p>'}</div>`;
  const ga = Number.isFinite(player.goals) && Number.isFinite(player.assists) ? player.goals + player.assists : null;
  $('#spotlight-body').innerHTML = `<div class="spot-grid"><div class="spot-identity">${avatarWithNation(player, true)}<div><div class="spot-name"><h4>${e(player.player_name)}</h4>${player.subrole ? `<span class="chip">${e(player.subrole)}</span>` : ''}</div><p>${e(roleText(player))} · ${n(player.age_reported)} yaş${player.foot ? ` · ${player.foot === 'left' ? 'sol' : player.foot === 'right' ? 'sağ' : 'çift'} ayak` : ''}</p><p class="spot-club">${e(player.clubs.join(' / '))}</p></div></div><div class="spot-figures"><div><span>Değer</span><strong>${player.market_value ? money(player.market_value.value_eur) : '—'}</strong></div><div><span>Dakika</span><strong>${n(player.minutes)}'</strong></div><div><span>Gol + asist</span><strong>${n(ga)}</strong></div></div><div class="spot-traits">${lists}</div></div><div class="spot-foot"><p>${report.eligible ? `Yüzdelikler: ${e(shortSeason(player.season))} sezonunda aynı ana mevkide en az ${n(report.minimumMinutes)} dakika oynayan ${n(report.peers)} oyuncuya göre, 90 dakika başına. Kalite puanı değil, betimsel karşılaştırmadır.` : 'Yüzdelikler aynı sezon ve ana mevkideki oyuncularla hesaplanır.'}</p><div class="spot-actions"><button class="button secondary" data-shortlist="${e(player.profile_id)}" type="button">${bookmarkIcon(isSaved(player))}${isSaved(player) ? 'Kısa listede' : 'Kısa listeye ekle'}</button><button class="button dark" data-open-profile="${e(player.profile_id)}" type="button">Detaylı profili aç <span aria-hidden="true">↗</span></button></div></div>`;
  renderTrend();
}

function renderMiniCompare() {
  const players = state.selected;
  $('#mini-compare-count').textContent = `${players.length} oyuncu seçildi`;
  if (!players.length) { $('#mini-compare').innerHTML = '<div class="mini-empty"><p>Kartlardaki <strong>+</strong> düğmesiyle en fazla üç oyuncu seç; metrikler burada yan yana çizilir.</p></div>'; return; }
  const rows = [
    { key: 'minutes', label: 'Oynanan süre (dk)', get: p => p.minutes, fmt: v => `${n(v)}'` },
    { key: 'pass_completion_pct', label: 'Pas isabeti %', get: p => p.pass_completion_pct, fmt: v => `%${n(v, 0)}` },
    ...['goals', 'assists', 'expected_goals', 'key_passes', 'progressive_passes', 'tackles_won', 'interceptions'].map(key => ({ key, label: `${METRICS.find(m => m.key === key)?.label || (key === 'tackles_won' ? 'Kazanılan müdahale' : key)} (p90)`, get: p => (Number.isFinite(p[key]) && p.minutes > 0 ? 90 * p[key] / p.minutes : null), fmt: v => n(v, 2) })),
  ].map(row => ({ ...row, values: players.map(row.get).map(v => (Number.isFinite(v) ? v : null)) })).filter(row => row.values.some(v => v !== null));
  const legend = `<div class="legend">${players.map((p, i) => `<span style="--c:${TREND_COLORS[i]}"><i></i>${e(p.player_name)} <small>${e(shortSeason(p.season))}</small></span>`).join('')}</div>`;
  $('#mini-compare').innerHTML = legend + `<div class="bar-rows">${rows.map(row => { const max = Math.max(...row.values.filter(v => v !== null), 0) || 1; return `<div class="bar-row"><div class="bar-label"><span>${e(row.label)}</span><span class="bar-values">${row.values.map((v, i) => `<b style="color:${TREND_COLORS[i]}">${v === null ? '—' : row.fmt(v)}</b>`).join('')}</span></div><div class="bar-tracks" style="grid-template-columns:repeat(${players.length},1fr)">${row.values.map((v, i) => `<span class="track"><span style="width:${v === null ? 0 : Math.max(3, 100 * v / max)}%;background:${TREND_COLORS[i]}"></span></span>`).join('')}</div></div>`; }).join('')}</div>`;
}

// Round an axis maximum up to 1, 2, 2.5 or 5 x 10^k so quarter ticks are readable.
function niceCeiling(value) {
  const power = 10 ** Math.floor(Math.log10(value));
  return [1, 2, 2.5, 5, 10].map(step => step * power).find(step => step >= value);
}

function valueHistory() {
  if (!valueHistoryPromise) valueHistoryPromise = fetchJSON('data/value_history.json').then(data => data.players || {}).catch(error => { valueHistoryPromise = null; throw error; });
  return valueHistoryPromise;
}

async function renderTrend() {
  const container = $('#value-trend');
  const players = state.selected.length ? state.selected : state.spotlight ? [state.spotlight] : [];
  $('#trend-subtitle').textContent = state.selected.length ? 'Karşılaştırmadaki oyuncular · sezon sezon' : 'Seçili oyuncu · sezon sezon';
  if (!players.length) { container.innerHTML = '<p class="muted-small">Bir oyuncu seçildiğinde değer geçmişi burada çizilir.</p>'; return; }
  let history;
  try { history = await valueHistory(); } catch { container.innerHTML = '<p class="muted-small">Değer geçmişi dosyası yok. <code>scripts/export_value_history.py</code> çalıştırılmalı.</p>'; return; }
  const series = players.map((p, i) => ({ name: p.player_name, color: TREND_COLORS[i], points: valueSeries(history[p.player_id]) })).filter(s => s.points.length);
  if (!series.length) { container.innerHTML = '<p class="muted-small">Bu oyuncu için sezon değer kaydı yok.</p>'; return; }
  const seasons = [...new Set(series.flatMap(s => s.points.map(pt => pt.season)))].sort();
  const max = niceCeiling(Math.max(...series.flatMap(s => s.points.map(pt => pt.value))) || 1);
  const W = 460, H = 190, L = 50, R = 26, T = 14, B = 26;
  const x = season => (seasons.length === 1 ? (L + W - R) / 2 : L + seasons.indexOf(season) * (W - L - R) / (seasons.length - 1));
  const y = v => T + (H - T - B) * (1 - v / max);
  const grid = [0, 0.25, 0.5, 0.75, 1].map(t => `<line x1="${L}" x2="${W - R}" y1="${y(t * max)}" y2="${y(t * max)}" class="grid"/><text x="${L - 6}" y="${y(t * max) + 3}" text-anchor="end">${t ? money(t * max).replace(',0 mn', ' mn') : '€0'}</text>`).join('');
  const lines = series.map(s => `<path d="${s.points.map((pt, i) => `${i ? 'L' : 'M'}${x(pt.season).toFixed(1)},${y(pt.value).toFixed(1)}`).join('')}" fill="none" stroke="${s.color}" stroke-width="2.4" stroke-linejoin="round"/>${s.points.map(pt => `<circle cx="${x(pt.season)}" cy="${y(pt.value)}" r="4" fill="${pt.estimated ? '#fff' : s.color}" stroke="${s.color}" stroke-width="2"><title>${e(s.name)} · ${e(shortSeason(pt.season))}: ${money(pt.value)}${pt.estimated ? ' (model tahmini)' : ''}</title></circle>`).join('')}`).join('');
  const labels = seasons.map(season => `<text x="${x(season)}" y="${H - 6}" text-anchor="middle">${e(shortSeason(season))}</text>`).join('');
  container.innerHTML = `<svg class="trend-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Sezonlara göre piyasa değeri">${grid}${lines}${labels}</svg><p class="trend-note">Dolu nokta: tarihli kaynak kaydı · içi boş nokta: model tahmini. Sezon başına en çok dakika oynanan lig profilinin değeri.</p>`;
}

function loadShortlist() {
  try { const data = JSON.parse(localStorage.getItem(SHORTLIST_KEY) || '[]'); state.shortlist = Array.isArray(data) ? data.filter(item => typeof item?.profile_id === 'string' && typeof item.player_name === 'string') : []; } catch { state.shortlist = []; }
}

function saveShortlist() {
  try { localStorage.setItem(SHORTLIST_KEY, JSON.stringify(state.shortlist)); } catch { /* storage disabled */ }
  $('#shortlist-nav-count').textContent = state.shortlist.length;
}

function shortlistPlayer(id) {
  const player = state.players.find(item => item.profile_id === id) || (state.spotlight?.profile_id === id ? state.spotlight : null) || state.shortlist.find(item => item.profile_id === id);
  if (!player) return;
  const result = toggleShortlist(state.shortlist, player);
  if (result.full) { toast('Kısa liste en fazla 60 oyuncu tutabilir.'); return; }
  state.shortlist = result.list;
  saveShortlist();
  toast(result.added ? `${player.player_name} kısa listeye eklendi.` : `${player.player_name} kısa listeden çıkarıldı.`);
  renderExplore();
  if (state.view === 'kisa-liste') renderShortlist();
}

function renderShortlist() {
  const list = state.shortlist;
  $('#shortlist-export').disabled = $('#shortlist-clear').disabled = !list.length;
  if (!list.length) { $('#shortlist-content').innerHTML = '<div class="empty-comparison"><div class="empty-symbol" aria-hidden="true">★</div><h2>Kısa listen boş.</h2><p>Keşfet sayfasındaki kartlarda yer imi düğmesine basarak oyuncu ekle.</p><a href="#kesif" class="button primary">Oyuncuları keşfet <span aria-hidden="true">↗</span></a></div>'; return; }
  $('#shortlist-content').innerHTML = `<div class="player-cards shortlist-cards">${list.map(item => `<article class="player-card"><div class="card-top">${avatarWithNation(item)}<div class="card-identity"><h3>${e(item.player_name)}</h3><p>${e(roleText(item))}</p><p class="muted">Yaş: ${n(item.age_reported)} · ${e(shortSeason(item.season))}</p><p class="card-club">${e(item.clubs.join(' / '))} · ${e(item.league)}</p></div></div><div class="card-figures"><div><span>Piyasa değeri</span><strong>${Number.isFinite(item.value_eur) ? money(item.value_eur) : '—'}</strong><small class="${item.value_kind === 'model_estimate' ? 'estimated' : ''}">${item.value_kind === 'model_estimate' ? 'Model tahmini' : item.value_kind ? 'Kaynak kaydı' : ''}</small></div><div><span>Dakika</span><strong>${n(item.minutes)}</strong><small>eklendiği sezon</small></div></div><div class="card-actions"><button class="button card-open" data-open-season="${e(item.season)}" data-open-id="${e(item.profile_id)}" type="button">Profili incele <span aria-hidden="true">→</span></button><button class="icon-square on" data-shortlist="${e(item.profile_id)}" type="button" title="Kısa listeden çıkar">${bookmarkIcon(true)}</button></div></article>`).join('')}</div><p class="comparison-note">Kısa liste yalnız bu tarayıcıda saklanır. Değerler oyuncunun eklendiği sezondaki kayıttır.</p>`;
}

function exportShortlist() {
  if (!state.shortlist.length) return;
  const header = ['Oyuncu', 'Sezon', 'Lig', 'Kulüp', 'Mevki', 'Alt rol', 'Yaş', 'Dakika', 'Değer EUR', 'Değer türü'];
  const rows = state.shortlist.map(item => [item.player_name, item.season, item.league, item.clubs.join(' / '), item.position_families.join(','), item.subrole || '', item.age_reported ?? '', item.minutes ?? '', item.value_eur ?? '', item.value_kind || '']);
  const cell = value => { let text = String(value ?? ''); if (/^[=+@-]/.test(text)) text = "'" + text; return '"' + text.replace(/"/g, '""') + '"'; };
  const blob = new Blob(['﻿' + [header, ...rows].map(row => row.map(cell).join(';')).join('\r\n')], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url; anchor.download = 'saha-kisa-liste.csv';
  document.body.append(anchor); anchor.click(); anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function setSpotlight(id) {
  const player = state.players.find(item => item.profile_id === id);
  if (!player) return;
  state.spotlight = player;
  $$('.player-card[data-card]').forEach(card => card.classList.toggle('active', card.dataset.card === id));
  $$('.player-card[data-card] .card-open').forEach(button => button.classList.toggle('lime', button.dataset.openProfile === id));
  renderSpotlight();
}

function valueStepLabel(index) {
  return index > VALUE_STEPS.length ? 'Sınır yok' : `€${n(VALUE_STEPS[index - 1])} mn'ye kadar`;
}

function choosePlayer(player) {
  const result = toggleCompare(state.selected, player);
  if (result.full) { toast('En fazla üç profil seçebilirsin. Önce bir seçimi kaldır.'); return; }
  state.selected = result.players;
  persistSelection();
  renderSelection();
  renderExplore();
  if (state.view === 'karsilastir') renderComparison();
  if (state.activeProfile) updateProfileAction();
}

function removePlayer(id) {
  state.selected = state.selected.filter(player => player.profile_id !== id);
  persistSelection(); renderSelection(); renderExplore(); renderComparison();
  if (state.activeProfile) updateProfileAction();
}

function clearSelection() {
  state.selected = []; persistSelection(); renderSelection(); renderExplore(); renderComparison();
  if (state.activeProfile) updateProfileAction();
}

function renderSelection() {
  $('#compare-nav-count').textContent = state.selected.length;
  $('#comparison-tray').hidden = !state.selected.length || state.view !== 'kesif';
  $('#tray-count').textContent = `${state.selected.length}/3`;
  $('#tray-players').innerHTML = state.selected.map(player => `<span class="tray-player"><span title="${e(player.player_name)} · ${e(shortSeason(player.season))}">${e(player.player_name.split(' ').slice(-2).join(' '))}</span><button data-remove="${e(player.profile_id)}" aria-label="Seçimden çıkar: ${e(player.player_name)}">×</button></span>`).join('');
  $('#clear-comparison').hidden = !state.selected.length;
  renderMiniCompare();
  renderTrend();
}

function renderComparison() {
  if (!state.selected.length) {
    $('#comparison-content').innerHTML = '<div class="empty-comparison"><div class="empty-symbol" aria-hidden="true">↔</div><h2>İlk profilini seçerek başla.</h2><p>Oyuncu keşfindeki + düğmesiyle en fazla üç profili bu alana ekle.</p><a href="#kesif" class="button primary">Oyuncuları keşfet <span aria-hidden="true">↗</span></a></div>';
    return;
  }
  const headers = state.selected.map(player => `<th scope="col"><button class="remove-comparison" data-remove="${e(player.profile_id)}" aria-label="Karşılaştırmadan çıkar: ${e(player.player_name)}">×</button><div class="compare-player-head">${avatar(player)}<div><button class="player-link" data-open-selected="${e(player.profile_id)}">${e(player.player_name)}</button><small>${e(player.clubs.join(' / '))}<br>${e(player.league)} · ${e(shortSeason(player.season))}</small></div></div></th>`).join('');
  const metricRows = METRICS.filter(metric => !['saves', 'goals_against'].includes(metric.key) || state.selected.some(player => player.position_families.includes('GK'))).map(metric => {
    const values = state.selected.map(player => metricValue(player, metric.key, state.mode));
    const max = Math.max(...values.filter(value => value !== null), 0);
    const suffix = metric.unit ? ` (${metric.unit})` : state.mode === 'per90' && metric.rate ? ' / 90 dk' : '';
    return `<tr><th scope="row">${e(metric.label + suffix)}</th>${state.selected.map((player, index) => `<td><span class="compare-value">${metricText(player, metric.key, state.mode)}</span>${max > 0 && values[index] !== null ? `<span class="compare-bar" style="width:calc((100% - 44px) * ${Math.max(0, values[index] / max)})" aria-hidden="true"></span>` : ''}</td>`).join('')}</tr>`;
  }).join('');
  const valueRows = `<tr class="value-compare-row"><th scope="row">Değer karşılığı (EUR)</th>${state.selected.map(player => `<td>${valueCell(player.market_value)}</td>`).join('')}</tr>`;
  $('#comparison-content').innerHTML = `<div class="compare-table-wrap"><table class="compare-table"><caption class="sr-only">Seçili profillerin aynı ölçekle karşılaştırması</caption><thead><tr><th scope="col">${state.selected.length} / 3 profil seçildi</th>${headers}</tr></thead><tbody>${valueRows}${metricRows}</tbody></table></div><p class="comparison-note">Çubuklar yalnız aynı satırdaki büyüklükleri karşılaştırır; yüksek değer her metrikte daha iyi performans anlamına gelmez. Farklı lig ve sezonların bağlamını birlikte değerlendir.${state.selected.length === 1 ? ' Karşılaştırmak için oyuncu keşfinden bir profil daha ekleyebilirsin.' : ''}</p>`;
}

function modelManifest() {
  if (!modelManifestPromise) modelManifestPromise = fetchJSON('data/model_manifest.json').then(data => {
    if (data.source_dataset_version !== (state.manifest.historical_dataset_version || state.manifest.dataset_version) || data.schema_version !== 'style-model-web-v1') throw new Error('Model ve kaynak veri sürümleri uyuşmuyor.');
    return data;
  }).catch(error => { modelManifestPromise = null; throw error; });
  return modelManifestPromise;
}

async function seasonForModel(season, manifest) {
  const file = state.manifest.seasons.find(item => item.season === season);
  const modelFile = manifest.seasons.find(item => item.season === season);
  if (!file || !modelFile) throw new Error('Bu sezon için model çıktısı yok.');
  if (!cache.has(season)) cache.set(season, fetchJSON(file.path).catch(error => { cache.delete(season); throw error; }));
  const key = `${manifest.model_id}:${season}`;
  if (!modelSeasonCache.has(key)) modelSeasonCache.set(key, fetchJSON(`${modelFile.path}?model=${manifest.model_id}`).then(data => {
    if (data.model_id !== manifest.model_id || data.source_dataset_version !== (state.manifest.historical_dataset_version || state.manifest.dataset_version) || Object.keys(data.profiles).length !== modelFile.profiles) throw new Error('Model dosyası sürüm veya kapsam kontrolünü geçemedi.');
    return data.profiles;
  }).catch(error => { modelSeasonCache.delete(key); throw error; }));
  const [players, embeddings] = await Promise.all([cache.get(season), modelSeasonCache.get(key)]);
  return { players, embeddings };
}

async function renderProfileModel(player) {
  const container = $('#profile-model-content');
  if (!container || !player) return;
  if (['2025/2026', '2026/2027'].includes(player.season)) {
    container.innerHTML = '<div class="model-unavailable"><strong>Değer modeli bu sezona bağlı.</strong><p>Eski dokuz özellikli tarz modeli bu sezonun eksik xG/pas verilerine uygulanmadı. Değer tahmini yukarıdaki ayrı modelden gelir; ortak özellikli tarz ve benzerlik modeli sonraki adımdır.</p></div>';
    return;
  }
  container.innerHTML = '<p class="model-loading"><span class="loading-dot"></span> Profil modeli ve adaylar yükleniyor…</p>';
  try {
    const manifest = await modelManifest();
    const { players, embeddings } = await seasonForModel(player.season, manifest);
    if (state.activeProfile?.profile_id !== player.profile_id || !$('#profile-dialog').open) return;
    const vector = embeddings[player.profile_id];
    if (!vector) {
      const reason = !player.core_quality_ok ? 'Bu kayıt veri kalitesi incelemesi nedeniyle model dışında.' : player.reported_primary_position === 'GK' ? 'Kaleciler bu saha oyuncusu modeline dahil edilmedi. Ayrı bir kaleci modeli gerektirir.' : player.minutes < manifest.minimum_minutes ? `Bu model için en az ${manifest.minimum_minutes} dakika gerekiyor.` : 'Modelin özellik tamlığı koşullarını sağlayan bir çıktı bulunamadı.';
      container.innerHTML = `<div class="model-unavailable"><strong>Bu profil model kapsamında değil.</strong><p>${e(reason)}</p></div>`;
      return;
    }
    const family = manifest.families[vector.family];
    const cluster = family.clusters.find(item => item.id === vector.cluster);
    const result = rankSimilarProfiles(players, embeddings, player, { sameLeague: sameLeagueNeighbors, limit: manifest.similarity.top_k, features: manifest.features });
    neighborById.clear();
    result.neighbors.forEach(item => neighborById.set(item.player.profile_id, item.player));
    const algorithm = family.selected_algorithm === 'kmeans' ? 'K-means' : 'Gaussian Mixture';
    container.innerHTML = `<div class="model-overview"><div><span class="model-kicker">İSTATİSTİKSEL PROFİL</span><h3>${e(cluster.code)} <span>· ${e(POSITIONS[vector.family])}</span></h3><p>${e(cluster.description)}</p></div><span class="model-badge">${algorithm} · ${family.k} küme</span></div><p class="model-context">Dokuz özellik · Eğitim sonu ${e(shortSeason(manifest.training_seasons.at(-1)))}${player.season <= manifest.training_seasons.at(-1) ? ' · Bu eski sezonun ataması geriye dönük betimseldir.' : ''}${vector.imputed_features.length ? ' · Eksik özellik eğitim medyanıyla tamamlandı.' : ''}</p><div class="neighbors-heading"><h3>Benzer oyuncular</h3><label><input id="similarity-same-league" type="checkbox" ${sameLeagueNeighbors ? 'checked' : ''}> Aynı lig</label></div><p class="neighbors-scope">${e(shortSeason(player.season))} · Aynı ana mevki · En az ${manifest.minimum_minutes} dk · ${n(result.candidateCount)} aday</p><div class="neighbor-list">${result.neighbors.map((item, index) => `<article class="neighbor"><div class="neighbor-main"><span class="neighbor-rank">${index + 1}</span><div class="neighbor-identity"><button class="player-link" data-open-neighbor="${e(item.player.profile_id)}">${e(item.player.player_name)}</button><small>${e(item.player.clubs.join(' / '))} · ${e(item.player.league)}<br>${n(item.player.minutes)} dk</small></div><div class="neighbor-distance"><strong>${n(item.distance, 2)}</strong><span>Öklid mesafesi</span></div><button class="compare-add" data-compare-neighbor="${e(item.player.profile_id)}" aria-label="Benzer adayı karşılaştırmaya ekle: ${e(item.player.player_name)}">+</button></div><details class="neighbor-explanation"><summary>Mesafeyi oluşturan farklar</summary><p>En büyük iki standartlaştırılmış fark. Değerler aday / seçili oyuncu olarak gösterilir.</p>${item.differences.slice(0, 2).map(difference => `<div><span>${e(difference.label)}${difference.per90 ? ' / 90 dk' : ' (%)'}</span><strong>${n(difference.candidate, difference.per90 ? 2 : 1)} / ${n(difference.anchor, difference.per90 ? 2 : 1)}</strong></div>`).join('')}</details></article>`).join('') || '<p>Bu koşullarda başka aday bulunamadı.</p>'}</div><p class="model-footnote">Küçük mesafe daha yakın istatistiksel profil demektir. Bu bir kalite puanı, başarı olasılığı veya transfer önerisi değildir. İlişkili özellikler ve eğitimden gelen kırpma/ölçekleme mesafeyi etkiler; listedeki oyuncuların ayrıntılarını birlikte değerlendir.</p>`;
    updateProfileAction();
  } catch (error) {
    if (state.activeProfile?.profile_id === player.profile_id && $('#profile-model-content')) $('#profile-model-content').innerHTML = `<p class="model-unavailable">Model verileri yüklenemedi. ${e(error.message)}</p><button class="button secondary" data-retry-profile-model>Tekrar dene</button>`;
  }
}

async function renderModelMethods() {
  if (!$('#model-method-card')) $('#data-content').insertAdjacentHTML('beforeend', '<article class="data-card full-width" id="model-method-card"><h2>Profil modelleri ve deney</h2><p>Deney sonuçları yükleniyor…</p></article>');
  try {
    const manifest = await modelManifest();
    $('#model-method-card').innerHTML = `<div class="section-heading"><h2>Profil modelleri ve deney</h2><span class="model-badge">Çalıştırıldı · Ön deney</span></div><p>Eğitim: ${e(shortSeason(manifest.training_seasons[0]))}–${e(shortSeason(manifest.training_seasons.at(-1)))}. Model seçimi: ${e(shortSeason(manifest.validation_season))}. Son değerlendirme: ${e(shortSeason(manifest.evaluation_season))}. Son dönem model seçiminde kullanılmadı; ön işleme yalnız eğitim verisine uyduruldu.</p><div class="table-scroll"><table class="model-results-table"><thead><tr><th scope="col">Ana mevki</th><th scope="col">Seçilen model</th><th scope="col">Küme</th><th scope="col">Doğrulama silhouette</th><th scope="col">Son dönem silhouette</th><th scope="col">Bootstrap ARI ort.</th></tr></thead><tbody>${Object.values(manifest.families).map(family => `<tr><th scope="row">${e(POSITIONS[family.family])}</th><td>${family.selected_algorithm === 'kmeans' ? 'K-means' : 'GMM'}</td><td>${family.k}</td><td>${n(family.validation_silhouette, 3)}</td><td>${n(family.evaluation_silhouette, 3)}</td><td>${n(family.bootstrap_ari_mean, 3)}</td></tr>`).join('')}</tbody></table></div><p>Her ana mevki için K-means ve diyagonal GMM, 2/3/4 küme adaylarıyla karşılaştırıldı. Seçim ölçütü doğrulama silhouette değeri ve minimum küme boyutudur. Silhouette ayrışmayı, oyuncu kimliği bazında beş bootstrap tekrarının ARI değeri kararlılığı ölçer. Bu değerler doğruluk yüzdesi değildir; bulunan kümeler uzman tarafından doğrulanmış taktik roller sayılmaz.</p><details class="model-features"><summary>Dokuz özellik ve matematiksel dönüşüm</summary><p>${manifest.features.map(feature => `${e(feature.label)}${feature.per90 ? ' / 90 dk' : ' (%)'}`).join(' · ')}</p><p>Sayım: toplam × 90 / dakika → log(1+x). Yüzdeler per-90 yapılmaz. Eğitim medyanıyla eksik tamamlama, eğitimde yüzde 1–99 kırpma ve standartlaştırma uygulanır. Mesafe, aynı aile içinde dokuz boyuttaki standartlaştırılmış Öklid uzaklığıdır. Ad, yaş, fiyat, gol/asist ve xG girdiye alınmadı.</p></details><p>Aynı oyuncunun farklı sezonları eğitimde bulunabilir. Eski kaynakların ölçüm tanımları ve oyuncu kimlikleri bağımsız doğrulanmayı bekliyor. Eski sezon atamaları sabit modelle geriye dönük hesaplanır; sezon öncesi karar deneyi olarak kullanılamaz.</p><p>Model sürümü: <code>${e(manifest.model_id)}</code></p>`;
  } catch (error) {
    $('#model-method-card').innerHTML = `<h2>Profil modelleri ve deney</h2><p>Model dosyaları yüklenemedi. ${e(error.message)}</p><button class="button secondary" data-retry-model-methods>Tekrar dene</button>`;
  }
}

function historyData() {
  if (!historyPromise) historyPromise = fetchJSON(state.manifest.history.path).catch(error => { historyPromise = null; throw error; });
  return historyPromise;
}

function updateProfileAction() {
  $$('[data-compare-neighbor]').forEach(button => {
    const player = neighborById.get(button.dataset.compareNeighbor);
    if (!player) return;
    const chosen = state.selected.some(item => item.profile_id === player.profile_id);
    button.textContent = chosen ? '✓' : '+';
    button.classList.toggle('selected', chosen);
    button.setAttribute('aria-pressed', String(chosen));
    button.setAttribute('aria-label', `Benzer adayı karşılaştırma${chosen ? 'dan çıkar' : 'ya ekle'}: ${player.player_name}`);
  });
  const button = $('#profile-compare');
  if (!button || !state.activeProfile) return;
  const selected = state.selected.some(player => player.profile_id === state.activeProfile.profile_id);
  button.textContent = selected ? '✓ Karşılaştırmadan çıkar' : '+ Karşılaştırmaya ekle';
  button.setAttribute('aria-pressed', String(selected));
}

async function openProfile(player) {
  state.activeProfile = player;
  neighborById.clear();
  const dialog = $('#profile-dialog');
  if (!dialog.open) dialog.showModal();
  $('#profile-body').innerHTML = `<div class="profile-header"><div class="eyebrow">OYUNCU PROFİLİ · ${e(shortSeason(player.season))}</div><div class="profile-identity">${avatar(player, true)}<div><h2 id="profile-name">${e(player.player_name)}</h2><p>${e(player.clubs.join(' / '))} · ${e(player.league)}</p></div></div><div class="profile-badges"><span class="position-label">${e(player.position_families.map(position => POSITIONS[position]).join(' / '))}</span>${player.subrole && player.subrole !== 'GK' ? `<span class="subrole-label ${player.subrole_basis?.startsWith('classifier') ? 'estimated' : ''}" title="${e(subroleText(player, true))}">${e(subroleText(player, true))}</span>` : ''}${player.contract_expiration_date ? `<span class="profile-meta-tag" title="Haziran 2026 kaynak anlık görüntüsü">Sözleşme ${e(player.contract_expiration_date.slice(0, 4))}</span>` : ''}<span class="profile-meta-tag">${n(player.age_reported)} yaş</span><span class="profile-meta-tag">${n(player.minutes)} dakika</span><span class="profile-meta-tag">${n(player.appearances)} maç kaydı</span></div><button id="profile-compare" class="button primary profile-action"></button></div><div class="profile-content">${!player.core_quality_ok ? '<p class="warning-inline">Bu kaydın dakika ve maç sayısı tutarsız. Model kullanımından ayrıldı.</p>' : player.minutes < 600 ? '<p class="warning-inline">600 dakikanın altında gözlem var. 90 dakika başına değerleri düşük örneklemle birlikte değerlendir.</p>' : ''}<div class="section-heading"><h3>Sezon özeti</h3><div class="segmented" role="group" aria-label="Oyuncu detayı istatistik ölçeği"><button data-mode="total">Toplam</button><button data-mode="per90">90 dakika</button></div></div><div class="profile-stats">${['goals', 'assists', 'expected_goals', 'minutes'].map(key => { const metric = METRICS.find(item => item.key === key); return `<div class="profile-stat"><span>${e(key === 'expected_goals' ? 'Beklenen gol' : metric.label)}${state.mode === 'per90' && metric.rate ? ' / 90' : ''}</span><strong>${metricText(player, key, state.mode)}</strong></div>`; }).join('')}</div><div class="history-box"><div class="history-header"><h3>Sezon geçmişi</h3><label><span class="sr-only">Geçmiş grafiği metriği</span><select id="history-metric">${['goals', 'assists', 'expected_goals', 'progressive_passes', 'minutes'].map(key => `<option value="${key}" ${state.historyMetric === key ? 'selected' : ''}>${e(METRICS.find(item => item.key === key).label)}</option>`).join('')}</select></label></div><div id="history-content" class="chart-loading"><span class="loading-dot"></span> Sezon kayıtları yükleniyor…</div></div><div id="history-table-content"></div><div class="section-heading"><h3>Diğer metrikler</h3><span>${state.mode === 'per90' ? 'Sayım metrikleri / 90 dk' : 'Sezon toplamları'}</span></div><div class="metric-grid">${METRICS.filter(metric => !['minutes', 'goals', 'assists', 'expected_goals'].includes(metric.key) && (player.position_families.includes('GK') || !['saves', 'goals_against'].includes(metric.key)) && (!['2025/2026', '2026/2027'].includes(player.season) || metricValue(player, metric.key) !== null)).map(metric => `<div><span>${e(metric.label)}${metric.unit ? ` (${e(metric.unit)})` : ''}</span><strong>${metricText(player, metric.key, state.mode)}</strong></div>`).join('')}${seasonExtraRows(player, state.mode).map(row => `<div><span>${e(row.label)}</span><strong>${row.signed && row.value > 0 ? '+' : ''}${n(row.value, row.digits)}</strong></div>`).join('')}</div><p class="profile-footnote">${player.identity_status === 'unlinked_missing_birth' ? 'Doğum yılı eksik olduğundan bu kayıt diğer sezonlarla eşleştirilmedi.' : 'Geçmiş bağlantıları oyuncu adı ve doğum yılına dayalıdır; bağımsız kimlik doğrulaması sürüyor.'}<br>xG ve diğer gözlemler kaynak istatistikleridir. Bu ekranda tahmin veya model puanı gösterilmiyor.</p></div>`;
  $('#profile-body .profile-stats').insertAdjacentHTML('afterend', '<section class="model-panel" aria-label="İstatistiksel profil ve benzer oyuncular"><div id="profile-model-content"></div></section>');
  $('#profile-body .profile-content').insertAdjacentHTML('afterbegin', valuePanel(player.market_value, player));
  if (['2025/2026', '2026/2027'].includes(player.season)) $('#profile-body .metric-grid').insertAdjacentHTML('afterend', `<p class="profile-footnote reduced-note">Bu sezonun sezon sonu kaynağında xG, ilerletici pas, kilit pas, pas isabeti, müdahale ve uzaklaştırma bulunmadığı için bu alanlar listede yer almıyor; yukarıdaki isabetli şut, orta, faul, kart ve sahadayken gol alanları aynı kaynaktan gelir${player.first_half_advanced ? '; sezonun ilk yarısına ait değerler ayrı bölümde verilmiştir.' : '.'}</p>`);
  const firstHalf = firstHalfRows(player.first_half_advanced, state.mode);
  if (firstHalf.length) {
    $('#profile-body .metric-grid').insertAdjacentHTML('afterend', `<section class="first-half-panel" aria-label="2025/26 ilk yarı gelişmiş istatistikleri"><div class="section-heading"><h3>Gelişmiş istatistikler · 2025/26 ilk yarı</h3><span>${n(player.first_half_advanced.minutes)} dk · ${state.mode === 'per90' ? '90 dakika başına' : 'ilk yarı toplamı'}</span></div><div class="metric-grid">${firstHalf.map(row => `<div><span>${e(row.label)}</span><strong>${n(row.value, row.digits)}</strong></div>`).join('')}</div><p class="profile-footnote">FBref, xG, ilerletici aksiyon, kilit pas ve savunma istatistiklerini 20 Ocak 2026’da yayından kaldırdı. Bu değerler o tarihten önceki son arşiv kaydından (Kaggle sürüm 25) alınmıştır ve sezonun yaklaşık ilk yarısını kapsar; yukarıdaki sezon toplamlarıyla karıştırılmamalıdır.</p></section>`);
  }
  $('#profile-body .profile-footnote').lastChild.textContent = 'xG ve diğer performans gözlemleri kaynak istatistikleridir. Değer modelinin tahminleri ayrı etiketlenir.';
  updateProfileAction(); updateModes();
  renderProfileModel(player);
  try {
    const histories = await historyData();
    if (state.activeProfile?.profile_id !== player.profile_id || !dialog.open) return;
    state.activeHistory = historyBySeason(histories[player.player_id] || []);
    renderHistory();
  } catch {
    if (state.activeProfile?.profile_id === player.profile_id) $('#history-content').innerHTML = '<p>Sezon geçmişi yüklenemedi.</p><button class="button secondary" data-retry-history>Tekrar dene</button>';
  }
}

function renderHistory() {
  const container = $('#history-content');
  if (!container) return;
  const rows = state.activeHistory || [];
  if (!rows.length) { container.innerHTML = '<p>Bu oyuncu için başka sezon kaydı yok.</p>'; return; }
  container.className = '';
  const key = state.historyMetric;
  const metric = METRICS.find(item => item.key === key);
  const unit = state.mode === 'per90' && metric.rate ? '90 dakika başına' : metric.unit === 'dk' ? 'Toplam dakika' : 'Sezon toplamı';
  const width = 438, height = 201, left = 31, right = 13, top = 20, bottom = 28;
  const firstYear = Number(rows[0].season.slice(0, 4)), lastYear = Number(rows.at(-1).season.slice(0, 4));
  const values = rows.map(row => row.core_quality_ok ? metricValue(row, key, state.mode) : null);
  const maximum = Math.max(...values.filter(value => value !== null), 1);
  const x = row => lastYear === firstYear ? width / 2 : left + (Number(row.season.slice(0, 4)) - firstYear) / (lastYear - firstYear) * (width - left - right);
  const y = value => height - bottom - (value / maximum) * (height - top - bottom);
  let previousYear = null;
  let path = '';
  const points = rows.map((row, index) => {
    const value = values[index];
    if (value === null) { previousYear = null; return ''; }
    const year = Number(row.season.slice(0, 4));
    path += `${previousYear === year - 1 ? 'L' : 'M'}${x(row).toFixed(1)},${y(value).toFixed(1)} `;
    previousYear = year;
    return `<circle class="${index === rows.length - 1 ? 'latest-point' : 'point'}" cx="${x(row)}" cy="${y(value)}" r="${index === rows.length - 1 ? 5 : 3.5}" tabindex="0"><title>${e(shortSeason(row.season))}: ${e(metricText(row, key, state.mode))} — ${e(row.clubs.join(' / '))}</title></circle>`;
  });
  const grid = [0, maximum / 2, maximum].map(value => `<line class="grid" x1="${left}" x2="${width - right}" y1="${y(value)}" y2="${y(value)}"/><text x="${left - 7}" y="${y(value) + 3}" text-anchor="end">${n(value, maximum < 3 ? 1 : 0)}</text>`).join('');
  const labels = rows.map((row, index) => `<text x="${x(row)}" y="${height - 5}" text-anchor="${index === 0 && rows.length > 1 ? 'start' : index === rows.length - 1 && rows.length > 1 ? 'end' : 'middle'}">${e(row.season.slice(2, 4))}/${e(row.season.slice(-2))}</text>`).join('');
  container.innerHTML = `<div class="history-mode">${e(unit)} · Gözlenen veriler</div><svg class="history-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="${e(metric.label)} sezon geçmişi, ${e(unit)}. Değerler aşağıdaki sezon tablosunda da bulunur.">${grid}<path class="series" d="${path}"/>${points.join('')}${labels}</svg><p class="history-caption">Aynı sezondaki farklı lig kayıtları toplam ve dakika üzerinden birleştirilir. Gözlenmeyen sezonlar için değer üretilmez.</p>`;
  $('#history-table-content').innerHTML = `<details class="history-details"><summary>Sezon kayıtlarını tablo olarak gör (${rows.length})</summary><div class="table-scroll"><table class="history-table"><thead><tr><th scope="col">Sezon / kulüp</th><th scope="col">Dakika</th><th scope="col">Gol</th><th scope="col">Asist</th><th scope="col">xG</th></tr></thead><tbody>${[...rows].reverse().map(row => `<tr><td>${e(shortSeason(row.season))}${!row.core_quality_ok ? ' · İnceleme gerekli' : ''}<small>${e(row.clubs.join(' / '))}</small></td><td>${n(row.minutes)}</td><td>${metricText(row, 'goals', state.mode)}</td><td>${metricText(row, 'assists', state.mode)}</td><td>${metricText(row, 'expected_goals', state.mode)}</td></tr>`).join('')}</tbody></table></div></details>`;
}

function renderData() {
  const data = state.manifest;
  $('#data-content').innerHTML = `<article class="data-card"><h2>Güncel sezon ve araştırma arşivi</h2><div class="data-list"><div><span>Varsayılan sezon</span><strong>${e(shortSeason(data.latest_season))}</strong></div><div><span>Güncel lig profili</span><strong>${n(data.current_statistics?.league_profiles)}</strong></div><div><span>Geçmiş lig profili</span><strong>${n(data.historical_profiles)}</strong></div><div><span>Toplam kaynak kaydı</span><strong>${n(data.source_records)}</strong></div></div><p>2017/18–2026/27 arasında on sezon bulunur. 2025/26 kaynağı 1 Haziran, 2026/27 kaynağı 20 Ekim 2026 tarihlidir. Aynı oyuncu farklı sezon ve liglerde birden çok profile sahip olabilir.</p></article><article class="data-card"><h2>İstatistik kaynakları</h2>${data.sources.map(source => `<div class="source-item"><a href="${e(source.url)}" target="_blank" rel="noopener noreferrer">${e(source.title)} ↗</a><p>${e(source.period)} · Sürüm ${e(source.version)} · ${n(source.records)} kayıt</p></div>`).join('')}</article><article class="data-card full-width" id="value-method-card"><h2>Her oyuncu için değer karşılığı</h2><p>Değer modeli raporu yükleniyor…</p></article><article class="data-card"><h2>Eksik gözlemler ve ölçek</h2><p>Aynı ligdeki kulüp sayımları ve dakikalar birleştirilir; oranlar toplam pay/paydalardan yeniden hesaplanır. 90 dakika değeri = toplam × 90 / dakika. Parasal değerler istatistik ölçeğinden etkilenmez.</p><p>2026/27 kaynağında xG, ilerletici pas/taşıma ve ayrıntılı pas özellikleri yoktur. Boş değer sıfır yapılmaz. Eski dokuz özellikli tarz modeli güncel sezona uygulanmaz.</p></article><article class="data-card"><h2>Kimlik ve kadro sınırları</h2><p>Ad/doğum yılı bağlantıları geçicidir. Kaynak kulüpleri sezon içi gözlemlerdir; son kulüp kaydı oldukları varsayılmaz. Doğum yılı eksik kayıtlar sezonlar arasında birleştirilmez.</p><p>Kadro planla ekranında varsayılan senaryo 2026/27 güncel havuzudur: alt rollü dizilişler ve konformal üst sınırlarla robust bütçe. Sezon seçicisiyle 2017/18–2025/26 sezonlarının her biri için de kadro kurulabilir; geçmiş sezonlarda maliyet o sezonun değer kaydıdır ve belirsizlik bütçesi kullanılmaz.</p><p>Alt roller (stoper, bek, 6, 8, 10, kanat, santrfor) Transfermarkt'ın Haziran 2026 anlık etiketidir; eşleşmeyen oyuncularda istatistiksel sınıflandırıcı tahmini olasılığıyla ve ≈ işaretiyle gösterilir. Etiket tarihli değildir; eski sezonlarda oyuncunun rolü farklı olabilir.</p><label class="review-toggle"><input id="include-review" type="checkbox" ${state.includeReview ? 'checked' : ''}> İnceleme gereken kayıtları keşifte göster</label></article>`;
  renderValueMethods();
}

async function renderValueMethods() {
  try {
    const data = await fetchJSON(state.manifest.market_values.manifest_path);
    if (data.model_id !== state.manifest.market_values.model_id) throw new Error('Değer modeli sürümü uyuşmuyor.');
    if (data.schema_version === 'role-value-report-v2') {
      const result = data.overall_paired_evaluation;
      const kinds = state.manifest.market_values.current_profile_kinds;
      $('#value-method-card').innerHTML = `<h2>Mevkiye göre v2 değer modeli</h2><p>Fiyat değişimi ${data.horizon_days} günlük hedefle modellenir. Kaleci, defans, orta saha ve forvet için ayrı aday seçimi ve özellikler vardır. Defans modelinde gol/asist/şut yoktur. Fiyat karar anından önceki kayıttır; önceki iki erişilebilir sezon kullanılır. Mevcut sezonun birkaç haftalık gözlemi tam sezonla karıştırılmaz.</p><p>Yeni son test: 2025 Ekim, 2026 Ocak ve 2026 Nisan. Aynı <strong>${n(result.model.rows)}</strong> fiyat gözleminde model MAE <strong>€${n(result.model.mae_eur / 1e6, 2)} mn</strong>, fiyatı sabit tutma <strong>€${n(result.persistence.mae_eur / 1e6, 2)} mn</strong>. Bu yeni 90 günlük görev önceki v1 yıllık deneyinden farklıdır; hataları doğrudan karşılaştırılmaz.</p><div class="table-scroll"><table class="model-results-table"><thead><tr><th>Mevki</th><th>Seçilen yöntem</th><th>n</th><th>MAE mn €</th><th>Referans mn €</th><th>Aralık kapsamı</th></tr></thead><tbody>${Object.values(data.families).map(family => { const f = family.delta; return `<tr><th>${e(POSITIONS[f.family])}</th><td>${e(f.selected_candidate)}</td><td>${n(f.evaluation.rows)}</td><td>${n(f.evaluation.mae_eur / 1e6, 2)}</td><td>${n(f.persistence_evaluation.mae_eur / 1e6, 2)}</td><td>%${n(100 * f.evaluation.interval_coverage, 1)}</td></tr>`; }).join('')}</tbody></table></div><p>Seçimde fiyat geçmişi modeli daha iyi çıkarsa rol istatistikleri zorla kullanılmaz; orta sahada bu gerçekleşti. Fiyatı olmayanlar için ayrı mevki düzeyi modeli eğitildi. Bu modellerin fiyat kapalı son test MAE değerleri kalecide €${n(data.families.GK.level.evaluation.mae_eur / 1e6, 2)} mn, defansta €${n(data.families.DF.level.evaluation.mae_eur / 1e6, 2)} mn, orta sahada €${n(data.families.MF.level.evaluation.mae_eur / 1e6, 2)} mn, forvette €${n(data.families.FW.level.evaluation.mae_eur / 1e6, 2)} mn. Kaydı bulunmayan gerçek oyuncularda güncel hata ölçülemiyor.</p><p>Keşifte ${n(kinds.dated_source_reference || 0)} tarihli kaynak referansı ve ${n(kinds.model_estimate || 0)} kaynak kaydı olmayan deneysel öngörü bulunur. Güncel kaynaktan kontrol edilmiş fiyat ${n(kinds.verified_source || 0)}. Kaynak referansının altında v2 öngörüsü ayrıca görülebilir.</p><p>Eksik yaratıcı pas/savunma metrikleri sıfır sayılmadı. Tarihli sözleşme, hava mücadelesi ve blok verileri mevcut değil. Tablodaki aralık kapsamı v2'nin tek yarıçaplı split aralığıdır; bilinen fiyatlı öngörülerde artık konformal kantil regresyonu (CQR) aralığı kullanılıyor ve son test kapsamı %85,4'ten %89,1'e çıktı (ayrıntı: Bulgular). Güncel fiyat garantisi yoktur. Model: <code>${e(data.model_id)}</code>.</p>`;
      return;
    }
    const score = data.experiment.model_evaluation;
    const diagnostic = state.manifest.market_values.diagnostic_path ? await fetchJSON(state.manifest.market_values.diagnostic_path) : null;
    const diagnosticHTML = diagnostic ? `<p class="valuation-warning"><strong>V1 ana güncel fiyat olarak onaylanmadı.</strong> Önceki fiyatı sabit tutan referansla aynı ${n(diagnostic.paired_evaluation_rows)} hedefte MAE: model €${n(diagnostic.paired_v1_model.mae_eur / 1e6, 2)} mn; önceki fiyat €${n(diagnostic.paired_last_known_price.mae_eur / 1e6, 2)} mn. Model fiyat geçmişini kullanmıyor. Bu geliştirme sonrası denetimdir; yeni bağımsız son test değildir.</p>` : '';
    const displayKinds = state.manifest.market_values.current_profile_kinds || data.coverage.current_profile_kinds;
    const sourceCount = displayKinds.verified_source || 0;
    $('#value-method-card').innerHTML = `<h2>Tarihli kaynak kaydı ve deneysel değer modeli</h2>${diagnosticHTML}<p>Güncel ${n(data.coverage.current_profiles)} lig profilinin tamamında sayısal değer var. Kaynaktan güncel kontrol edilmiş: <strong>${n(sourceCount)}</strong>. Tarihli son kaynak kaydı: <strong>${n(displayKinds.dated_source_reference || 0)}</strong>. Kaydı olmayanlarda deneysel tahmin: <strong>${n(displayKinds.model_estimate || 0)}</strong>. İlk model fiyat geçmişini kullanmadığı için bilinen kaynak fiyatının yerine geçirilmez; sonucu oyuncu ayrıntısında ayrıca görülebilir. Arşiv 12 Haziran 2026'da bittiği için bu fiyatlar güncel kaynak değeri sayılmaz.</p><p>Değer modeli HistGradientBoosting ile yaş, mevki/lig ve ortak performans oranlarını kullanır. İsim, kulüp, oyuncu ID'si ve fiyat girdi değildir. Düşük gözlemli oranlar yalnız eğitimde bulunan mevki ortalamalarına yaklaştırılır.</p><div class="data-list"><div><span>Deney eğitimi / kalibrasyonu / son değerlendirme</span><strong>2017–23 / 2023–24 / 2024–25</strong></div><div><span>Son değerlendirme örnekleri</span><strong>${n(score.rows)}</strong></div><div><span>Ortalama mutlak hata</span><strong>€${n(score.mae_eur / 1e6, 2)} mn</strong></div><div><span>Basit mevki/lig medyanı hatası</span><strong>€${n(data.experiment.baseline_evaluation.mae_eur / 1e6, 2)} mn</strong></div><div><span>Aralığın ölçülen geçmiş kapsamı</span><strong>%${n(100 * score.interval_empirical_coverage, 1)}</strong></div></div><p>Aralıklar geniştir; zaman kayması, tekrarlayan oyuncular ve erken sezon gözlemleri nedeniyle güncel fiyatlarda %90 kapsama garantisi yoktur. Üretim modeli deneyden sonra 2023/24 dahil eğitimle yeniden kuruldu, 2024/25 kalibrasyonda tutuldu. Eski sezonlarda arşiv fiyatı eksikse geriye dönük tahmin gösterilir; bu ayrı bir zaman ayrımlı deney sonucu değildir.</p><p>Model: <code>${e(data.model_id)}</code> · Hazırlama: ${e(data.as_of)}. Kaynak fiyatları güncelleme tarihi ve kontrol tarihiyle ayrı tutulur; kaynak eklendikçe ilgili oyuncuda tahminin yerini alır.</p>`;
  } catch (error) {
    $('#value-method-card').textContent = `Değer modeli raporu yüklenemedi: ${error.message}`;
  }
}

function resetFilters() {
  state.query = ''; state.league = ''; state.position = ''; state.ageMin = 0; state.ageMax = 0; state.foot = ''; state.maxValue = 0; state.minimumMinutes = state.manifest.default_minimum_minutes; state.page = 1;
  $('#search-input').value = ''; $('#position-select').value = ''; $('#minutes-select').value = String(state.minimumMinutes);
  $('#age-select').value = ''; $('#league-select').value = ''; $('#foot-select').value = ''; $('#value-range').value = String(VALUE_STEPS.length + 1); $('#value-range-label').textContent = valueStepLabel(VALUE_STEPS.length + 1);
  renderExplore();
}

function exportCSV() {
  if (!state.filtered.length || state.loading) return;
  const blob = new Blob([playerCSV(state.filtered, state.mode)], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url; anchor.download = `saha-${state.season.replace('/', '-')}-${state.mode}.csv`;
  document.body.append(anchor); anchor.click(); anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  toast(`${n(state.filtered.length)} profil CSV olarak indirildi.`);
}

document.addEventListener('click', event => {
  const button = event.target.closest('button');
  if (!button) return;
  if (button.dataset.mode) {
    state.mode = button.dataset.mode; updateModes(); renderExplore(); renderComparison();
    if (state.activeProfile) openProfile(state.activeProfile);
  } else if (button.dataset.layout) {
    state.layout = button.dataset.layout; applyLayout();
  } else if (button.dataset.shortlist) {
    shortlistPlayer(button.dataset.shortlist);
  } else if (button.dataset.openSeason) {
    openSeasonPlayer?.(button.dataset.openId, button.dataset.openSeason);
  } else if (button.id === 'ask-assistant') {
    const player = state.spotlight; if (!player || !assistantApi) return;
    assistantApi.ask(`${player.player_name} (${player.season}, ${player.clubs.join(' / ')}) için kısa bir scout değerlendirmesi yap: profili, sezon geçmişi, piyasa değeri ve tarz olarak benzeyen oyuncular.`);
  } else if (button.id === 'shortlist-export') {
    exportShortlist();
  } else if (button.id === 'shortlist-clear') {
    state.shortlist = []; saveShortlist(); renderShortlist(); renderExplore();
  } else if (button.dataset.sort) {
    if (state.sort === button.dataset.sort) state.direction = state.direction === 'desc' ? 'asc' : 'desc';
    else { state.sort = button.dataset.sort; state.direction = state.sort === 'player_name' ? 'asc' : 'desc'; }
    state.page = 1; renderExplore();
  } else if (button.dataset.compare) {
    const player = state.players.find(item => item.profile_id === button.dataset.compare); if (player) choosePlayer(player);
  } else if (button.dataset.openProfile) {
    const player = state.players.find(item => item.profile_id === button.dataset.openProfile); if (player) openProfile(player);
  } else if (button.dataset.openSelected) {
    const player = state.selected.find(item => item.profile_id === button.dataset.openSelected); if (player) openProfile(player);
  } else if (button.dataset.openNeighbor) {
    const player = neighborById.get(button.dataset.openNeighbor); if (player) openProfile(player);
  } else if (button.dataset.compareNeighbor) {
    const player = neighborById.get(button.dataset.compareNeighbor); if (player) choosePlayer(player);
  } else if (button.dataset.remove) removePlayer(button.dataset.remove);
  else if (button.id === 'profile-compare') choosePlayer(state.activeProfile);
  else if (button.id === 'close-profile') $('#profile-dialog').close();
  else if (button.id === 'reset-button' || button.hasAttribute('data-reset-filters')) resetFilters();
  else if (button.hasAttribute('data-retry-season')) loadSeason(state.season);
  else if (button.hasAttribute('data-retry-history')) openProfile(state.activeProfile);
  else if (button.hasAttribute('data-retry-profile-model')) renderProfileModel(state.activeProfile);
  else if (button.hasAttribute('data-retry-model-methods')) renderModelMethods();
  else if (['tray-clear', 'clear-comparison'].includes(button.id)) clearSelection();
  else if (button.id === 'show-comparison') location.hash = 'karsilastir';
  else if (button.id === 'export-button') exportCSV();
  else if (button.id === 'previous-page') { state.page--; renderExplore(); }
  else if (button.id === 'next-page') { state.page++; renderExplore(); }
  else if (button.hasAttribute('data-retry-app')) location.reload();
});
$('#player-cards').addEventListener('click', event => {
  if (event.target.closest('button')) return;
  const card = event.target.closest('[data-card]');
  if (card) setSpotlight(card.dataset.card);
});
$('#player-cards').addEventListener('keydown', event => {
  if (event.key !== 'Enter' || event.target.closest('button')) return;
  const card = event.target.closest('[data-card]');
  if (card) setSpotlight(card.dataset.card);
});
$('#player-rows').addEventListener('click', event => {
  if (event.target.closest('button')) return;
  const row = event.target.closest('[data-profile]');
  const player = row && state.players.find(item => item.profile_id === row.dataset.profile);
  if (player) openProfile(player);
});
$('#search-input').addEventListener('input', event => { state.query = event.target.value; state.page = 1; if (state.view !== 'kesif') location.hash = 'kesif'; renderExplore(); });
$('#age-select').addEventListener('change', event => { const [min, max] = event.target.value ? event.target.value.split('-').map(Number) : [0, 0]; state.ageMin = min; state.ageMax = max; state.page = 1; renderExplore(); });
$('#league-select').addEventListener('change', event => { state.league = event.target.value; state.page = 1; renderExplore(); });
$('#foot-select').addEventListener('change', event => { state.foot = event.target.value; state.page = 1; renderExplore(); });
$('#value-range').addEventListener('input', event => { const index = Number(event.target.value); state.maxValue = index > VALUE_STEPS.length ? 0 : VALUE_STEPS[index - 1] * 1_000_000; $('#value-range-label').textContent = valueStepLabel(index); state.page = 1; renderExplore(); });
$('#sort-select').addEventListener('change', event => { const [key, direction] = event.target.value.split(':'); state.sort = key; state.direction = direction; state.page = 1; renderExplore(); });
$('#season-select').addEventListener('change', event => loadSeason(event.target.value));
$('#position-select').addEventListener('change', event => { state.position = event.target.value; state.page = 1; renderExplore(); });
$('#minutes-select').addEventListener('change', event => { state.minimumMinutes = Number(event.target.value); state.page = 1; renderExplore(); });
$('#page-size-select').addEventListener('change', event => { state.pageSize = Number(event.target.value); state.page = 1; renderExplore(); });
document.addEventListener('change', event => {
  if (event.target.id === 'similarity-same-league') { sameLeagueNeighbors = event.target.checked; renderProfileModel(state.activeProfile); }
  if (event.target.id === 'history-metric') { state.historyMetric = event.target.value; renderHistory(); }
  if (event.target.id === 'include-review') { state.includeReview = event.target.checked; state.page = 1; renderExplore(); }
});
$('#profile-dialog').addEventListener('click', event => {
  if (event.target !== $('#profile-dialog')) return;
  const rect = event.target.getBoundingClientRect();
  if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) event.target.close();
});
$('#profile-dialog').addEventListener('close', () => { state.activeProfile = null; state.activeHistory = []; });
$('.skip-link').addEventListener('click', event => { event.preventDefault(); $('#main').focus(); });
window.addEventListener('hashchange', setView);

async function start() {
  try {
    state.manifest = await fetchJSON('data/manifest.json');
    state.minimumMinutes = state.manifest.default_minimum_minutes;
    $('#minutes-select').value = String(state.minimumMinutes);
    $('#scope-profiles').textContent = n(state.manifest.total_profiles);
    $('#scope-seasons').textContent = state.manifest.seasons.length;
    $('#scope-leagues').textContent = state.manifest.leagues.length;
    $('#season-select').innerHTML = state.manifest.seasons.map(item => `<option value="${e(item.season)}">${e(shortSeason(item.season))}</option>`).join('');
    $('#season-select').disabled = false;
    $('#league-select').insertAdjacentHTML('beforeend', state.manifest.leagues.map(league => `<option value="${e(league)}">${e(league)}</option>`).join(''));
    loadShortlist(); saveShortlist();
    restoreSelection(); renderData(); renderModelMethods(); setView(); updateModes();
    openSeasonPlayer = async (profileId, season) => {
      const file = state.manifest.seasons.find(item => item.season === season);
      if (!cache.has(season)) cache.set(season, fetchJSON(file.path).catch(error => { cache.delete(season); throw error; }));
      const players = await cache.get(season);
      const player = players.find(item => item.profile_id === profileId);
      if (player) await openProfile(player);
    };
    initRobustSquad({ fetchJSON, openPlayer: openSeasonPlayer });
    showFindings = initFindings({ fetchJSON });
    if (state.view === 'bulgular') showFindings();
    assistantApi = initAssistant();
    if (openAssistantOnStart) assistantApi.open();
    if (state.view === 'kisa-liste') renderShortlist();
    await loadSeason(state.manifest.latest_season);
  } catch (error) {
    state.loading = false;
    $('#global-error').hidden = false;
    $('#global-error').innerHTML = `Araştırma verileri yüklenemedi. ${e(error.message)} <button class="button secondary" data-retry-app>Tekrar dene</button>`;
    state.loadError = error.message;
    renderExplore();
  }
}

setView();
start();

