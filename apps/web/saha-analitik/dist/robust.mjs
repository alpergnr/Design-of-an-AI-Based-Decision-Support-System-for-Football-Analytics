import { escapeHTML as e, formatNumber as n, initials, csvCell } from './core.mjs';

const euro = value => `€${n(value / 1_000_000, 1)} mn`;
// Pitch rows from attack to goal; within a row slots are ordered left → right.
export const PITCH_ROWS = [['LW', 'ST', 'RW'], ['LM', 'AM', 'CM', 'RM'], ['LWB', 'DM', 'RWB'], ['LB', 'CB', 'RB'], ['GK']];
const BASIS_TR = { transfermarkt_snapshot: 'Kaynak etiketi', listed_goalkeeper: 'Kaleci', classifier_full: 'İstatistiksel tahmin', classifier_reduced: 'İstatistiksel tahmin (kısıtlı)' };

export function worstCase(selected, gamma) {
  const nominal = selected.reduce((sum, p) => sum + p.cost_eur, 0);
  const deviations = selected.map(p => p.deviation_eur).sort((a, b) => b - a);
  return nominal + deviations.slice(0, gamma).reduce((sum, d) => sum + d, 0);
}

export function checkRobustResult(result) {
  const model = result.robust;
  if (!model.selected.length) return null;
  const needed = Object.values(result.slots).reduce((a, b) => a + b, 0);
  if (model.selected.length !== needed) throw new Error('Kadro oyuncu sayısı kontrolünü geçemedi.');
  if (new Set(model.selected.map(p => p.player_id)).size !== needed) throw new Error('Kadroda yinelenen oyuncu var.');
  for (const [slot, count] of Object.entries(result.slots)) if (model.selected.filter(p => p.slot === slot).length !== count) throw new Error('Slot sayısı kontrolü geçmedi.');
  const worst = worstCase(model.selected, result.parameters.gamma);
  if (Math.abs(worst - model.worst_case_cost_eur) > 2 || worst > result.parameters.budget_eur + 2) throw new Error('Robust bütçe kontrolü geçmedi.');
  return { nominal: model.nominal_cost_eur, worst, upper: model.upper_cost_eur, score: model.total_score };
}

export function topCompetencies(player, pool) {
  const labels = Object.fromEntries(Object.entries(pool?.config?.competencies || {}).map(([k, v]) => [k, v.label]));
  const items = Object.entries(player.competencies || {}).filter(([, v]) => v !== null && v !== undefined).sort((a, b) => b[1] - a[1]).slice(0, 3);
  if (!items.length) return '—';
  return items.map(([k, v]) => `<span class="comp-chip">${e(labels[k] || k)} <b>${Math.round(v)}</b></span>`).join('');
}

export function chemistryPanel(model) {
  const pairs = model.chemistry_pairs || [];
  if (!pairs.length) return '<div class="chem-panel"><h3>Takım kimyası</h3><p class="squad-small">Bu kadroda aynı kulüpten, aynı milliyetten veya geçen sezon birlikte oynamış oyuncu çifti yok.</p></div>';
  return `<div class="chem-panel"><h3>Takım kimyası <small>${pairs.length} bağlı çift</small></h3><ul>${pairs.slice(0, 8).map(p => `<li><strong>${e(p.a)}</strong> — <strong>${e(p.b)}</strong><span>${e(p.reasons.join(', '))}${p.neighbours ? ' · komşu mevki' : ''}</span></li>`).join('')}</ul><p class="squad-small">Bağ puanı: aynı kulüp 1,0; 2025/26'da aynı kulüp 0,6; aynı milliyet +0,3 (en fazla 1). Komşu mevkideki bağlar tam, diğerleri 0,4 ağırlıkla sayılır. Kimya endeksi, tüm çiftler tam bağlı olsaydı 100 olurdu.</p></div>`;
}

