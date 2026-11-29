# 6. Başlangıç veri sözlüğü

Bu bir **hedef veri sözleşmesidir**. Henüz üretilmeyen tablolar mevcut veri gibi sunulmaz. Sağlayıcı şeması, örnek dosyalar ve [resmî dokümantasyon](https://github.com/hudl/open-data/tree/master/doc) üzerinden veri işleme aşamasında doğrulanacak.

## Temel kurallar

- Kimlikler isimlerden üretilmez; sağlayıcının sayısal ID'si kullanılır. Ad yalnız gösterim alanıdır.
- Tekillik anahtarları aşağıda belirtilmiştir; tekrarlar raporlanır.
- Eksik değer `null/NA`, gözlenen sıfır `0` olarak ayrılır.
- Tarih `YYYY-MM-DD`; zaman damgası açık saat dilimi içerir.
- Maliyet pozitif sayıdır ve tek birim/tür/senaryo içinde karşılaştırılır.

## matches — maç listesi

Anahtar: `dataset_id + match_id`.

| Alan | Tür | Anlam |
| --- | --- | --- |
| dataset_id | metin | Sağlayıcı + sabit commit + lig/sezon |
| match_id | tamsayı | Sağlayıcı maç kimliği |
| competition_id / season_id | tamsayı | Lig ve sezon kimlikleri |
| match_date | tarih | Maçın oynandığı tarih |
| home_team_id / away_team_id | tamsayı | Takım kimlikleri |
| home_score / away_score | tamsayı veya eksik | Kaydedilen skor; özellik olarak gelecek bilgisi sızdırmamalı |
| events_available / lineups_available | boolean | Gerekli dosya fiilen erişilip doğrulandı mı? |

## player_match — üretilecek oyuncu-maç tablosu

Anahtar: `dataset_id + match_id + team_id + player_id`.

| Alan | Tür | Anlam/kural |
| --- | --- | --- |
| player_id / player_name | tamsayı / metin | Kaynak kimlik ve gösterim adı |
| team_id | tamsayı | İlgili maçtaki takım; transfer halinde değişebilir |
| started | boolean | Başlangıç kadrosunda mı? |
| minutes_played | ondalık | Sahadaki süre aralıklarından hesaplanır; süre kuralı ayrıca sürümlenir |
| position_family | enum | GK, CB, FB, CM, W, ST; kaynak mevkiden açık eşleme |
| passes_attempted / completed | tamsayı veya eksik | Başarısızlık ve özel pas durumları kaynak şemasına göre tanımlanır |
| progressive_passes | tamsayı veya eksik | Dondurulmuş yön/mesafe kuralıyla türetilen pas sayısı |
| carries | tamsayı veya eksik | Kaydedilmiş top taşıma sayısı |
| shots / non_penalty_shots | tamsayı veya eksik | Şut olayı ve penaltı ayrımı |
| provider_xg / non_penalty_xg | ondalık veya eksik | Sağlayıcı şut xG toplamı; gözlenmeyen xG sıfır doldurulmaz |
| interceptions / ball_recoveries | tamsayı veya eksik | Kaynak tanımına göre aksiyon sayıları |
| touches_or_actions | tamsayı veya eksik | Seçilen olay alt kümesinin sayısı; “dokunuş” ile eşdeğer sayılmaz |
| feature_coverage_flags | yapı | Hangi metriklerin o maçta güvenilir biçimde gözlendiği |

Kurtarış/kaleci özellikleri ayrı şemada ele alınabilir. Basınç, xA veya düello başarısı gibi alanlar veri kapsamı ve tanımları doğrulanmadan zorunlu yapılmaz.

## player_profiles — üretilecek karar tarihli profil

Anahtar: `dataset_id + feature_version + window_start + window_end + player_id`.

| Alan | Tür | Anlam/kural |
| --- | --- | --- |
| window_start / window_end | tarih | Profilde kullanılan gözlem aralığı |
| decision_date | tarih | Tavsiye için varsayılan karar zamanı; pencereyi izlemeli |
| total_minutes / observed_matches | sayısal | Gerçekte gözlenen süre ve maç sayısı |
| eligible_positions | liste | Optimizasyondaki slot uygunluğu; belirsizlik kuralları kayıtlı |
| *_per90 | ondalık veya eksik | Uygun sayım metriklerinin 90 dakikaya dönüşümü |
| pass_completion_rate | [0,1] veya eksik | Başarılı pas / pas denemesi; sıfır paydada eksik |
| profile_cluster_id | kimlik veya eksik | Modelin istatistiksel kümesi |
| profile_label | metin veya eksik | Merkez özelliklerden yorumlanan betimleyici etiket |
| score_by_slot | yapı | q_ir değerleri ve ağırlık sürümü |
| quality_flags | liste | Düşük dakika, eksik veri vb. |

## player_costs — ayrı maliyet girdisi

Anahtar: `player_id + scenario_id + as_of_date + cost_type`. Aktif senaryoda bir oyuncu için tek geçerli maliyet seçilir.

| Alan | Tür | Anlam |
| --- | --- | --- |
| player_id | tamsayı | Sağlayıcı oyuncu kimliği; adla yaklaşık eşleşme tek başına yeterli değil |
| cost_value | pozitif ondalık | Hesapta kullanılan maliyet |
| cost_unit | metin | Örn. `scenario_points` veya ortak tarihe getirilmiş para birimi |
| cost_type | enum | `scenario`, `market_value`, `transfer_fee`, `annual_wage` |
| as_of_date | tarih | Gerçek kaynak tarihi veya varsayılan senaryo tarihi |
| source_url | URL veya boş | Gerçek veri için doğrulanabilir kaynak; senaryo için boş olabilir |
| scenario_id | metin | Hangi maliyet düzenine ait olduğu |

Transfer bedeli ve maaşın tek maliyete dönüştürülmesi gerekiyorsa dönem ve toplama kuralı ayrıca tanımlanır. Başlangıç CSV'si yalnız başlık içerir; gerçek oyuncu maliyeti uydurulmadı.

## scenario_runs — üretilecek deney/çözüm kaydı

`run_id`, `dataset_id`, `model_version`, `decision_date`, `config_hash`, `budget`, `cost_unit`, `cost_type`, `scenario_id`, `formation`, `candidate_count`, `selected_assignments`, `total_cost`, `objective_value`, `solver_status`, `mip_gap`, `solve_seconds`, `created_at`.

## Türetme kuralları kayıt defteri

| Özellik | Başlangıç önerisi | Dondurulmadan önce doğrulanacak |
| --- | --- | --- |
| Oynama süresi | Başlangıç/değişiklik/ihraç/dönem sonu aralıkları | Duraklama ve uzatma süresinin paydaya etkisi; dönem saatleri |
| İlerletici pas | Hücum yönünde normalize x farkı en az 0,10 saha uzunluğu | Koordinat yönü, duran toplar ve kendi yarı saha davranışı |
| Konum özellikleri | Uygun aksiyonların normalize ortalama/dağılımı | Sağlayıcı koordinatı; olay konumu ile tüm hareketin aynı olmadığı |
| Başarılı pas | Kaynak başarısızlık kategorilerine göre | Eksik outcome alanının anlamı ve özel olaylar |

Bu öneriler evrensel futbol tanımı değildir. Nihai tanımlar kodla aynı sürümde saklanır.
