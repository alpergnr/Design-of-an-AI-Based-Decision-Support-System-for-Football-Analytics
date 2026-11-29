# Piyasa değeri modeli: zaman ayrımlı ilk deney

Model: `value-v1-ce3c1a3e6d420fbc`. Hazırlama tarihi: 2026-10-24.

Eğitim 13013, kalibrasyon 2164, son değerlendirme 2130 oyuncu-sezon hedefi. Tekrar eden oyuncular farklı yıllarda bulunabilir. Fiyatlar kaynakta son tarih 12 Haziran 2026 olan arşivden gelir; bu model Ekim fiyatını doğrulamaz.

| Son değerlendirme 2024/25 | Değer modeli | Mevki/lig medyanı |
| --- | ---: | ---: |
| EUR MAE | 7020817 | 9617019 |
| log(1+EUR) MAE | 0.7342 | 1.0730 |
| Medyan mutlak yüzde hata | %52.9 | %72.7 |
| EUR R² | 0.4181 | -0.0600 |

Hedef %90 aralığın son değerlendirme kapsamı %88.6; medyan genişliği 16982384 EUR. Bu güncel sezon için kapsama garantisi değildir. Fiyat/performans dönemi ve tekrarlayan oyuncular nedeniyle bağımsız/değiştirilebilir örnekler varsayılmadı.

Üretim ayrı yeniden eğitim: 15177 hedef; kalibrasyon 2130 hedef. Güncel 2210 lig profili / 2190 geçici oyuncu için pozitif sayısal karşılık var. Türler: `{'model_estimate': 2190}`. Kaynak değeri dosyası boşsa tüm güncel karşılıklar model tahminidir; Haziran fiyatı güncel diye gösterilmez.

Düşük dakika, eksik doğum yılı ve kaynak kalite işaretleri saklanır. Güncel erken sezon başarısı gözlenmiş gerçek güncel fiyatlarla henüz ölçülmedi. Kalibrasyon aralığı geniş olabilir. Bu tahminler transfer bedeli, kaynak teklifi veya garanti fiyat değildir.

Eski sezonlarda uygun arşiv değeri gösterilir; yoksa üretim modelinin geriye dönük tahminidir. Bu tahminler zaman ayrımlı deney sonucu olarak değerlendirilmez ve dondurulmuş tarihsel bütçeli kadro havuzunu değiştirmez.

[Sözleşme](../docs/14_oyuncu_degeri_sozlesmesi.md). Tekrar çalıştırma: `.\.venv-models\Scripts\python.exe scripts/train_market_values.py`.
