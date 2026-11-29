import { escapeHTML as e, formatNumber as n, POSITIONS, initials, csvCell } from './core.mjs';

const euro = value => `${n(value / 1_000_000, 2)} milyon EUR`;
const dateText = value => value.split('-').reverse().join('.');
const labels = { clean_sheets: 'Gol yemeden tamamlanan maç', goals_against: 'Yenilen gol', saves: 'Kurtarış', tackles: 'Müdahale', interceptions: 'Pas arası', clearances: 'Uzaklaştırma', progressive_passes: 'İlerletici pas', pass_completion_pct: 'Pas isabeti', key_passes: 'Kilit pas', progressive_carries: 'İlerletici taşıma', non_penalty_xg: 'Penaltısız xG', non_penalty_goals: 'Penaltısız gol', shots: 'Şut' };

export function checkSquadResult(result) {
  const selected = result.optimized.selected;
  if (!selected.length) return null;
  const needed = Object.values(result.slots).reduce((a, b) => a + b, 0);
  if (selected.length !== needed) throw new Error('Kadro oyuncu sayısı kontrolünü geçemedi.');
  if (new Set(selected.map(player => player.transfermarkt_id)).size !== needed || new Set(selected.map(player => player.player_id)).size !== needed) throw new Error('Kadroda yinelenen oyuncu var.');
  for (const [role, count] of Object.entries(result.slots)) if (selected.filter(player => player.assigned_role === role).length !== count) throw new Error('Kadro mevki kontrolünü geçemedi.');
  const cost = selected.reduce((sum, player) => sum + player.cost_eur, 0);
  const score = selected.reduce((sum, player) => sum + player.score, 0);
  if (cost > result.parameters.budget_eur || cost !== result.optimized.total_cost_eur || Math.abs(score - result.optimized.total_score) > 1e-5) throw new Error('Kadro maliyet veya puan kontrolünü geçemedi.');
  return { cost, score, remaining: result.parameters.budget_eur - cost };
}

export function squadCSV(result) {
  checkSquadResult(result);
  const header = ['Senaryo', 'Havuz sürümü', 'Karar tarihi', 'Sezon', 'Diziliş', 'Bütçe EUR', 'Çözücü durumu', 'Bağıl açıklık', 'Mevki', 'Oyuncu', 'Kulüp', 'Lig', 'Piyasa değeri göstergesi EUR', 'Değer tarihi', 'Tercih puanı', 'Transfermarkt ID', 'Maliyet türü', 'Puan türü'];
  const rows = result.optimized.selected.map(player => [result.scenario_id, result.pool_version, result.decision_date, result.season, result.parameters.formation, result.parameters.budget_eur, result.optimized.status, result.optimized.mip_gap, player.assigned_role, player.player_name, player.clubs.join(' / '), player.league, player.cost_eur, player.valuation_date, player.score, player.transfermarkt_id, result.cost_type, result.score_type]);
  return '\uFEFF' + [header, ...rows].map(row => row.map(csvCell).join(';')).join('\r\n');
}

