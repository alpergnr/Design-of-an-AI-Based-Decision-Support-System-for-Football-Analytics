import { escapeHTML as e, formatNumber as n } from './core.mjs';

const SPLIT = '#c97a1e';
const CQR = '#13905c';
const pct = (value, digits = 1) => `%${n(100 * value, digits)}`;
const mn = value => `€${n(value / 1e6, 2)} mn`;
const METHOD_TR = { split: 'Split (v2)', mondrian: 'Mondrian (fiyat dilimi)', normalized: 'Normalize', cqr: 'CQR' };
const methodName = key => (METHOD_TR[key.replace('_recent', '')] || key) + (key.endsWith('_recent') ? ' · son 2 tarih' : '');
const STRATEGY_TR = { last_price: 'Son fiyat', forecast: 'Tahmin (Γ=0)' };
const strategyName = key => STRATEGY_TR[key] || `Robust Γ=${key.replace('robust_g', '')}`;
const ROLE_TR = { CB: 'Stoper', FB: 'Bek', DM: 'Ön libero', CM: 'Merkez OS', AM: 'On numara', W: 'Kanat', ST: 'Santrfor' };

// Grouped horizontal-free vertical bars: two series per category, legend + direct value labels.
export function groupedBars({ categories, series, max = 1, format = v => pct(v, 0), reference = null, label }) {
  const width = 640, height = 230, left = 38, bottom = 34, top = 14, plotH = height - top - bottom, plotW = width - left - 10;
  const band = plotW / categories.length, barW = Math.min(26, (band - 18) / series.length);
  const y = v => top + plotH * (1 - v / max);
  const grid = [0, .25, .5, .75, 1].map(t => `<line class="grid" x1="${left}" x2="${width - 10}" y1="${y(t * max)}" y2="${y(t * max)}"/><text x="${left - 6}" y="${y(t * max) + 3}" text-anchor="end">${format(t * max)}</text>`).join('');
  const bars = categories.map((category, i) => {
    const x0 = left + i * band + (band - series.length * barW - (series.length - 1) * 2) / 2;
    return series.map((s, j) => {
      const v = s.values[i];
      const x = x0 + j * (barW + 2), h = Math.max(0, y(0) - y(v));
      return `<g class="hit"><rect x="${x}" y="${y(v)}" width="${barW}" height="${h}" rx="4" fill="${s.color}"><title>${e(category)} · ${e(s.name)}: ${format(v)}</title></rect><text x="${x + barW / 2}" y="${y(v) - 4}" text-anchor="middle" class="bar-value">${format(v)}</text></g>`;
    }).join('') + `<text x="${left + i * band + band / 2}" y="${height - 12}" text-anchor="middle">${e(category)}</text>`;
  }).join('');
  const ref = reference === null ? '' : `<line class="reference" x1="${left}" x2="${width - 10}" y1="${y(reference)}" y2="${y(reference)}"/><text x="${left + 4}" y="${y(reference) - 5}" text-anchor="start" class="reference-label">Hedef ${format(reference)}</text>`;
  const legend = `<div class="chart-legend">${series.map(s => `<span><i style="background:${s.color}"></i>${e(s.name)}</span>`).join('')}</div>`;
  return `${legend}<svg class="finding-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="${e(label)}">${grid}${ref}${bars}<line class="axis" x1="${left}" x2="${width - 10}" y1="${y(0)}" y2="${y(0)}"/></svg>`;
}

// Single-series line over ordered strategies.
export function lineChart({ categories, values, max, format, label, color = CQR }) {
  const width = 640, height = 210, left = 44, right = 14, top = 18, bottom = 34, plotH = height - top - bottom, plotW = width - left - right;
  const inset = 24; const x = i => left + inset + (categories.length === 1 ? (plotW - 2 * inset) / 2 : ((plotW - 2 * inset) * i) / (categories.length - 1));
  const y = v => top + plotH * (1 - v / max);
  const grid = [0, .25, .5, .75, 1].map(t => `<line class="grid" x1="${left}" x2="${width - right}" y1="${y(t * max)}" y2="${y(t * max)}"/><text x="${left - 6}" y="${y(t * max) + 3}" text-anchor="end">${format(t * max)}</text>`).join('');
  const path = values.map((v, i) => `${i ? 'L' : 'M'}${x(i)},${y(v)}`).join('');
  const points = values.map((v, i) => `<g class="hit"><circle cx="${x(i)}" cy="${y(v)}" r="14" fill="transparent"><title>${e(categories[i])}: ${format(v)}</title></circle><circle cx="${x(i)}" cy="${y(v)}" r="4.5" fill="${color}" stroke="#fff" stroke-width="2" pointer-events="none"/><text x="${x(i)}" y="${y(v) - 10}" text-anchor="middle" class="bar-value">${format(v)}</text><text x="${x(i)}" y="${height - 12}" text-anchor="middle">${e(categories[i])}</text></g>`).join('');
  return `<svg class="finding-chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="${e(label)}">${grid}<path d="${path}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round"/>${points}<line class="axis" x1="${left}" x2="${width - right}" y1="${y(0)}" y2="${y(0)}"/></svg>`;
}

