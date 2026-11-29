# Güncel keşif ve oyuncu değerleri doğrulaması

24 Ekim 2026. Yalnız localhost; çevrimiçi yayın veya kaynak gönderimi yapılmadı.

- 2026/27 v8: 2.224 kulüp kaydı, 2.210 lig profili, 2.190 geçici oyuncu anahtarı. 681.544 kaynak dakikası korunuyor. Eksik xG/ilerletici pas/tackles gibi alanlar NULL kaldı; TklW yalnız kazanılan müdahaledir.
- Geçmiş dahil 22.785 web profilinin her birinde pozitif sayısal değer ve kaynak/model türü var. Bu sayı oyuncu sayısı değildir. Güncel 2.210 profilin tamamı model tahmini; güncel kaynaktan kontrol edilmiş fiyat sayısı 0.
- Sabit değer modeli: 13.013 eğitim, 2.164 aralık kalibrasyonu, 2.130 son değerlendirme. EUR MAE 7.020.817; mevki/lig medyanı 9.617.019. Medyan mutlak yüzde hata %52,9. Geçmiş aralık kapsamı %88,6; düşük dakikalılarda %80,9. Güncel doğruluk veya %90 kapsama garantisi yok.
- Üretim ve değerlendirme modelleri ayrı checkpoint'lerde. 17.307 hedefin kimlik/tekillik/gelecek olmayan tarih ve en fazla 180 günlük değer yaşı denetlendi. 19 checkpoint–web vektörü (eksik doğum yılı kayıtları dahil) aynı değerleri verdi.
- `scripts/verify_market_values.py --rebuild` veri + iki model + web aktarımını yeniden üretti: aynı dosya hash'leri, aynı model ID, aynı metrikler. Önceden dondurulmuş tarihsel veri tabanı, kadro havuzu ve yapılandırmalar değişmedi.
- 52 Python testi geçti. İlk sandbox denemesinde beş eski geçici dizin/SQLite testi Windows dosya iznine takıldı; aynı takım izinli çalıştırmada tamamen geçti. Yeni değer testlerinde kimlik birleştirme, eksik veri, kalibrasyon sırası, tarih/gelecek fiyat ve güncel kaynak kontrol süresi denetlendi.
- 21 Node/web testi geçti: tüm sezon dosya hash'leri, fiyatların per-90 yapılmaması, değer türü/aralık, CSV provenance ve eski model uyumluluğu dahil.
- Canlı tarayıcıda 2026/27 varsayılanı, 2.210 sonuç, değer sütunu, oyuncu ayrıntısı, model etiketi ve aralığı ile son arşiv fiyatının ayrı tarihi görüldü. Lamine Yamal ayrıntısında 168,3 milyon EUR model tahmini ile 5 Haziran tarihli 200 milyon EUR arşiv değeri ayrı gösterildi. Bu örneğin aralığı geniştir; kaynak değeri iddiası değildir. Karşılaştırma ekranında da tür/aralık korundu.
- Dar görünümde değer sütunu erişilebilir olacak şekilde yaş/asist kolonları küçültüldü/gizlendi; tüm metrikler ayrıntıda durur. Görülen 695px görünüm kaydedildi; ayrı 375px emülasyon testi yapılmadı.

Ekran görüntüsü: [Oyuncu değer paneli](11_current_value_profile.png). Makine denetimi: `reports/market_value_validation.json`.

Bekleyen işler: kapsamlı güncel kaynak fiyatı/kulüp üyeliği kontrolü; güncel ortak özellikli tarz/benzerlik modeli; tahmini fiyatları kaynak fiyatlarından ayrı senaryolarda kullanacak güncel bütçeli kadro ve duyarlılık deneyleri. Tarihsel kadro ekranı henüz güncel mod değildir.
