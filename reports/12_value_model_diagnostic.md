# Arda Güler bildirimi: değer modelinin denetimi

24 Ekim 2026. Önceki v1 çıktıları korunarak denetlendi; tek bir oyuncunun tahmini elle yükseltilmedi.

Arda'nın eski model tahmini 17,810,000 EUR, aralığı 3,966,050–80,009,704 EUR. Aynı kayıtta kaynak değeri 90,000,000 EUR ve tarihi 2026-06-05. Bu kaynak kaydının Ekim için güncelliği doğrulanmadı.

Girdiler: 21 yaş (sezon başlangıç yılı − doğum yılı), MF, La Liga, 499 dakika / 9 maç, 2 gol, 2 asist, 13 şut, 6 kazanılan müdahale, 1 top kesme. Oranlar 450 dakikalık eğitim mevki ortalamasına yaklaştırılıp eğitimdeki medyan/kırpma işlemlerinden geçiyor. İlk model fiyat geçmişi, sözleşme, kulüp ve uzun dönem gelişimi kullanmıyor. Bu bilgi eksikliği ve dönem değişimi nedeniyle oyuncu bazında yüksek sapma üretebiliyor; bu liste özelliklerin nedensel veya tek tek katkı açıklaması değildir.

## Daha güçlü basit referans

2024/25'in 2130 değerlendirme hedefinden sezon başlamadan önce uygun tarihli fiyatı olan 2046 hedefte iki yöntem aynı alt kümede karşılaştırıldı. Referans: 1 Temmuz 2024 veya öncesindeki en son, en fazla 180 günlük fiyat. Gelecek fiyat kullanılmadı.

| Yöntem | Aynı alt kümede EUR MAE |
| --- | ---: |
| Dondurulmuş v1 | 7196458 |
| Önceki fiyatı sabit tut | 4759555 |

Bu yeni denetim önceki mevki/lig medyanı referansından farklıdır. Sonuç aynı hedefler üzerinde değerlendirilir; referansın fiyatı olmayan oyuncular bu karşılaştırmanın dışında kalır. Yeni ölçümle aynı son değerlendirmeye tekrar bakıldığı için burası geliştirme sonrası denetimdir; yeni modelin bağımsız son testi sayılmaz.

## Düzeltme

Güncel sezonda güncelliği kontrol edilmiş kaynak varsa o gösterilir. Yoksa bilinen tarihli kaynak kaydı ana değer olur ve güncel olmadığı açıkça belirtilir. Deneysel model sonucu ayrı ayrıntıda korunur. Kaynak kaydı hiç olmayan oyuncuda yalnız deneysel tahmin gösterilir. Tüm keşif profilleri sayısal karşılığını korur; tarihsel kadro havuzu ve model ağırlıkları değişmedi.

Modelin güncel fiyat tahmin doğruluğu düzeltilmiş veya kanıtlanmış sayılmaz. Sonraki değer modeli, karar tarihinden önceki fiyatı ve çok sezonlu geçmişi kullanmalı; aynı dönem/aynı oyuncu alt kümesinde fiyatı sabit tutma referansını geçmesi ölçülmeli. Tek Arda örneğine uyarlama veya hedef tarihteki fiyatın girdiye sızması yapılmamalı.

Tekrar üretim: `.\.venv-models\Scripts\python.exe scripts/audit_value_model.py`.
