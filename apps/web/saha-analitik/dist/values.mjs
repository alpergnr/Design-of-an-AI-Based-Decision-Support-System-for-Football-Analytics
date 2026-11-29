import { escapeHTML as e, formatNumber as n } from './core.mjs';

export function money(value) {
  if (!Number.isFinite(value)) return '—';
  return value >= 1_000_000 ? `€${n(value / 1_000_000, 1)} mn` : `€${n(value / 1000, value >= 100_000 ? 0 : 1)} bin`;
}

export function valueLabel(value) {
  if (value?.kind === 'model_estimate' && value.method_version === 'role-value-v2') return value.prediction_method?.startsWith('persistence') ? '90 gün referansı (deneysel)' : '90 gün öngörüsü (deneysel)';
  return value?.kind === 'verified_source' ? 'Kaynak değeri' : value?.kind === 'dated_source_reference' ? 'Son kaynak kaydı' : value?.kind === 'archival_source' ? 'Arşiv değeri' : value?.context === 'retrospective_backcast' ? 'Geriye dönük tahmin' : 'Model tahmini (deneysel)';
}

export function valueCell(value) {
  if (!value || !Number.isFinite(value.value_eur)) return '<span>—</span>';
  const subtitle = value.kind === 'model_estimate' ? `${money(value.lower_eur)}–${money(value.upper_eur)}` : value.valuation_date;
  return `<span class="valuation-amount">${money(value.value_eur)}</span><span class="valuation-kind ${value.kind === 'model_estimate' ? 'estimated' : ''}">${e(valueLabel(value))}</span><span class="valuation-range">${e(subtitle)}</span>${value.kind === 'dated_source_reference' ? '<span class="valuation-range">Güncelliği doğrulanmadı</span>' : ''}`;
}

