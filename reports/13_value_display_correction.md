# Değer gösterimi düzeltmesi

24 Ekim 2026. Kullanıcı Arda Güler'deki yaklaşık 17 milyon EUR tahmininin düşüklüğünü bildirdi. Kaynak kaydında 5 Haziran 2026 için 90 milyon EUR olduğu, v1'in bunu özellik olarak kullanmadığı doğrulandı. [Model denetimi](12_value_model_diagnostic.md) aynı hedeflerde önceki fiyatı sabit tutma referansının daha düşük hatalı olduğunu gösterdi.

Gösterim düzeltmesi tüm güncel oyunculara uygulanır: güncelliği kontrol edilmiş kaynak > tarihli son kaynak kaydı > yalnız açıkça deneysel tahmin. İkinci türde tarih ve güncelliğin doğrulanmadığı uyarısı zorunludur. Orijinal model çıktısı ayrı ayrıntıda, orijinal checkpoint ve deney raporu dosyalarında korunur. Tahmin elle bir oyuncuya göre yükseltilmedi; modelin doğruluğu iyileşmiş sayılmadı.

Kod: `src/football_dss/value_display.py`. Tarihsel veri tabanı ve kadro havuzu değişmez. Keşifteki tüm profiller sayısal karşılığını korur. Son kaynak kaydını öne almak güncel Ekim fiyatı sağlamak anlamına gelmez.

Doğrulama: 4 yeni Python gösterim testi ve 22 web testi geçti. Tüm sezon dosya hash'leri, 22.785 profilin sayısal/tür bilgisi, Arda örneği, tüm tarihli kaynakların güncellik bayrağı ve CSV'de kaynak–deneysel tahmin ayrımı denetlendi. Checkpoint'ten 19 sayısal çıktı (kaynak kaydının altında ayrı duran deneysel sonuçlar dahil) aynı kaldı; 17.307 hedefin tarih/kimlik denetimi geçti. Model ağırlıkları ve tarihsel kadro havuzu değişmedi.

Güncel gösterim: 1.724 lig profilinde (1.708 geçici oyuncu) tarihli kaynak referansı, 486 profilde (482 geçici oyuncu) yalnız deneysel tahmin. Güncel kaynaktan kontrol edilmiş fiyat sayısı hâlâ 0.

Tarayıcıda Arda araması tek profil döndürdü. Ana değer 90 milyon EUR, kaynak tarihi 5 Haziran 2026 ve güncelliğin doğrulanmadığı uyarısı görüldü. “Deneysel model sonucunu incele” açıldığında 17,8 milyon EUR çıktısı, geniş aralığı ve girdi özeti ayrı gösterildi. [Ekran görüntüsü](13_arda_value_correction.png). Yalnız localhost güncellendi.