function valueCard(v) {
  const gain = 1 - v.model_mae_eur / v.persistence_mae_eur;
  return `<article class="data-card full-width finding"><div class="finding-head"><span class="model-kicker">1 · DEĞER ÖNGÖRÜSÜ</span><h2>Mevkiye göre 90 günlük değer modeli</h2></div><div class="finding-kpis"><div><span>Model MAE</span><strong>${mn(v.model_mae_eur)}</strong></div><div><span>Fiyatı sabit tutma MAE</span><strong>${mn(v.persistence_mae_eur)}</strong></div><div><span>Hata azalması</span><strong>${pct(gain)}</strong></div><div><span>Fark için %95 bootstrap</span><strong>${n(v.bootstrap_ci95[0] / 1e6, 3)} / ${n(v.bootstrap_ci95[1] / 1e6, 3)}</strong></div></div><div class="table-scroll"><table class="model-results-table"><thead><tr><th>Hedef tarihi</th><th>n</th><th>Model MAE</th><th>Referans MAE</th></tr></thead><tbody>${Object.entries(v.by_date).map(([date, r]) => `<tr><th>${e(date)}</th><td>${n(r.rows)}</td><td>${mn(r.model)}</td><td>${mn(r.persistence)}</td></tr>`).join('')}</tbody></table></div><p>Aynı ${n(v.rows)} son test gözlemi. Ocak 2026'da model referansın biraz gerisinde kalır; toplam iyileşme her tarihte tekrarlanmaz. Model: <code>${e(v.model_id)}</code>.</p></article>`;
}

function conformalCard(c) {
  const order = ['split', 'mondrian', 'normalized', 'cqr', 'split_recent', 'mondrian_recent', 'normalized_recent', 'cqr_recent'];
  const tiers = ['<1M', '1-3M', '3-10M', '10-30M', '>=30M'];
  const tierLabel = { '<1M': '<1 mn', '1-3M': '1–3 mn', '3-10M': '3–10 mn', '10-30M': '10–30 mn', '>=30M': '≥30 mn' };
  const split = c.conditional.split.by_price_tier, chosen = c.conditional[c.chosen].by_price_tier;
  const chart = groupedBars({ categories: tiers.map(t => tierLabel[t]), max: 1, reference: c.nominal, label: 'Fiyat dilimine göre aralık kapsamı',
    series: [{ name: 'Split (v2, eski)', color: SPLIT, values: tiers.map(t => split[t].coverage) }, { name: 'CQR (seçilen)', color: CQR, values: tiers.map(t => chosen[t].coverage) }] });
  const dates = Object.keys(c.conditional.split.by_target_date);
  const b = c.bootstrap;
  return `<article class="data-card full-width finding"><div class="finding-head"><span class="model-kicker">2 · BELİRSİZLİK</span><h2>Konformal öngörü aralıkları</h2></div><p>Nokta tahmin modeli değiştirilmedi; yalnız %${n(100 * c.nominal)} hedefli aralığın kuruluşu karşılaştırıldı. Yöntem, kalibrasyon döneminin içindeki geriye dönük testte (${e(c.backtest_dates[0].join(', '))} → ${e(c.backtest_dates[1].join(', '))}) kapsamı ≥ %88 olanlar arasından en düşük Winkler aralık skoruyla seçildi. Son test seçimde kullanılmadı.</p><div class="finding-kpis"><div><span>Seçilen yöntem</span><strong>${e(methodName(c.chosen))}</strong></div><div><span>Son test kapsamı</span><strong>${pct(c.final.split.coverage)} → ${pct(c.final[c.chosen].coverage)}</strong></div><div><span>Aralık skoru (log)</span><strong>${n(c.final.split.mean_interval_score_log, 3)} → ${n(c.final[c.chosen].mean_interval_score_log, 3)}</strong></div><div><span>Kapsam farkı %95 GA</span><strong>+${n(100 * b.coverage_difference_ci95[0], 1)} / +${n(100 * b.coverage_difference_ci95[1], 1)} puan</strong></div></div><h3 class="finding-sub">Fiyat dilimine göre son test kapsamı</h3>${chart}<p class="chart-note">Eski tek yarıçaplı aralık ucuz oyuncularda kapsamı düşürüp pahalılarda gereksiz genişliyordu. CQR, oyuncunun özelliklerine göre asimetrik ve uyarlanabilir aralık verir.</p><details class="model-features"><summary>Tüm yöntemler ve tarih bazlı kapsam tablosu</summary><div class="table-scroll"><table class="model-results-table"><thead><tr><th>Yöntem</th><th>Geriye dönük kapsam</th><th>Geriye dönük skor</th><th>Son test kapsam</th><th>Son test skor</th><th>Medyan genişlik</th></tr></thead><tbody>${order.map(k => `<tr${k === c.chosen ? ' class="chosen-row"' : ''}><th>${e(methodName(k))}${k === c.chosen ? ' ✓' : ''}</th><td>${pct(c.backtest[k].coverage)}</td><td>${n(c.backtest[k].mean_interval_score_log, 3)}</td><td>${pct(c.final[k].coverage)}</td><td>${n(c.final[k].mean_interval_score_log, 3)}</td><td>${mn(c.final[k].median_width_eur)}</td></tr>`).join('')}</tbody></table></div><div class="table-scroll"><table class="model-results-table"><thead><tr><th>Hedef tarihi</th><th>Split kapsam</th><th>CQR kapsam</th></tr></thead><tbody>${dates.map(d => `<tr><th>${e(d)}</th><td>${pct(c.conditional.split.by_target_date[d].coverage)}</td><td>${pct(c.conditional[c.chosen].by_target_date[d].coverage)}</td></tr>`).join('')}</tbody></table></div></details><p>Ekim 2025 hedefinde kapsam %90'ın altında kalır; zaman içindeki piyasa kayması değiştirilebilirlik varsayımını zayıflatır. Aralık kimliği: <code>${e(c.interval_id)}</code>.</p></article>`;
}

