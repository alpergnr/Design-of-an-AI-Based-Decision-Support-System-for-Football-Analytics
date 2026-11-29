# 2. Yol haritası

**Öncelik güncellemesi:** kullanıcı önce web karar destek sistemini geliştirmek, tam tez metnini ardından hazırlamak istiyor. Güncel iş sırası [web öncelikli plan](09_web_once_uygulama_plani.md) içindedir. Aşağıdaki 12 haftalık çerçeve başlangıç tahminidir; web ekranları veri/model geliştirmesiyle birlikte daha erken üretilecek. Kaynak ve deney kayıtları süreç boyunca korunacak.

Geçici kapasite varsayımı: **12 hafta, haftada yaklaşık 8–12 saat**. Bu bir çalışma tahminidir; kişisel deneyim ve veri sorunları süreyi değiştirebilir. Kesin tarihler teslim tarihi öğrenildikten sonra atanacak. Haftalar bugünden başlayan taahhüt edilmiş takvim değildir.

| Hafta | İş | Somut çıktı | Geçiş ölçütü |
| --- | --- | --- | --- |
| 1 | Kapsam, başlangıç literatürü, veri fizibilitesi | Kapsam belgesi, kaynak notları, ilk veri raporu | Kaynağa erişim ve sezon kapsamı ölçüldü; temel sorular yazılı |
| 2 | Ham veri, olay/kadro şemaları, süre hesabı | Oyuncu-maç tablosunun iki maçlık örneği | Süreler elle kontrol edildi, kimlikler tutarlı |
| 3 | Tüm kapsamın işlenmesi, veri kalite raporu | Tekrar üretilebilir veri hattı ve özellik tablosu | Eksikler, per-90 tanımları, dakika eşiği ve zaman bölmesi kayıtlı |
| 4 | Referans puan ve benzerlik | Sıralama/benzerlik raporu | Sonuçlar aynı aday havuzunda tekrar üretilebiliyor |
| 5 | Profil kümelemesi ve kararlılık | Küme profilleri ve deney tablosu | Küme sayısı yalnız geliştirme verisinde seçildi |
| 6 | Slotlu kadro optimizasyonu | Çalışan çözücü ve örnek senaryolar | Kısıtlar doğrulandı, küçük problemde optimum kontrol edildi |
| 7 | Referans karşılaştırması ve duyarlılık | Bütçe-puan eğrileri ve senaryo kayıtları | Başarı/başarısızlık aynı koşullarda raporlanıyor |
| 8 | Web veri bağlantısı, liste ve oyuncu sayfası | İşlenmiş veriyle çalışan ilk ekranlar | Filtre, karşılaştırma ve veri kapsamı görünür |
| 9 | Senaryo ve kadro ekranı | Uçtan uca karar destek demosu | Gerçek hesaplama, uygunluk kontrolü ve CSV çıktısı bağlı |
| 10 | Açıklama katmanı; gerekirse LLM denemesi | Hesaplanan değerlere bağlı açıklamalar | Sayısal tutarlılık kontrolü; API yoksa şablon açıklama yeterli |
| 11 | Son deneyler, sonuç ve tartışma yazımı | Tez taslağı ve dondurulmuş deney kayıtları | Tablolar gerçek çıktıdan üretildi; katkı/sınırlılıklar yazıldı |
| 12 | Danışman düzeltmeleri, şablon ve sunum | Teslim paketi, demo ve yeniden çalıştırma yönergesi | Biçim ve kaynaklar kontrol edildi; temiz çalıştırma yapıldı |

## Her hafta birlikte yapılacaklar

- Çalıştırılabilir küçük bir çıktı üret; verisini ve ayarlarını kaydet.
- Çıktıyı yorumla ve tezde ilgili bölüme kısa bir not ekle.
- Açık kararı `docs/07_karar_gunlugu.md`, ilerlemeyi `TASKS.md` içine işle.
- Danışmanın geri bildirimini bir sonraki iş seçimine yansıt.

Giriş, problem tanımı ve literatür ilk haftadan itibaren yazılır. Sonuç bölümü deneyden önce doldurulmaz.

## İlk üç oturum

| Oturum | İş | Beklenen kontrol |
| --- | --- | --- |
| 1 — bu başlangıç | Plan ve örnek veri indirme | Dosyalar, kaynak sürümü ve kapsam raporu |
| 2 | İki maçın olay/kadro yapısını inceleme, süre hesabı | İlk 11 ve değişiklik örneklerinde elle doğrulama |
| 3 | Oyuncu-maç özellikleri ve sezon işleme | Aynı betiklerle üretilen kalite raporu |

## Süre kısa çıkarsa

6–8 haftalık takvimde tek lig/sezon, benzerlik, tek kümeleme referansı, 11 kişilik slot modeli ve dört temel ekran korunur. GMM, LLM, kullanıcı hesapları ve ayrı sunucu mimarisi ertelenir. Tezin karşılaştırmalı deney ve sınırlılık bölümleri korunur. 12 haftadan fazla süre varsa, ancak çekirdek tamamlandıktan sonra ikinci sezon/lig veya uzman değerlendirmesi eklenir.

## Erken kontrol edilecek riskler

| Risk | Erken işaret | Yapılacak iş |
| --- | --- | --- |
| Lig verisi kısmi | Takımların maç sayıları dengesiz | Tek takım verisini tam lig gibi kullanma; kapsamı değiştir veya sınırla |
| Maliyet yok | Ücret/bedel alanı bulunamıyor | Ayrı kaynak araştır; yetişmezse açıkça etiketli maliyet senaryosu kullan |
| Gelecek dönem örneği az | Test aralığında dakika yetersiz | İddiaları betimsel değerlendirmeyle sınırla; tahmin modülünü ekleme |
| Kütüphane kurulumu sorunlu | Python sürümü/çözücü uyumsuzluğu | Küçük bağımlılık setiyle başla; çalışan sürümleri kilitle |
| Web dağıtımı karmaşık | Python hesabı tarayıcı/hosting ortamında çalışmıyor | Ön hesaplama + basit yerel servis veya sınırlı tarayıcı modeli seç |
| LLM doğrulanamayan sayı üretiyor | Metin hesap çıktısından farklı | Şablon açıklamaya dön; sayıları hesap katmanından al |

Bu planın önceliği bitirilebilir, doğrulanabilir bir tez ve çalışan gösterimdir.
