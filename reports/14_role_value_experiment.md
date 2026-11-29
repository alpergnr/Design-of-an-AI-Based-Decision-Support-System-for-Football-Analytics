# Mevkiye göre 90 günlük değer modeli

Model: `role-value-v2-33968ec0a7f7f64e`. Hazırlama: 2026-10-24.

Dört mevki ayrı özellikler ve ayrı aday seçimiyle çalıştırıldı. Defansta gol/asist/şut kullanılmadı. Fiyat karar tarihinden önceki kayıttır; önceki iki erişilebilir sezon, yaş/lig/kullanım ve eski fiyat değişimi eklenir. Güncel birkaç haftalık istatistik tamamlanmış sezon girdisi olarak kullanılmadı.

Hedefte karar tarihinden sonra yeni bir fiyat gözlemi şarttır. Kaydı olmayan dönemlerde fiyat değişmemiş varsayılmadı. Aynı oyuncular yıllar arasında tekrarlanabilir. Sezonların izleyen 1 Temmuz'da erişilebilir olduğu retrospektif varsayımdır; kaynak eski yayın sürümleriyle kanıtlanmış gerçek zamanlı bir kayıt değildir.

| Aşama | Fiyat gözlemi | Önceki fiyatı olan |
| --- | ---: | ---: |
| training | 32945 | 32816 |
| selection | 4319 | 4314 |
| calibration | 8379 | 8376 |
| evaluation | 4343 | 4335 |

## Yeni son değerlendirme

2025 Ekim, 2026 Ocak ve 2026 Nisan hedefleri aday seçimi ve ön işleme uydurmada kullanılmadı. İlk v1'in yıllık sezon sonu deneyiyle farklı hedef/dönem olduğu için v1 MAE ile doğrudan iyileşme yüzdesi hesaplanmaz.

| Mevki | Seçilen değişim modeli | Son test n | Model MAE EUR | Fiyatı sabit tut MAE EUR | Aralık kapsamı |
| --- | --- | ---: | ---: | ---: | ---: |
| GK | hgb_role | 312 | 949751 | 1114343 | %90.1 |
| DF | hgb_role | 1540 | 1486387 | 1639075 | %84.7 |
| MF | hgb_price | 1376 | 1919106 | 2177380 | %85.8 |
| FW | ridge_role | 1107 | 2303624 | 2465086 | %84.5 |

Aynı 4335 gözlemde toplam MAE: model 1793809 EUR; fiyatı sabit tutma 1983108 EUR. Bu yalnız kaynağın yeni bir fiyat kaydettiği örneklerin sonucudur; güncel 24 Ekim fiyat doğruluğu değildir.

Seçimde fiyatı sabit tutma en iyi çıkarsa o mevki için referans korunur. Son testte referansı geçmeyen model son teste bakılarak başka adayla değiştirilmedi; JSON'daki mevki bazlı bayrak sonucu gösterir. Oyuncu bazlı 200 bootstrap, MAE farkının aralığını raporlar; tarih/rejim belirsizliğini kapsadığı iddia edilmez.

2025/26 kaynağı: v36, 2839 kulüp kaydı / 2773 lig profili. Kaynak güncellemesi 1 Haziran 2026; her oyuncunun sezonun tüm maçlarını kapsadığı varsayılmaz. Güncel 2190 geçici oyuncunun 2210 profilinde v2 tahmini veya referansı hazırdır. Eksik geçmiş: 463; başlangıç fiyatı yok: 582.

## Sınırlılıklar ve kapsam

Defans yalnız GK/DF/MF/FW ayrımındadır; stoper/bek etiketleri yoktur. Yeni kaynakta yaratıcı pas ve bazı savunma alanları eksiktir; eski sezondan gelenler tarihiyle kullanılır ve eksikler işaretlenir. Sözleşme, hava mücadelesi ve blok verisi icat edilmedi. Fiyatı bulunmayan oyuncu için mevki bazında ayrı düzey modeli kullanılır; kaynağı olmayan gerçek oyuncular üzerindeki hata doğrudan ölçülememiştir. Fiyat kapalı gölge değerlendirme sonuçları JSON'dadır.

Tarihli kaynak kaydı ekranda önceliğini korur. Hiçbir tahmin güncel kaynak fiyatı olarak doğrulanmış değildir. Kaynak fiyatı kontrolü ve güncel bütçeli kadro ayrı işlerdir.

[Protokol](../docs/15_mevkiye_gore_deger_modeli_v2.md). Yeniden üretim: `.\.venv-models\Scripts\python.exe scripts/train_role_values.py`.