function subroleCard(s) {
  const full = s.feature_sets.full, reduced = s.feature_sets.reduced;
  const labels = full.confusion.labels;
  const matrix = full.confusion.matrix;
  const rowsum = matrix.map(r => r.reduce((a, b) => a + b, 0));
  const cell = (v, i) => { const share = rowsum[i] ? v / rowsum[i] : 0; return `<td style="background:rgba(19,144,92,${(share * .85).toFixed(3)});color:${share > .5 ? '#fff' : '#36513a'}" title="${n(v)} oyuncu-sezon">${pct(share, 0)}</td>`; };
  const basis = s.current;
  return `<article class="data-card full-width finding"><div class="finding-head"><span class="model-kicker">3 · ALT ROLLER</span><h2>Stoper, bek, 6–8–10, kanat, santrfor</h2></div><p>Kaynak etiketi Transfermarkt'ın Haziran 2026 anlık <em>sub_position</em> alanıdır. Kimliği eşleşmeyen oyuncular için istatistiklerden alt rol tahmin eden sınıflandırıcı kuruldu: ${n(s.labelled_rows)} oyuncu-sezon, ${n(s.labelled_players)} oyuncu; ${n(s.holdout_players)} oyuncu hiçbir seçimde kullanılmadan ayrıldı.</p><div class="finding-kpis"><div><span>Tam özellik makro-F1</span><strong>${n(full.holdout.macro_f1, 3)}</strong></div><div><span>Kısıtlı özellik makro-F1</span><strong>${n(reduced.holdout.macro_f1, 3)}</strong></div><div><span>Mevki çoğunluğu referansı</span><strong>${n(full.baseline.macro_f1, 3)}</strong></div><div><span>Tam özellik doğruluk</span><strong>${pct(full.holdout.accuracy)}</strong></div></div><h3 class="finding-sub">Ayrılmış oyuncularda karışıklık matrisi (satır: gerçek)</h3><div class="table-scroll"><table class="confusion-table"><thead><tr><th></th>${labels.map(l => `<th>${e(ROLE_TR[l])}</th>`).join('')}</tr></thead><tbody>${matrix.map((row, i) => `<tr><th>${e(ROLE_TR[labels[i]])}</th>${row.map(v => cell(v, i)).join('')}</tr>`).join('')}</tbody></table></div><p class="chart-note">En çok karışan çiftler ön libero ↔ merkez orta saha ve on numara ↔ kanat; bu roller sezon özetlerinde benzer istatistik izi bırakır. Kısıtlı özellikler (gol, asist, şut, müdahale, top kesme) güncel kaynakta bulunanlarla sınırlıdır.</p><p>2026/27'de alt rol temeli: kaynak etiketi ${n(basis.transfermarkt_snapshot || 0)}, tam sınıflandırıcı ${n(basis.classifier_full || 0)}, kısıtlı sınıflandırıcı ${n(basis.classifier_reduced || 0)}, kaleci ${n(basis.listed_goalkeeper || 0)}. Tahminler arayüzde olasılığıyla birlikte "≈" işaretiyle gösterilir.</p></article>`;
}