export function robustCSV(result) {
  checkRobustResult(result);
  const header = ['Senaryo', 'Havuz', 'Karar tarihi', 'Diziliş', 'Bütçe EUR', 'Gamma', 'Slot', 'Oyuncu', 'Kulüp', 'Lig', 'Alt rol', 'Alt rol temeli', 'Tahmin EUR', 'Alt sınır EUR', 'Üst sınır EUR', 'Bilinen fiyat EUR', 'Fiyat tarihi', 'Slot puanı', 'İstatistik sezonu', 'Sözleşme bitişi'];
  const rows = result.robust.selected.map(p => [result.scenario_id, result.pool_version, result.decision_date, result.parameters.formation, result.parameters.budget_eur, result.parameters.gamma, p.slot_tr, p.player_name, p.clubs.join(' / '), p.league, p.subrole_tr, BASIS_TR[p.subrole_basis] || p.subrole_basis, p.cost_eur, p.lower_eur, p.upper_eur, p.known_price_eur, p.known_price_date, p.slot_score, p.stats_season, p.contract_expiration_date || '']);
  return '﻿' + [header, ...rows].map(row => row.map(csvCell).join(';')).join('\r\n');
}

// Mirrors football_dss.squad_robust (slot eligibility must match the solver).
export const FORMATIONS = {
  '4-3-3': { GK: 1, CB: 2, LB: 1, RB: 1, DM: 1, CM: 2, LW: 1, RW: 1, ST: 1 },
  '4-2-3-1': { GK: 1, CB: 2, LB: 1, RB: 1, DM: 2, AM: 1, LW: 1, RW: 1, ST: 1 },
  '4-4-2': { GK: 1, CB: 2, LB: 1, RB: 1, CM: 2, LM: 1, RM: 1, ST: 2 },
  '3-5-2': { GK: 1, CB: 3, LWB: 1, RWB: 1, DM: 1, CM: 2, ST: 2 },
};
export const SLOT_ROLES = { GK: ['GK'], CB: ['CB'], LB: ['FB'], RB: ['FB'], LWB: ['FB', 'W'], RWB: ['FB', 'W'], DM: ['DM', 'CM'], CM: ['CM', 'DM', 'AM'], AM: ['AM', 'CM'], LW: ['W'], RW: ['W'], LM: ['W', 'CM'], RM: ['W', 'CM'], ST: ['ST'] };
const SLOT_SIDE = { LB: 'L', LWB: 'L', LW: 'L', LM: 'L', RB: 'R', RWB: 'R', RW: 'R', RM: 'R' };
export const SLOT_TR = { GK: 'Kaleci', CB: 'Stoper', LB: 'Sol bek', RB: 'Sağ bek', LWB: 'Sol kanat bek', RWB: 'Sağ kanat bek', DM: 'Ön libero', CM: 'Merkez orta saha', AM: 'On numara', LW: 'Sol kanat', RW: 'Sağ kanat', LM: 'Sol orta saha', RM: 'Sağ orta saha', ST: 'Santrfor' };
const CURRENT_SEASON = '2026/2027';
const shortSeason = s => String(s).replace(/\/(\d{2})(\d{2})$/, '/$2');

export function eligible(candidate, slot) {
  if (!SLOT_ROLES[slot]?.includes(candidate.subrole)) return false;
  const side = SLOT_SIDE[slot];
  return !side || candidate.side == null || candidate.side === side;
}

// Slot instances of a formation in pitch order (attack -> goal, left -> right): [{key: 'CB#1', slot: 'CB'}, ...]
export function slotInstances(formation) {
  const slots = FORMATIONS[formation] || {};
  return PITCH_ROWS.map(row => row.flatMap(slot => Array.from({ length: slots[slot] || 0 }, (_, i) => ({ key: `${slot}#${i + 1}`, slot })))).filter(row => row.length);
}

