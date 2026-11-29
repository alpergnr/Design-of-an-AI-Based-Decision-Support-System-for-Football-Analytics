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

export function robustCSV(result) {
  checkRobustResult(result);
  const header = ['Senaryo', 'Havuz', 'Karar tarihi', 'Diziliş', 'Bütçe EUR', 'Gamma', 'Slot', 'Oyuncu', 'Kulüp', 'Lig', 'Alt rol', 'Alt rol temeli', 'Tahmin EUR', 'Alt sınır EUR', 'Üst sınır EUR', 'Bilinen fiyat EUR', 'Fiyat tarihi', 'Slot puanı', 'İstatistik sezonu', 'Sözleşme bitişi'];
  const rows = result.robust.selected.map(p => [result.scenario_id, result.pool_version, result.decision_date, result.parameters.formation, result.parameters.budget_eur, result.parameters.gamma, p.slot_tr, p.player_name, p.clubs.join(' / '), p.league, p.subrole_tr, BASIS_TR[p.subrole_basis] || p.subrole_basis, p.cost_eur, p.lower_eur, p.upper_eur, p.known_price_eur, p.known_price_date, p.slot_score, p.stats_season, p.contract_expiration_date || '']);
  return '﻿' + [header, ...rows].map(row => row.map(csvCell).join(';')).join('\r\n');
}

function pitch(result) {
  const selected = result.robust.selected;
  return `<div class="squad-pitch robust-pitch" aria-label="Seçilen oyuncuların alt rol slotlarına göre yerleşimi"><div class="pitch-center" aria-hidden="true"></div>${PITCH_ROWS.map(row => {
    const players = row.flatMap(slot => selected.filter(p => p.slot === slot));
    if (!players.length) return '';
    return `<div class="pitch-role"><div class="pitch-players">${players.map(p => `<article class="pitch-player"><span class="slot-tag">${e(p.slot_tr)}</span><span class="pitch-avatar" aria-hidden="true">${e(initials(p.player_name))}</span><button class="player-link" data-open-robust="${e(p.profile_id)}">${e(p.player_name)}</button><small>${e(p.clubs.join(' / '))}</small><div><span>${euro(p.cost_eur)}</span><strong>${n(p.slot_score, 1)} puan</strong></div><span class="pitch-range">${euro(p.lower_eur)}–${euro(p.upper_eur)}</span></article>`).join('')}</div></div>`;
  }).join('')}</div>`;
}