function robustCard(r) {
  const order = ['forecast', 'robust_g1', 'robust_g2', 'robust_g3', 'robust_g5', 'robust_g11'];
  const p = r.paired;
  const categories = order.map(k => k === 'forecast' ? 'Γ=0' : k === 'robust_g11' ? 'Γ=11 (kutu)' : `Γ=${k.replace('robust_g', '')}`);
  const overrun = lineChart({ categories, values: order.map(k => p[k].overrun_rate), max: .6, format: v => pct(v, 0), label: 'Γ değerine göre bütçe aşım oranı', color: SPLIT });
  const loss = lineChart({ categories, values: order.map(k => p[k].score_loss_vs_forecast_pct / 100), max: .06, format: v => pct(v, 1), label: 'Γ değerine göre tercih puanı kaybı', color: CQR });
  return `<article class="data-card full-width finding"><div class="finding-head"><span class="model-kicker">4 · ROBUST KADRO</span><h2>Sağlamlığın bedeli: geriye dönük test</h2></div><p>Son test tarihlerinde (${e(Object.keys(r.pool_sizes).join(', '))}) karar 90 gün önce verilmiş gibi kuruldu: maliyet = v2 tahmini, sapma = CQR üst sınırı − tahmin. Kadronun gerçekleşen maliyeti hedef tarihteki kaynak değerleriyle ölçüldü. ${e(r.formation)} alt rollü diziliş; ${e(r.budgets.join(', '))} milyon € bütçe; tüm ligler ve tek tek ligler. Her stratejinin çözüm verdiği ${n(p.forecast.scenarios)} ortak senaryo.</p><div class="finding-kpis"><div><span>Nominal (Γ=0) aşım</span><strong>${pct(p.forecast.overrun_rate)}</strong></div><div><span>Son fiyatla plan aşım</span><strong>${pct(p.last_price.overrun_rate)}</strong></div><div><span>Γ=2 aşım · puan kaybı</span><strong>${pct(p.robust_g2.overrun_rate)} · ${pct(p.robust_g2.score_loss_vs_forecast_pct / 100)}</strong></div><div><span>Γ=5 aşım · puan kaybı</span><strong>${pct(p.robust_g5.overrun_rate)} · ${pct(p.robust_g5.score_loss_vs_forecast_pct / 100)}</strong></div></div><div class="chart-pair"><div><h3 class="finding-sub">Bütçe aşım oranı</h3>${overrun}</div><div><h3 class="finding-sub">Tercih puanı kaybı (Γ=0'a göre)</h3>${loss}</div></div><details class="model-features"><summary>Tablo görünümü</summary><div class="table-scroll"><table class="model-results-table"><thead><tr><th>Strateji</th><th>Aşım oranı</th><th>Ortalama puan</th><th>Puan kaybı</th></tr></thead><tbody>${['last_price', ...order].map(k => `<tr><th>${e(strategyName(k))}</th><td>${pct(p[k].overrun_rate)}</td><td>${n(p[k].mean_score, 1)}</td><td>${pct(p[k].score_loss_vs_forecast_pct / 100)}</td></tr>`).join('')}</tbody></table></div></details><p>Senaryolar aynı oyuncu havuzlarını paylaştığından bağımsız deneme sayılmaz; oranlar betimseldir. Puan insan ağırlıklı alt rol yüzdeliğidir; maç başarısı değildir.</p></article>`;
}

export function renderFindings(data) {
  return `${valueCard(data.value_model)}${conformalCard(data.conformal)}${subroleCard(data.subroles)}${robustCard(data.robust)}`;
}

export function initFindings({ fetchJSON }) {
  const container = document.querySelector('#findings-content');
  let loaded = false;
  return async function show() {
    if (loaded) return;
    try {
      const data = await fetchJSON('data/research_summary.json');
      if (data.schema_version !== 'research-summary-v1') throw new Error('Bulgu özeti sürümü desteklenmiyor.');
      container.innerHTML = renderFindings(data);
      loaded = true;
    } catch (error) {
      container.innerHTML = `<div class="error-panel">Bulgular yüklenemedi. ${e(error.message)}</div>`;
    }
  };
}