function pitch(result) {
  const selected = result.robust.selected;
  const robust = result.robust_available !== false;
  return `<div class="squad-pitch robust-pitch" aria-label="Seçilen oyuncuların alt rol slotlarına göre yerleşimi"><div class="pitch-center" aria-hidden="true"></div>${PITCH_ROWS.map(row => {
    const players = row.flatMap(slot => selected.filter(p => p.slot === slot));
    if (!players.length) return '';
    return `<div class="pitch-role"><div class="pitch-players">${players.map(p => `<article class="pitch-player${p.locked ? ' locked' : ''}"><span class="slot-tag">${p.locked ? '🔒 ' : ''}${e(p.slot_tr)}</span><span class="pitch-avatar" aria-hidden="true">${e(initials(p.player_name))}</span><button class="player-link" data-open-robust="${e(p.profile_id)}">${e(p.player_name)}</button><small>${e(p.clubs.join(' / '))}</small><div><span>${euro(p.cost_eur)}</span><strong>${n(p.slot_score, 1)} puan</strong></div>${robust ? `<span class="pitch-range">${euro(p.lower_eur)}–${euro(p.upper_eur)}</span>` : ''}</article>`).join('')}</div></div>`;
  }).join('')}</div>`;
}

export function initRobustSquad({ fetchJSON, openPlayer }) {
  const container = document.querySelector('#robust-content');
  const resultsContainer = document.querySelector('#robust-results');
  const $ = s => document.querySelector(s);
  const pools = new Map();
  const locks = new Map();   // slot key ('CB#1') -> candidate
  let pool, seasons = [], season = CURRENT_SEASON, current, loading = false, pickingKey = null;

  async function poolFor(target) {
    if (!pools.has(target)) {
      const entry = seasons.find(item => item.season === target);
      const path = target === CURRENT_SEASON ? 'data/squad_pool_current.json' : entry?.path;
      if (!path) throw new Error('Bu sezon için kadro havuzu yok.');
      pools.set(target, fetchJSON(path).catch(error => { pools.delete(target); throw error; }));
    }
    return pools.get(target);
  }

  async function load() {
    try {
      try { seasons = (await fetchJSON('data/squad_pools/index.json')).seasons || []; } catch { seasons = []; }
      pool = await poolFor(season);
      if (pool.candidates.length !== pool.coverage.usable_players) throw new Error('Kadro havuzu kontrolü geçmedi.');
      renderForm();
    } catch (error) {
      container.innerHTML = `<div class="error-panel">Kadro verisi yüklenemedi. ${e(error.message)} <button id="retry-robust" class="button secondary">Tekrar dene</button></div>`;
      $('#retry-robust').addEventListener('click', load);
    }
  }

  const isRobust = () => pool?.config?.robust !== false;

  function renderForm() {
    const c = pool.coverage;
    const robust = isRobust();
    const formation = $('#robust-formation')?.value || '4-3-3';
    const notice = robust
      ? `<span class="model-badge">Güncel sezon · robust</span><p><strong>2026/27 · Karar tarihi ${e(pool.config.decision_date.split('-').reverse().join('.'))}</strong><br>Maliyet, değer modelinin 90 günlük piyasa değeri öngörüsüdür. Γ, en fazla kaç oyuncunun maliyetinin konformal üst sınıra çıkabileceğini belirler; kadro bu en kötü durumda da bütçe içinde kalır.</p>`
      : `<span class="model-badge">Geçmiş sezon · ${e(shortSeason(season))}</span><p><strong>${e(shortSeason(season))} sezonu sonu</strong><br>Maliyet, o sezonun değer kaydıdır (arşiv değeri veya geriye dönük model tahmini). Geçmiş sezonda öngörü aralığı olmadığından belirsizlik bütçesi Γ kullanılmaz. Puanlar o sezonun istatistiklerinden hesaplanır.</p>`;
    container.innerHTML = `<div class="squad-notice">${notice}</div><form id="robust-form"><fieldset id="robust-fields"><div class="squad-filters robust-filters">`
      + `<label>Sezon<select id="robust-season"><option value="${CURRENT_SEASON}">2026/27 · güncel (robust)</option>${[...seasons].reverse().map(s => `<option value="${e(s.season)}">${e(shortSeason(s.season))}</option>`).join('')}</select></label>`
      + `<label>Bütçe (milyon EUR)<input id="robust-budget" type="number" min="0" max="3000" step="0.1" value="150" required></label>`
      + `<label>Diziliş<select id="robust-formation">${Object.keys(FORMATIONS).map(f => `<option ${f === formation ? 'selected' : ''}>${f}</option>`).join('')}</select></label>`
      + `<label>Belirsizlik bütçesi Γ<select id="robust-gamma" ${robust ? '' : 'disabled'}>${robust ? '<option value="0">Γ = 0 · nominal</option><option value="1">Γ = 1</option><option value="2" selected>Γ = 2 · önerilen</option><option value="3">Γ = 3</option><option value="5">Γ = 5</option><option value="11">Γ = 11 · tüm kadro üst sınırda</option>' : '<option value="0">Geçmiş sezon · yok</option>'}</select></label>`
      + `<label>Oyun planı<select id="robust-style">${Object.entries(pool.config.styles || { dengeli: 'Dengeli' }).map(([k, v]) => `<option value="${e(k)}">${e(v)}</option>`).join('')}</select></label>`
      + `<label>Kimya ağırlığı<select id="robust-chemistry"><option value="0">Yok (yalnız puan)</option><option value="0.1">%10</option><option value="0.2">%20 · önerilen</option><option value="0.3">%30</option></select></label>`
      + `<label>Lig<select id="robust-league"><option value="">Tüm ligler</option>${Object.keys(c.by_league).sort().map(l => `<option>${e(l)}</option>`).join('')}</select></label>`
      + `<label>${robust ? '2025/26 en az dakika' : 'Sezonda en az dakika'}<select id="robust-minutes"><option value="900">900</option><option value="1800">1.800</option><option value="2700">2.700</option></select></label>`
      + `</div></fieldset></form><section class="lineup-editor" aria-labelledby="lineup-title"><div class="lineup-head"><div><h3 id="lineup-title">Diziliş · oyuncularını yerleştir</h3><p class="squad-small">Bir slota tıklayıp oyuncu seç; seçtiğin oyuncular 🔒 ile sabitlenir. Model kalan slotları bütçe, oyun planı ve kimyaya göre doldurur. Hiç oyuncu seçmezsen kadronun tamamını model kurar.</p></div><div class="lineup-actions"><button type="button" id="clear-locks" class="button secondary">Sabitlemeleri temizle</button><button type="button" id="solve-robust" class="button primary">Kalanları doldur <span aria-hidden="true">↗</span></button></div></div><div id="lineup-pitch"></div><div id="slot-picker" hidden></div></section>`
      + `<div class="squad-scope"><span><strong>${n(c.usable_players)}</strong> aday oyuncu · ${e(shortSeason(season))}</span><span>${Object.entries(c.by_subrole).map(([k, v]) => `${k} ${v}`).join(' · ')}</span></div>`
      + `<details class="squad-method"><summary>Model, alt roller ve puan nasıl kuruluyor?</summary><p><strong>Amaç:</strong> (1 − λ) · ortalama plan puanı + λ · kimya endeksi en büyüklenir. <strong>Robust bütçe (yalnız 2026/27):</strong> Σ c<sub>i</sub>y<sub>i</sub> + Γz + Σ p<sub>i</sub> ≤ B, p<sub>i</sub> + z ≥ d<sub>i</sub>y<sub>i</sub> (Bertsimas–Sim).</p><p><strong>Sabitleme:</strong> seçtiğin oyuncunun o slottaki atama değişkeni 1’e sabitlenir; maliyeti bütçeden düşer ve kimya bağları bu oyunculara göre hesaplanır.</p><p><strong>Slotlar:</strong> Yan bilgisi kaynakta varsa oyuncu yalnız o tarafa yerleşir. Komşu role yerleşen oyuncu puanının %85'ini alır.</p><p><strong>Puan:</strong> seçilen oyun planına göre aynı alt roldeki yüzdeliklerden hesaplanır; öğrenilmiş kalite veya gelecek performans değildir. Havuz: <code>${e(pool.pool_version)}</code></p></details><p id="robust-status" role="status" aria-live="polite"></p>`;
    $('#robust-season').value = season;
    $('#robust-season').addEventListener('change', changeSeason);
    $('#robust-formation').addEventListener('change', () => { const keys = new Set(slotInstances($('#robust-formation').value).flat().map(s => s.key)); [...locks.keys()].forEach(k => { if (!keys.has(k)) locks.delete(k); }); closePicker(); renderEditor(); });
    $('#robust-style').addEventListener('change', () => { if (pickingKey) renderPicker(); });
    $('#solve-robust').addEventListener('click', solve);
    $('#clear-locks').addEventListener('click', () => { locks.clear(); closePicker(); renderEditor(); });
    $('#robust-form').addEventListener('submit', event => { event.preventDefault(); solve(); });
    renderEditor();
  }

  async function changeSeason() {
    const target = $('#robust-season').value;
    $('#robust-status').textContent = 'Sezon havuzu yükleniyor…';
    try {
      const next = await poolFor(target);
      season = target; pool = next; locks.clear(); pickingKey = null; resultsContainer.innerHTML = '';
      renderForm();
    } catch (error) {
      $('#robust-status').textContent = `Sezon havuzu yüklenemedi: ${error.message}`;
      $('#robust-season').value = season;
    }
  }

  function lockedCost() {
    return [...locks.values()].reduce((sum, c) => sum + c.cost_eur, 0);
  }

  function renderEditor() {
    const rows = slotInstances($('#robust-formation').value);
    $('#lineup-pitch').innerHTML = `<div class="lineup-pitch">${rows.map(row => `<div class="lineup-row">${row.map(({ key, slot }) => {
      const c = locks.get(key);
      return c
        ? `<div class="lineup-slot filled${pickingKey === key ? ' picking' : ''}"><span class="slot-tag">🔒 ${e(SLOT_TR[slot])}</span><strong>${e(c.player_name)}</strong><small>${e(c.clubs.join(' / '))} · ${euro(c.cost_eur)}</small><button type="button" class="slot-remove" data-unlock="${e(key)}" aria-label="${e(c.player_name)} sabitlemesini kaldır">×</button></div>`
        : `<button type="button" class="lineup-slot empty${pickingKey === key ? ' picking' : ''}" data-pick="${e(key)}"><span class="slot-tag">${e(SLOT_TR[slot])}</span><span class="slot-plus" aria-hidden="true">+</span><small>Oyuncu seç</small></button>`;
    }).join('')}</div>`).join('')}</div><p class="squad-small lineup-summary">Sabitlenen ${locks.size}/${rows.flat().length} oyuncu${locks.size ? ` · toplam ${euro(lockedCost())}` : ''}</p>`;
  }

  function closePicker() { pickingKey = null; $('#slot-picker').hidden = true; $('#slot-picker').innerHTML = ''; }

  function renderPicker(query = $('#picker-search')?.value || '') {
    if (!pickingKey) return;
    const slot = pickingKey.split('#')[0];
    const style = $('#robust-style').value;
    const takenPlayers = new Set([...locks.entries()].filter(([k]) => k !== pickingKey).map(([, c]) => c.player_id));
    const q = query.trim().toLocaleLowerCase('tr').normalize('NFKD').replace(/\p{M}/gu, '');
    const list = pool.candidates.filter(c => eligible(c, slot) && !takenPlayers.has(c.player_id) && (!q || `${c.player_name} ${c.clubs.join(' ')}`.toLocaleLowerCase('tr').normalize('NFKD').replace(/\p{M}/gu, '').includes(q)))
      .sort((a, b) => ((b.style_scores || {})[style] ?? b.score) - ((a.style_scores || {})[style] ?? a.score)).slice(0, 40);
    $('#slot-picker').hidden = false;
    $('#slot-picker').innerHTML = `<div class="picker-head"><h4>${e(SLOT_TR[slot])} için oyuncu seç</h4><button type="button" class="slot-remove" id="picker-close" aria-label="Seçiciyi kapat">×</button></div><input id="picker-search" type="search" placeholder="Oyuncu veya kulüp ara…" value="${e(query)}" autocomplete="off"><ul class="picker-list">${list.map(c => `<li><button type="button" data-choose="${e(c.profile_id)}"><span><strong>${e(c.player_name)}</strong><small>${e(c.clubs.join(' / '))} · ${e(c.league)} · ${e(c.subrole_tr)}${c.age ? ` · ${e(c.age)} yaş` : ''}</small></span><span class="picker-figs"><b>${n((c.style_scores || {})[style] ?? c.score, 0)}</b><small>${euro(c.cost_eur)}</small></span></button></li>`).join('') || '<li class="squad-small">Bu slota uygun oyuncu bulunamadı.</li>'}</ul><p class="squad-small">Sıralama: seçili oyun planının puanı. Yalnız bu slota uygun alt roldeki oyuncular listelenir.</p>`;
    const input = $('#picker-search');
    input.addEventListener('input', () => renderPicker(input.value));
    input.focus(); input.setSelectionRange(input.value.length, input.value.length);
    $('#picker-close').addEventListener('click', () => { closePicker(); renderEditor(); });
  }

  container.addEventListener('click', event => {
    const pick = event.target.closest('[data-pick]');
    const unlock = event.target.closest('[data-unlock]');
    const choose = event.target.closest('[data-choose]');
    if (pick) { pickingKey = pick.dataset.pick; renderEditor(); renderPicker(''); }
    else if (unlock) { locks.delete(unlock.dataset.unlock); closePicker(); renderEditor(); }
    else if (choose) {
      const c = pool.candidates.find(item => item.profile_id === choose.dataset.choose);
      if (c && pickingKey) locks.set(pickingKey, c);
      closePicker(); renderEditor();
    }
  });

  async function solve() {
    if (loading) return;
    const amount = Number($('#robust-budget').value);
    if (!Number.isFinite(amount) || amount < 0 || amount > 3000) { $('#robust-status').textContent = 'Bütçe 0–3.000 milyon EUR arasında olmalı.'; return; }
    const chemistry = Number($('#robust-chemistry').value);
    const params = { mode: 'current', season, budget_eur: Math.round(amount * 1_000_000), formation: $('#robust-formation').value, gamma: isRobust() ? Number($('#robust-gamma').value) : 0,
      league: $('#robust-league').value, minimum_minutes: Number($('#robust-minutes').value), style: $('#robust-style').value, chemistry,
      locked: [...locks.entries()].map(([key, c]) => ({ profile_id: c.profile_id, slot: key.split('#')[0] })), pool_version: pool.pool_version };
    loading = true; $('#robust-fields').disabled = true; $('#solve-robust').disabled = true;
    $('#robust-status').textContent = chemistry > 0 ? 'Kimyalı çok amaçlı model çözülüyor; bu 10–50 saniye sürebilir…' : 'Kadro hesaplanıyor…';
    resultsContainer.innerHTML = '';
    try {
      if (!['127.0.0.1', 'localhost'].includes(location.hostname)) throw new Error('Kadro hesabı yerel uygulama üzerinden kullanılabilir.');
      const response = await fetch('http://127.0.0.1:4174/api/optimize', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(params), signal: AbortSignal.timeout(120000) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Kadro hesaplanamadı.');
      if (data.pool_version !== pool.pool_version) throw new Error('Kadro havuzu güncellendi. Sayfayı yenile.');
      checkRobustResult(data);
      current = data;
      render(data);
      $('#robust-status').textContent = data.robust.message;
    } catch (error) {
      const message = error.name === 'TimeoutError' ? 'Hesap süre sınırını aştı.' : error.message === 'Failed to fetch' ? 'Yerel kadro hesabına ulaşılamadı. Uygulamanın başlatıldığı terminali kontrol et (npm run dev).' : error.message;
      $('#robust-status').textContent = message;
      resultsContainer.innerHTML = `<div class="error-panel" role="alert">${e(message)}</div>`;
    } finally {
      loading = false; $('#robust-fields').disabled = false; $('#solve-robust').disabled = false;
    }
  }

  function render(result) {
    const model = result.robust;
    if (!model.selected.length) {
      resultsContainer.innerHTML = `<div class="squad-empty"><span class="empty-symbol" aria-hidden="true">∅</span><h2>Bu koşullarda geçerli kadro yok.</h2><p>${e(model.message || '')}</p><p>Bütçeyi artırabilir, Γ'yı düşürebilir, sabitlemeleri azaltabilir veya lig filtresini kaldırabilirsin.</p></div>`;
      return;
    }
    const s = checkRobustResult(result);
    const cmp = result.comparison;
    const gamma = result.parameters.gamma;
    const robust = result.robust_available !== false;
    const nominalNote = gamma && cmp ? `<div class="squad-benchmark"><div><h3>Nominal kadroyla karşılaştırma (Γ=0)</h3><p>Aynı bütçeyle belirsizliği yok sayan kadro ${n(result.nominal.total_score, 1)} puan alır, ama Γ=${gamma} en kötü durumunda maliyeti <strong>${euro(cmp.nominal_worst_case_at_gamma_eur)}</strong> olur${cmp.nominal_worst_case_at_gamma_eur > result.parameters.budget_eur ? ' — bütçeyi aşar' : ''}.</p></div><div><span>Robust puan kaybı ${n(cmp.score_loss, 1)} (${'%' + n(cmp.score_loss_pct, 2)})</span><strong>Ortak oyuncu oranı (Jaccard) ${n(cmp.jaccard, 2)}</strong></div></div>` : '';
    const lockedCount = model.selected.filter(p => p.locked).length;
    const kpis = robust
      ? `<div><span>Tahmini toplam değer</span><strong>${euro(s.nominal)}</strong></div><div><span>En kötü durum (Γ=${gamma})</span><strong>${euro(s.worst)}</strong></div><div><span>Tüm oyuncular üst sınırda</span><strong>${euro(s.upper)}</strong></div>`
      : `<div><span>Sezon sonu toplam değer</span><strong>${euro(s.nominal)}</strong></div><div><span>Bütçe</span><strong>${euro(result.parameters.budget_eur)}</strong></div><div><span>Sabitlenen</span><strong>${lockedCount} oyuncu</strong></div>`;
    resultsContainer.innerHTML = `<div class="squad-result-heading"><div><div class="eyebrow">${robust ? 'ROBUST İLK 11' : 'İLK 11'} · ${e(shortSeason(result.season))}</div><h2>${e(result.parameters.formation)}${robust ? ` · Γ = ${gamma}` : ''}</h2><p class="style-line"><span class="chip">${e(result.style_label || 'Dengeli')}</span>${result.parameters.chemistry ? `<span class="chip">Kimya ağırlığı %${n(100 * result.parameters.chemistry)}</span>` : ''}${lockedCount ? `<span class="chip">🔒 ${lockedCount} sabit oyuncu</span>` : ''}</p><p>${e(model.status === 'optimal' ? 'Optimal · çözücü toleransı içinde' : 'Geçerli çözüm · optimum kanıtlanmadı')} · ${n(model.seconds, 2)} sn · ${n(result.candidate_players)} aday</p></div><div class="result-actions"><button id="adopt-robust" class="button secondary" type="button">Sahaya aktar ve düzenle</button><button id="export-robust" class="button secondary" type="button">Kadro CSV indir</button></div></div><div class="squad-kpis">${kpis}<div><span>Tercih puanı</span><strong>${n(s.score, 1)} <small>/ ${model.selected.length * 100}</small></strong></div><div><span>Kimya endeksi</span><strong>${n(model.chemistry_index, 1)} <small>/ 100</small></strong></div></div>${chemistryPanel(model)}${pitch(result)}${nominalNote}<details class="squad-table-details"><summary>Oyuncu, alt rol temeli ve değerler</summary><div class="table-scroll"><table class="squad-table"><thead><tr><th>Slot</th><th>Oyuncu</th><th>Alt rol</th><th>${robust ? 'Tahmin' : 'Sezon değeri'}</th><th>${robust ? '%90 aralık' : 'Değer türü'}</th><th>Bilinen fiyat</th><th>Puan</th><th>Öne çıkan yetkinlikler</th></tr></thead><tbody>${model.selected.map(p => `<tr><td>${p.locked ? '🔒 ' : ''}${e(p.slot_tr)}</td><td><button class="player-link" data-open-robust="${e(p.profile_id)}">${e(p.player_name)}</button><small> ${e(p.league)}</small></td><td>${e(p.subrole_tr)} · ${e(BASIS_TR[p.subrole_basis] || p.subrole_basis)}</td><td>${euro(p.cost_eur)}</td><td>${robust ? `${euro(p.lower_eur)}–${euro(p.upper_eur)}` : e(p.value_kind === 'model_estimate' ? 'geriye dönük tahmin' : 'arşiv değeri')}</td><td>${p.known_price_eur ? euro(p.known_price_eur) + ' · ' + e(p.known_price_date || '') : '—'}</td><td>${n(p.slot_score, 1)}</td><td class="comp-cell">${topCompetencies(p, pool)}</td></tr>`).join('')}</tbody></table></div></details><p class="squad-small">${robust ? 'Değerler doğrulanmış güncel fiyat değil, tarihli kaynak fiyatından üretilmiş 90 günlük deneysel öngörüdür.' : 'Değerler o sezonun kaynak kaydı veya geriye dönük model tahminidir; transfer bedeli değildir.'} Puan maç başarısı, oyuncu uyumu veya transfer edilebilirlik garantisi vermez.</p><p class="squad-trace">Senaryo: <code>${e(result.scenario_id)}</code> · Havuz: <code>${e(result.pool_version)}</code></p>`;
    $('#export-robust').addEventListener('click', () => {
      const url = URL.createObjectURL(new Blob([robustCSV(current)], { type: 'text/csv;charset=utf-8' }));
      const a = document.createElement('a'); a.href = url; a.download = `${current.scenario_id}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    });
    $('#adopt-robust').addEventListener('click', () => {
      locks.clear();
      const counters = {};
      for (const p of model.selected) {
        counters[p.slot] = (counters[p.slot] || 0) + 1;
        const c = pool.candidates.find(item => item.profile_id === p.profile_id);
        if (c) locks.set(`${p.slot}#${counters[p.slot]}`, c);
      }
      closePicker(); renderEditor();
      $('#lineup-pitch').scrollIntoView({ behavior: 'smooth', block: 'center' });
      $('#robust-status').textContent = 'Kadro sahaya aktarıldı. Değiştirmek istediğin oyuncunun sabitlemesini kaldırıp yeniden hesapla.';
    });
  }

  resultsContainer.addEventListener('click', async event => {
    const button = event.target.closest('[data-open-robust]');
    if (!button) return;
    try { await openPlayer(button.dataset.openRobust, season); } catch { $('#robust-status').textContent = 'Oyuncu profili yüklenemedi.'; }
  });
  load();
}