export function initRobustSquad({ fetchJSON, openPlayer }) {
  const container = document.querySelector('#robust-content');
  const resultsContainer = document.querySelector('#robust-results');
  const $ = s => document.querySelector(s);
  let pool, current, loading = false;

  async function load() {
    try {
      pool = await fetchJSON('data/squad_pool_current.json');
      if (pool.schema_version !== 'squad-pool-current-v1' || pool.candidates.length !== pool.coverage.usable_players) throw new Error('Güncel kadro havuzu kontrolü geçmedi.');
      const c = pool.coverage;
      container.innerHTML = `<div class="squad-notice"><span class="model-badge">Güncel sezon · robust</span><p><strong>2026/27 · Karar tarihi ${e(pool.config.decision_date.split('-').reverse().join('.'))}</strong><br>Maliyet, v2 modelinin 90 günlük piyasa değeri öngörüsüdür. Γ, en fazla kaç oyuncunun maliyetinin konformal üst sınıra çıkabileceğini belirler; kadro bu en kötü durumda da bütçe içinde kalır.</p></div><form id="robust-form"><fieldset id="robust-fields"><div class="squad-filters robust-filters"><label>Bütçe (milyon EUR)<input id="robust-budget" type="number" min="0" max="3000" step="0.1" value="150" required></label><label>Diziliş<select id="robust-formation"><option>4-3-3</option><option>4-2-3-1</option><option>4-4-2</option><option>3-5-2</option></select></label><label>Belirsizlik bütçesi Γ<select id="robust-gamma"><option value="0">Γ = 0 · nominal</option><option value="1">Γ = 1</option><option value="2" selected>Γ = 2 · önerilen</option><option value="3">Γ = 3</option><option value="5">Γ = 5</option><option value="11">Γ = 11 · tüm kadro üst sınırda</option></select></label><label>Lig<select id="robust-league"><option value="">Tüm ligler</option>${Object.keys(c.by_league).sort().map(l => `<option>${e(l)}</option>`).join('')}</select></label><label>2025/26 en az dakika<select id="robust-minutes"><option value="900">900</option><option value="1800">1.800</option><option value="2700">2.700</option></select></label><button id="solve-robust" type="submit" class="button primary">Kadroyu hesapla <span aria-hidden="true">↗</span></button></div></fieldset></form><div class="squad-scope"><span><strong>${n(c.usable_players)}</strong> aday oyuncu · ${n(c.current_players)} güncel oyuncunun</span><span>${Object.entries(c.by_subrole).map(([k, v]) => `${k} ${v}`).join(' · ')}</span></div><p class="squad-small">Havuz dışında kalanlar: 2025/26'da büyük beş ligde 900 dakikası olmayan ${n(c.exclusions.no_completed_2025_26_profile_with_900_minutes || 0)} oyuncu, tarihli fiyatı olmadığı için tahmin hatası yüksek olan ${n(c.exclusions.no_dated_price_forecast || 0)} oyuncu.</p><details class="squad-method"><summary>Model, alt roller ve puan nasıl kuruluyor?</summary><p><strong>Amaç:</strong> Σ q<sub>is</sub>x<sub>is</sub> en büyüklenir. <strong>Robust bütçe:</strong> Σ c<sub>i</sub>y<sub>i</sub> + Γz + Σ p<sub>i</sub> ≤ B, p<sub>i</sub> + z ≥ d<sub>i</sub>y<sub>i</sub> (Bertsimas–Sim). d<sub>i</sub> = konformal üst sınır − tahmin. Tamsayı Γ için bu, "en pahalıya sapan Γ oyuncu" senaryosunun tam doğrusal karşılığıdır.</p><p><strong>Slotlar:</strong> stoper, sağ/sol bek, ön libero, merkez orta saha, on numara, sağ/sol kanat, santrfor. Yan bilgisi kaynakta varsa yalnız o tarafa yerleşir. Komşu role yerleşen oyuncu puanının %85'ini alır.</p><p><strong>Puan:</strong> 2025/26 tamamlanmış sezonda aynı alt roldeki oyuncular arasında insan ağırlıklı yüzdelik; yalnız güncel kaynakta var olan alanlarla (gol, asist, şut, müdahale, top kesme, kaleci alanları, dakika). Öğrenilmiş kalite veya gelecek performans değildir.</p><p>Geriye dönük testte (Bulgular sayfası) Γ=2, nominal plana göre bütçe aşım oranını belirgin düşürürken tercih puanından yaklaşık %1,5 kaybettirdi. Havuz: <code>${e(pool.pool_version)}</code></p></details><p id="robust-status" role="status" aria-live="polite"></p>`;
      $('#robust-form').addEventListener('submit', solve);
    } catch (error) {
      container.innerHTML = `<div class="error-panel">Güncel kadro verisi yüklenemedi. ${e(error.message)} <button id="retry-robust" class="button secondary">Tekrar dene</button></div>`;
      $('#retry-robust').addEventListener('click', load);
    }
  }

  async function solve(event) {
    event.preventDefault();
    if (loading) return;
    const amount = Number($('#robust-budget').value);
    if (!Number.isFinite(amount) || amount < 0 || amount > 3000) return;
    const params = { mode: 'current', budget_eur: Math.round(amount * 1_000_000), formation: $('#robust-formation').value, gamma: Number($('#robust-gamma').value), league: $('#robust-league').value, minimum_minutes: Number($('#robust-minutes').value), pool_version: pool.pool_version };
    loading = true; $('#robust-fields').disabled = true;
    $('#robust-status').textContent = 'Robust bütçe ve alt rol kısıtlarıyla kadro hesaplanıyor…';
    resultsContainer.innerHTML = '';
    try {
      if (!['127.0.0.1', 'localhost'].includes(location.hostname)) throw new Error('Kadro hesabı yerel uygulama üzerinden kullanılabilir.');
      const response = await fetch('http://127.0.0.1:4174/api/optimize', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(params), signal: AbortSignal.timeout(45000) });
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
      loading = false; $('#robust-fields').disabled = false;
    }
  }

  function render(result) {
    const model = result.robust;
    if (!model.selected.length) {
      resultsContainer.innerHTML = `<div class="squad-empty"><span class="empty-symbol" aria-hidden="true">∅</span><h2>Bu koşullarda geçerli kadro yok.</h2><p>${e(model.message || '')}</p><p>Bütçeyi artırabilir, Γ'yı düşürebilir veya lig filtresini kaldırabilirsin.</p></div>`;
      return;
    }
    const s = checkRobustResult(result);
    const cmp = result.comparison;
    const gamma = result.parameters.gamma;
    const nominalNote = gamma && cmp ? `<div class="squad-benchmark"><div><h3>Nominal kadroyla karşılaştırma (Γ=0)</h3><p>Aynı bütçeyle belirsizliği yok sayan kadro ${n(result.nominal.total_score, 1)} puan alır, ama Γ=${gamma} en kötü durumunda maliyeti <strong>${euro(cmp.nominal_worst_case_at_gamma_eur)}</strong> olur${cmp.nominal_worst_case_at_gamma_eur > result.parameters.budget_eur ? ' — bütçeyi aşar' : ''}.</p></div><div><span>Robust puan kaybı ${n(cmp.score_loss, 1)} (${'%' + n(cmp.score_loss_pct, 2)})</span><strong>Ortak oyuncu oranı (Jaccard) ${n(cmp.jaccard, 2)}</strong></div></div>` : '';
    resultsContainer.innerHTML = `<div class="squad-result-heading"><div><div class="eyebrow">ROBUST İLK 11 · 2026/27</div><h2>${e(result.parameters.formation)} · Γ = ${gamma}</h2><p>${e(model.status === 'optimal' ? 'Optimal · çözücü toleransı içinde' : 'Geçerli çözüm · optimum kanıtlanmadı')} · ${n(model.seconds, 2)} sn · ${n(result.candidate_players)} aday</p></div><button id="export-robust" class="button secondary">Kadro CSV indir</button></div><div class="squad-kpis"><div><span>Tahmini toplam değer</span><strong>${euro(s.nominal)}</strong></div><div><span>En kötü durum (Γ=${gamma})</span><strong>${euro(s.worst)}</strong></div><div><span>Tüm oyuncular üst sınırda</span><strong>${euro(s.upper)}</strong></div><div><span>Tercih puanı</span><strong>${n(s.score, 1)} <small>/ ${model.selected.length * 100}</small></strong></div></div>${pitch(result)}${nominalNote}<details class="squad-table-details"><summary>Oyuncu, alt rol temeli ve değer aralıkları</summary><div class="table-scroll"><table class="squad-table"><thead><tr><th>Slot</th><th>Oyuncu</th><th>Alt rol</th><th>Tahmin</th><th>%90 aralık</th><th>Bilinen fiyat</th><th>Puan</th><th>Sözleşme</th></tr></thead><tbody>${model.selected.map(p => `<tr><td>${e(p.slot_tr)}</td><td><button class="player-link" data-open-robust="${e(p.profile_id)}">${e(p.player_name)}</button><small> ${e(p.league)}</small></td><td>${e(p.subrole_tr)} · ${e(BASIS_TR[p.subrole_basis] || p.subrole_basis)}</td><td>${euro(p.cost_eur)}</td><td>${euro(p.lower_eur)}–${euro(p.upper_eur)}</td><td>${p.known_price_eur ? euro(p.known_price_eur) + ' · ' + e(p.known_price_date) : '—'}</td><td>${n(p.slot_score, 1)}</td><td>${e(p.contract_expiration_date || '—')}</td></tr>`).join('')}</tbody></table></div></details><p class="squad-small">Değerler doğrulanmış güncel fiyat değil, tarihli kaynak fiyatından üretilmiş 90 günlük deneysel öngörüdür. Sözleşme bilgisi Haziran 2026 kaynak anlık görüntüsüdür. Puan maç başarısı, oyuncu uyumu veya transfer edilebilirlik garantisi vermez.</p><p class="squad-trace">Senaryo: <code>${e(result.scenario_id)}</code> · Havuz: <code>${e(result.pool_version)}</code></p>`;
    $('#export-robust').addEventListener('click', () => {
      const url = URL.createObjectURL(new Blob([robustCSV(current)], { type: 'text/csv;charset=utf-8' }));
      const a = document.createElement('a'); a.href = url; a.download = `${current.scenario_id}.csv`; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    });
  }

  resultsContainer.addEventListener('click', async event => {
    const button = event.target.closest('[data-open-robust]');
    if (!button) return;
    try { await openPlayer(button.dataset.openRobust, '2026/2027'); } catch { $('#robust-status').textContent = 'Oyuncu profili yüklenemedi.'; }
  });
  load();
}