export function initSquad({ fetchJSON, openPlayer }) {
  const container = document.querySelector('#squad-content');
  const resultsContainer = document.querySelector('#squad-results');
  let pool;
  let currentResult;
  let loading = false;
  const $ = selector => document.querySelector(selector);

  async function load() {
    try {
      pool = await fetchJSON('data/squad_pool.json');
      if (pool.schema_version !== 'squad-pool-v1' || pool.candidates.length !== pool.coverage.usable_profiles) throw new Error('Kadro havuzu kapsam kontrolünü geçemedi.');
      const config = pool.config;
      container.innerHTML = `<div class="squad-notice"><span class="model-badge">Tarihsel senaryo</span><p><strong>2024/25 · Karar tarihi ${dateText(config.decision_date)}</strong><br>Bütçe, bu tarihteki piyasa değerlerinin toplamına uygulanır. Gerçek transfer bedeli ve maaş dahil değildir.</p></div><form id="squad-form"><fieldset id="squad-fields"><div class="squad-filters"><label>Bütçe (milyon EUR)<input id="squad-budget" type="number" min="0" max="2000" step="0.1" value="50" required></label><label>Diziliş<select id="squad-formation">${Object.keys(config.formations).map(formation => `<option>${formation}</option>`).join('')}</select></label><label>Lig<select id="squad-league"><option value="">Tüm ligler</option>${Object.keys(pool.coverage.by_league).sort().map(league => `<option>${e(league)}</option>`).join('')}</select></label><label>En az dakika<select id="squad-minutes"><option value="600">600 dakika</option><option value="900">900 dakika</option><option value="1800">1.800 dakika</option><option value="2700">2.700 dakika</option></select></label><button id="solve-squad" type="submit" class="button primary">Kadroyu hesapla <span aria-hidden="true">↗</span></button></div></fieldset></form><div class="squad-scope"><span><strong>${n(pool.coverage.usable_players)}</strong> tekil oyuncu · ${n(pool.coverage.usable_profiles)} lig profili</span><span>GK ${pool.coverage.by_role.GK} · DF ${pool.coverage.by_role.DF} · MF ${pool.coverage.by_role.MF} · FW ${pool.coverage.by_role.FW}</span></div><p class="squad-small">Mevki sayıları çok mevkili oyuncuları içerebilir. Dizilişler GK/DF/MF/FW ailelerini kullanır; stoper/bek ve sağ/sol kanat ayrımı yapılmaz. Her oyuncu en fazla bir kez seçilir.</p><details class="squad-method"><summary>Tercih puanı ve maliyet nasıl hesaplanıyor?</summary><p>Puanlar, insan tarafından seçilmiş ağırlıklarla 2017/18–2022/23 aynı ana mevki referans yüzdeliklerinden hesaplanır. Bu bir öğrenilmiş kalite puanı veya gelecek performans tahmini değildir. Savunma ve kaleci istatistikleri takım bağlamından etkilenir.</p><div class="squad-weights">${Object.entries(config.score_weights).map(([role, metrics]) => `<div><strong>${e(POSITIONS[role])}</strong><ul>${metrics.map(metric => `<li>${e(labels[metric.field])}${metric.denominator === 'minutes' ? ' / 90 dk' : metric.denominator === 'appearances' ? ' / maç' : ' (%)'} · %${n(metric.weight * 100)}${metric.direction < 0 ? ' · düşük değer tercih edilir' : ''}</li>`).join('')}</ul></div>`).join('')}</div><p>Her oyuncu için karar tarihindeki veya öncesindeki son piyasa değeri kullanılır; 365 günden eski ve eksik değerler dışlanır. İsim ve doğum yılı tekil eşleşmeyen kayıtlar otomatik havuza alınmaz. Bu eşleşme uzman tarafından doğrulanmış kimlik etiketi değildir. Güncel Transfermarkt mevkii ve piyasa değeri tarihsel girdiye taşınmaz.</p><p>Havuz sürümü: <code>${e(pool.pool_version)}</code></p></details><p id="squad-status" role="status" aria-live="polite"></p>`;
      $('#squad-form').addEventListener('submit', solve);
      if (!$('#squad-data-card')) $('#data-content').insertAdjacentHTML('beforeend', `<article class="data-card full-width" id="squad-data-card"><h2>Tarihli maliyet ve kadro modeli</h2><p>2024/25 sezonu ve ${dateText(config.decision_date)} karar tarihi için ${n(pool.coverage.minute_quality_profiles)} dakika/kalite uygun profilin ${n(pool.coverage.usable_profiles)} tanesi, ${n(pool.coverage.usable_players)} tekil oyuncu kadro havuzuna girdi. İsim/doğum yılı belirsizliği ve eski/eksik değerler dışarıda bırakıldı.</p><p>Maliyet kaynağı: <a href="https://github.com/dcaribou/transfermarkt-datasets" target="_blank" rel="noopener noreferrer">Transfermarkt veri hazırlayıcısının açık tabloları ↗</a>. ${n(pool.source.tables[0].rows)} oyuncu, ${n(pool.source.tables[1].rows)} tarihli değer kaydı hash ile sabitlendi. Ad + doğum yılı bağlantıları kaynaklar arası tutarlılık kontrolüdür; uzman doğrulamalı kimlik etiketi değildir.</p><p>Kadro hesabı ikili oyuncu–mevki ataması kullanır: bütçe, mevki sayıları, uygunluk ve tek oyuncu kısıtları aynı anda sağlanır. Tercih puanı insan ağırlıklı tarihsel referans yüzdelikleridir. Kaleci puanı ayrı bir referans hesabıdır; kümeleme modeli olarak sunulmaz. Süre sınırı ve bağıl optimalite açıklığı sonuç ekranında gösterilir.</p><p>Piyasa değeri gerçek transfer bedeli veya maaş değildir. Güncel Transfermarkt mevkii ve değeri tarihsel karara taşınmaz. Oyuncu uyumu, kulübün satış isteği, maaş ve sakatlık bu modelde yoktur.</p><p>Havuz sürümü: <code>${e(pool.pool_version)}</code></p></article>`);
    } catch (error) {
      container.innerHTML = `<div class="error-panel">Kadro verisi yüklenemedi. ${e(error.message)} <button id="retry-squad-data" class="button secondary">Tekrar dene</button></div>`;
      $('#retry-squad-data').addEventListener('click', load);
    }
  }

  async function solve(event) {
    event.preventDefault();
    if (loading) return;
    const amount = Number($('#squad-budget').value);
    if (!Number.isFinite(amount) || amount < 0 || amount > 2000) return;
    const params = { budget_eur: Math.round(amount * 1_000_000), formation: $('#squad-formation').value, league: $('#squad-league').value, minimum_minutes: Number($('#squad-minutes').value), pool_version: pool.pool_version };
    loading = true;
    $('#squad-fields').disabled = true;
    $('#squad-status').textContent = 'Bütçe ve mevki kısıtlarıyla kadro hesaplanıyor…';
    $('#solve-squad').textContent = 'Hesaplanıyor…';
    currentResult = null;
    resultsContainer.innerHTML = '';
    try {
      if (!['127.0.0.1', 'localhost'].includes(location.hostname)) throw new Error('Kadro hesabı yerel uygulama üzerinden kullanılabilir.');
      const response = await fetch('http://127.0.0.1:4174/api/optimize', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(params), signal: AbortSignal.timeout(25000) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Kadro hesaplanamadı.');
      if (data.pool_version !== pool.pool_version) throw new Error('Kadro havuzu güncellendi. Sayfayı yenile.');
      checkSquadResult(data);
      currentResult = data;
      renderResult(data);
      $('#squad-status').textContent = data.optimized.message;
    } catch (error) {
      const message = error.name === 'TimeoutError' ? 'Hesap yanıtı süre sınırını aştı. Yeniden deneyebilirsin.' : error.message === 'Failed to fetch' ? 'Yerel kadro hesabına ulaşılamadı. Uygulamanın başlatıldığı terminali kontrol et.' : error.message;
      $('#squad-status').textContent = message;
      resultsContainer.innerHTML = `<div class="error-panel" role="alert">${e(message)}</div>`;
    } finally {
      loading = false;
      $('#squad-fields').disabled = false;
      $('#solve-squad').innerHTML = 'Kadroyu hesapla <span aria-hidden="true">↗</span>';
    }
  }

  function renderResult(result) {
    const model = result.optimized;
    const minimum = result.minimum_cost;
    const floorText = minimum.total_cost_eur !== undefined ? `Bu filtrelerde en düşük maliyet çözümü: ${euro(minimum.total_cost_eur)} (${minimum.status === 'optimal' ? 'çözücü toleransı içinde optimal' : 'optimum kanıtlanmadı'}).` : 'Bu filtrelerde minimum maliyetli kadro bulunamadı.';
    if (!model.selected.length) {
      resultsContainer.innerHTML = `<div class="squad-empty"><span class="empty-symbol" aria-hidden="true">∅</span><h2>${model.status === 'infeasible' ? 'Bu koşullarda geçerli kadro yok.' : 'Hesap tamamlanamadı.'}</h2><p>${e(model.message)}</p><p>${e(floorText)}</p><p>Bütçeyi artırabilir, lig filtresini kaldırabilir veya dakika eşiğini düşürebilirsin.</p></div>`;
      return;
    }
    const summary = checkSquadResult(result);
    const status = model.status === 'optimal' ? 'Optimal · çözücü toleransı içinde' : 'Geçerli çözüm · optimum kanıtlanmadı';
    const greedy = result.greedy;
    resultsContainer.innerHTML = `<div class="squad-result-heading"><div><div class="eyebrow">KISITLARI SAĞLAYAN İLK 11</div><h2>${e(result.parameters.formation)} kadro sonucu</h2><p>${e(status)} · ${n(model.seconds, 2)} sn · ${n(result.candidate_players)} aday oyuncu</p></div><button id="export-squad" class="button secondary">Kadro CSV indir</button></div><div class="squad-kpis"><div><span>Toplam piyasa değeri</span><strong>${euro(summary.cost)}</strong></div><div><span>Kalan bütçe</span><strong>${euro(summary.remaining)}</strong></div><div><span>Tercih puanı toplamı</span><strong>${n(summary.score, 2)} <small>/ ${model.selected.length * 100}</small></strong></div><div><span>Bağıl optimalite açıklığı</span><strong>${model.mip_gap === null ? '—' : n(model.mip_gap, 6)}</strong></div></div><div class="squad-pitch" id="squad-pitch" aria-label="Seçilen oyuncuların kaba mevki ailelerine göre yerleşimi"><div class="pitch-center" aria-hidden="true"></div>${['FW', 'MF', 'DF', 'GK'].map(role => `<div class="pitch-role"><span class="pitch-role-label">${e(POSITIONS[role])} · ${result.slots[role]}</span><div class="pitch-players">${model.selected.filter(player => player.assigned_role === role).map(player => `<article class="pitch-player"><span class="pitch-avatar" aria-hidden="true">${e(initials(player.player_name))}</span><button class="player-link" data-open-squad="${e(player.profile_id)}">${e(player.player_name)}</button><small>${e(player.clubs.join(' / '))}</small><div><span>${euro(player.cost_eur)}</span><strong>${n(player.score, 1)} puan</strong></div></article>`).join('')}</div></div>`).join('')}</div><div class="squad-benchmark"><div><h3>Açgözlü referansla karşılaştırma</h3><p>GK → DF → MF → FW sırasıyla puan/maliyet oranına göre seçim; aynı bütçe ve tek oyuncu kısıtları.</p></div><div>${greedy.status === 'feasible' ? `<span>Referans ${n(greedy.total_score, 2)} · Maliyet ${euro(greedy.total_cost_eur)}</span><strong>Optimizasyon farkı ${n(result.score_gain_over_greedy, 2)} puan</strong>` : `<strong>Referans tam kadro kuramadı.</strong><span>Bu, problemin çözümsüz olduğunu göstermez.</span>`}</div></div><details class="squad-table-details"><summary>Oyuncuları ve değer tarihlerini tablo olarak gör</summary><div class="table-scroll"><table class="squad-table"><thead><tr><th>Mevki</th><th>Oyuncu</th><th>Lig</th><th>Piyasa değeri</th><th>Değer tarihi</th><th>Tercih puanı</th></tr></thead><tbody>${model.selected.map(player => `<tr><td>${e(player.assigned_role)}</td><td><button class="player-link" data-open-squad="${e(player.profile_id)}">${e(player.player_name)}</button></td><td>${e(player.league)}</td><td>${euro(player.cost_eur)}</td><td>${dateText(player.valuation_date)}</td><td>${n(player.score, 2)}</td></tr>`).join('')}</tbody></table></div></details><p class="squad-small">${e(floorText)}<br>Bu sonuç seçilen tercih puanını iyileştirir; gerçek maç başarısı, oyuncuların birlikte uyumu veya transfer edilebilirliği hakkında garanti vermez.</p><p class="squad-trace">Senaryo: <code>${e(result.scenario_id)}</code> · Karar: ${dateText(result.decision_date)} · Havuz: <code>${e(result.pool_version)}</code></p>`;
    $('#export-squad').addEventListener('click', () => {
      const url = URL.createObjectURL(new Blob([squadCSV(currentResult)], { type: 'text/csv;charset=utf-8' }));
      const anchor = document.createElement('a'); anchor.href = url; anchor.download = `${currentResult.scenario_id}.csv`; anchor.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    });
  }

  resultsContainer.addEventListener('click', async event => {
    const button = event.target.closest('[data-open-squad]');
    if (!button) return;
    try { await openPlayer(button.dataset.openSquad, pool.config.season); }
    catch { $('#squad-status').textContent = 'Oyuncu profili yüklenemedi.'; }
  });
  load();
}
