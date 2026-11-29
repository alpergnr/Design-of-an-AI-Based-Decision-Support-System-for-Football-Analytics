# Kaggle player-scores: güncellik ve oyuncu eşleme denetimi

Denetim tarihi: 2026-10-24. Kaynak Kaggle sürümü: 679.

## Sonuç

Bu sürüm kimlik bağlantısı ve geçmiş piyasa değeri araştırması için kullanılabilir. Ekim 2026 güncel fiyat kaynağı olarak uygun değildir. Eski bir fiyatın hâlâ geçerli olması mümkündür; ancak bu arşiv bunu doğrulamaz.

- Kaggle yayın/metadata güncellemesi: 2026-09-05T09:16:22.72Z.
- İndirilen players.csv: 50,149 oyuncu; en büyük last_season: 2025.
- İndirilen player_valuations.csv: 656,301 kayıt; gerçek değer tarihleri 2000-01-20–2026-06-12.
- Her iki CSV'nin açılmış içeriği önceki R2 dağıtımıyla SHA-256 üzerinden birebir karşılaştırıldı. Sonuç: True.

[Kaggle veri seti](https://www.kaggle.com/datasets/davidcariboo/player-scores) · [Hazırlayıcının güncellemelerin durduğunu açıklayan duyurusu](https://github.com/dcaribou/transfermarkt-datasets/discussions/383)

## Bizim oyuncularla eşleşme

Paydalar farklıdır: bir oyuncu birden çok kulüp veya lig kaydına sahip olabilir. Geçici kimlikler ad/doğum yılı anahtarlarıdır; bağımsız doğrulanmış kişi kimlikleri değildir. Eksik doğum yılları birleştirilmez. Aksan silme veya yaklaşık ad eşlemesiyle otomatik bağlantı yapılmaz.

| Grup | Kayıt/anahtar | Tekil tam eşleşme | Oran | Eşleşmeyen | Belirsiz | Doğum yılı eksik |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2017/18–2024/25 geçici oyuncu anahtarları | 6653 | 5657 | %85.03 | 974 | 14 | 8 |
| 2024/25 lig profilleri | 2773 | 2364 | %85.25 | 395 | 6 | 8 |
| 2024/25 ≥600 dakika ve kalite koşullu lig profilleri | 1842 | 1602 | %86.97 | 235 | 4 | 1 |
| 2026/27 kulüp kayıtları | 2224 | 1789 | %80.44 | 427 | 6 | 2 |
| 2026/27 geçici oyuncu anahtarları | 2190 | 1761 | %80.41 | 422 | 5 | 2 |
| 2026/27 kulüp kaydı ≥600 dakika | 259 | 208 | %80.31 | 49 | 1 | 1 |
| 2026/27 en az bir kulüp kaydı ≥600 dakika olan anahtarlar | 259 | 208 | %80.31 | 49 | 1 | 1 |

2026/27 kaynak sürümü 8, güncelleme tarihi 2026-10-20T07:26:06.48Z. Tam CSV tek başına okundu; light dosyası ikinci bir veri grubu sayılmadı. 2224 kulüp kaydı, 2190 geçici anahtar ve birden çok kulüp kaydı bulunan 34 anahtar var. Kaynak dakika toplamı 681544; kulüp kayıtları bu denetimde birleştirilmedi, dakika eşiği kulüp kaydına uygulanır. Bu, eski lig bazlı profil eşiğiyle aynı analiz birimi değildir.

2026/27 anahtarlarının pozitif arşiv değeri durumları: `{'positive_archival_value': 1708, 'identity_unresolved': 429, 'no_past_valuation': 53}`. Bu fiyatların tarih aralığı: 2022-06-08–2026-06-11. Yaş dağılımı (24 Ekim'e göre gün): `{'0_to_90_days': 0, '91_to_180_days': 1549, '181_to_365_days': 59, 'over_365_days': 100}`. Güncelliği bu kaynakla doğrulanan fiyat sayısı: **0**.

## Uygulanan karar ve dosyalar

- `data/processed/current_player_identity_map.json`: 2026/27 kimlik bağlantıları, kaynak kulüp gözlemleri, tarihli arşiv değerleri. Her kayıtta current_value_verified=false; current_value_eur=null.
- `reports/current_market_refresh_queue.csv`: kaynak oyuncu bağlantılarıyla fiyat yenileme / kimlik inceleme kuyruğu. Belirsiz adaylar otomatik kabul edilmedi.
- `reports/kaggle_player_scores_audit.json`: paydalar, hash karşılaştırması, kapsam, yaş dağılımı ve kararlar.
- Tarihsel veri tabanı, tarihsel kadro havuzu ve deney yapılandırmaları değiştirilmedi; hash'leri denetim öncesi/sonrası aynı. Yerel sitedeki kadro hâlâ tarihsel prototiptir; güncel geçiş tamamlanmadı.

## Devam

1. Eşleşen oyuncu ID'leriyle güncel kaynakta son fiyatı ve kontrol tarihini doğrula; eşleşmeyen/belirsiz kimlikleri ayrı incele. Arşivin current_club alanını 2026/27 kulübü sayma.
2. Güncel sezonun ortak özelliklerine uygun model sürümü kur. Bu kaynak fiyat arşividir; 2026/27 istatistik setindeki eksik xG/pas/ilerletme özelliklerini tamamlamaz.
3. Güncel değer kapsamı ve kulüp üyelikleri denetlenince güncel kadro modunu bağla. Geçmiş veriyi eğitim ve zaman ayrımlı tez deneyleri için sakla.

Tekrar üretim (ağ gerekmez): `python scripts/audit_kaggle_market.py`. Canlı sürüm indirme/denetim adımı: `python scripts/fetch_kaggle_market_snapshot.py`; yeni sürüm eski çıktılara sessizce karıştırılmaz.