export function valuePanel(value, player = null) {
  if (!value) return '';
  const estimated = value.kind === 'model_estimate';
  const dated = value.kind === 'dated_source_reference';
  const context = value.context === 'retrospective_backcast' ? 'Bu eski sezon için geriye dönük model tahminidir; zaman ayrımlı deney sonucu değildir.' : 'Geçmiş fiyatlarla eğitilmiş tahmindir; güncel kaynak fiyatı olarak doğrulanmadı.';
  const dateLine = estimated ? context : `Değer tarihi: ${e(value.valuation_date)}${value.observed_at ? ` · Kaynak kontrolü: ${e(value.observed_at)}` : ''}.`;
  const model = value.experimental_estimate || (estimated ? value : null);
  const v2 = model?.method_version === 'role-value-v2';
  const labels = {saves:'kurtarış',goals_against:'yenilen gol',clean_sheets:'gol yemeden bitirme',tackles_won:'kazanılan müdahale',interceptions:'top kesme',clearances:'uzaklaştırma',tackles:'müdahale',progressive_passes:'ilerletici pas',pass_completion_pct:'pas yüzdesi',assists:'asist',key_passes:'kilit pas',progressive_carries:'ilerletici taşıma',non_penalty_goals:'penaltısız gol',non_penalty_xg:'penaltısız xG',shots:'şut'};
  const facts = v2 ? `<p>Karar tarihi: <strong>${e(model.forecast_origin)}</strong> · hedef: <strong>${e(model.forecast_target)}</strong> · ${n(model.horizon_days)} gün. Mevki: ${e(model.family)}. Seçilen yöntem: <strong>${e(model.prediction_method)}</strong>.</p><p>Kararda bilinen fiyat: ${money(model.known_price_eur)}${model.known_price_date ? ` · ${e(model.known_price_date)}` : ' · kaynak bulunamadı'}. Önceki sezon özetleri: ${e(model.statistics_seasons?.join(', ') || 'yok')}.</p>${model.prediction_method?.includes('role') ? `<p>Bu mevki için kullanılan istatistik grubu: ${e([...(model.observed_role_metrics || []), ...(model.missing_role_metrics || [])].map(key => labels[key] || key).join(', '))}. Eksikler eğitimden öğrenilen işlem ve eksik veri göstergesiyle ele alındı.</p>` : '<p>Bu mevki için seçim dönemi fiyat geçmişi/yaş/kullanım modelini tercih etti; rol istatistikleri eklenen adaylar daha iyi sonuç vermedi.</p>'}${model.missing_role_metrics?.length ? `<p>En yeni geçmiş sezonda eksik: ${e(model.missing_role_metrics.map(key => labels[key] || key).join(', '))}. Bunlar gözlenmiş sıfır değildir.</p>` : ''}<p>Ekrandaki süren sezonun kısa dönem istatistikleri bu 90 günlük öngörüye tam sezon verisi olarak sokulmadı.</p>${model.warnings?.includes('no_completed_season_history') ? '<p class="valuation-warning">Önceki sezon istatistiği bulunamadı; bu oyuncuda güven düşüktür.</p>' : ''}${model.warnings?.includes('no_baseline_price') ? '<p class="valuation-warning">Başlangıç fiyatı yok; ayrı mevki değer düzeyi modeli kullanıldı. Bu grubun hatası daha yüksektir.</p>' : ''}` : player && model ? `<p>V1 girdileri: ${n(player.minutes)} dakika, ${n(player.appearances)} maç, ${n(player.goals)} gol, ${n(player.assists)} asist, ${n(player.shots)} şut; yaş/mevki/lig ve ortak oranlar.</p>` : '';
  const modelDetail = model ? `<details class="experimental-value"><summary>${v2 ? 'Mevkiye göre v2 öngörüsünü incele' : 'Deneysel model sonucunu incele'}</summary><p><strong>${money(model.value_eur)}</strong> · aralık ${money(model.lower_eur)} – ${money(model.upper_eur)}.</p><p>${v2 ? 'Dört mevki ayrı modellerle değerlendirildi. Karar anından sonraki fiyat ve performans bilgisi girdiye alınmadı. Bu sonuç güncel kaynak fiyatı değildir.' : 'İlk model fiyat geçmişi ve kariyer gelişimini kullanmıyor; ana güncel fiyat olarak onaylanmadı.'}</p>${facts}<p>${intervalLabel(model)}. Aralık geçmiş hata dağılımına dayanır; güncel sezon için kapsama garantisi değildir.</p></details>` : '';
  return `<section class="valuation-panel" aria-label="Oyuncunun değer karşılığı"><div class="valuation-panel-top"><div><span class="model-kicker">DEĞER KARŞILIĞI</span><h3>${money(value.value_eur)}</h3></div><span class="valuation-kind ${estimated ? 'estimated' : ''}">${e(valueLabel(value))}</span></div>${dated ? '<p class="valuation-warning"><strong>Bu tarihli son kaynak kaydıdır. Bugünkü piyasa değeri olduğu doğrulanmadı.</strong></p>' : ''}${estimated ? `<p class="valuation-interval">${intervalLabel(value)}: <strong>${money(value.lower_eur)} – ${money(value.upper_eur)}</strong></p>` : ''}<p>${dateLine} ${value.source_url ? `<a href="${e(value.source_url)}" target="_blank" rel="noopener noreferrer">Kaynağı aç ↗</a>` : ''}</p>${estimated && value.warnings?.includes('low_minutes') ? '<p class="valuation-warning">600 dakikadan az gözlem var; tahmini daha temkinli yorumla.</p>' : ''}${value.warnings?.includes('missing_birth_year') ? '<p class="valuation-warning">Doğum yılı eksik. Kimlik bağlantısı kurulmadı; modelin eksik veri işlemi uygulandı.</p>' : ''}${modelDetail}<p>Bu sayı transfer bedeli veya maaş değildir.</p></section>`;
}

export function intervalLabel(value) {
  if (value?.interval_method === 'cqr') return '%90 konformal kantil aralığı (CQR)';
  if (value?.interval_method === 'split') return '%90 split konformal aralığı';
  return 'Deneysel model aralığı';
}
