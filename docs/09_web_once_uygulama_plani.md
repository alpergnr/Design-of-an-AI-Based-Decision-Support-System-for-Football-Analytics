# Önce web uygulaması için çalışma planı

Kullanıcının güncel önceliği: önce gerekli veri setlerini netleştirmek, ardından makine öğrenmesi ve matematiksel optimizasyon içeren web karar destek sistemini geliştirmek; tez metnini çalışan sistem ve gerçek sonuçlar üzerinden hazırlamak.

## Önerilen veri paketi

1. **Ana çok sezonlu performans verisi:** [FBref 2017–2024](https://www.kaggle.com/datasets/akshankrithick/fbref-2017-2024-for-europes-top-5-leagues) ve [Football Players Stats 2024–2025](https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2024-2025). Kullanıcı geçmiş sezonları ana kaynağa alma önerisini onayladı. Sekiz sezondaki 21.097 kulüp kaydı ortak yapıya dönüştürüldü; 20.575 lig-sezon profili üretildi. 2024/25 light sürümü ayrıca birleştirilmez.
2. **Maliyet ve pozisyon tamamlayıcısı:** [Football Data from Transfermarkt](https://www.kaggle.com/datasets/davidcariboo/player-scores). Önce `players` ve `player_valuations` tabloları incelenecek. Kimlik, ayrıntılı mevki ve karar tarihine uygun değer eşlemesi doğrulanacak. Tarihli piyasa değeri bütçe göstergesi olarak açık etiketlenecek; gerçek transfer bedeli veya maaş olarak sunulmayacak. Kaynak güncellemeleri durduğu için ilk uygulama tarihsel analiz modunda olacak.
İlk web ekranları hazırlanan çok sezonlu veriye bağlanacak. Oyuncu kimlikleri hâlen geçici ad/doğum yılı bağlantılarıdır; bağımsız doğrulama ve maliyet eşlemesi bekliyor. Maliyet kapsamı yeterli olmazsa bütçe açık senaryo maliyetiyle çalışacak. 2025/26 ve 2026/27 başlangıç için zorunlu değil. StatsBomb pilotu olay düzeyinde ek çalışma seçeneği olarak korunuyor. Güncel [veri sözleşmesi](10_ortak_veri_sozlesmesi.md) ve [kalite raporu](../reports/02_player_seasons_quality.md) uygulanır.

## Siteyi geliştirme sırası

24 Ekim güncellemesi: ilk kaynaklar arası tekil ad/doğum yılı bağlantısı, tarihli maliyet havuzu ve nominal bütçeli 11 modeli çalıştı. [Güncel maliyet/kadro sözleşmesi](12_maliyet_ve_kadro_sozlesmesi.md) ve [doğrulama kaydı](../reports/07_squad_validation.md) uygulanır. Yeni kadro ekranının görsel tarayıcı QA'sı adres doğrulama engeli nedeniyle bekliyor. Aşağıdaki genel yol haritasındaki ayrıntılı mevki/tahmin/robust genişletmelerin tamamlandığı varsayılmamalıdır.

| Adım | Üretilecek iş | Çıktı ve doğrulama |
| --- | --- | --- |
| 1 — tamamlandı | Sekiz sezonu ortak yapıya dönüştür | Kaynağa izlenebilir SQLite/JSON; aritmetik, hash ve tekrar üretim kontrolleri |
| 2 | Oyuncu kimlikleri ile tarihli maliyet/pozisyon eşlemesi | Eşleşme kapsamı, belirsiz adaylar ve kullanılabilir bütçe göstergesi |
| 3 — ilk sürüm tamamlandı | Çalışan ilk web arayüzü | Oyuncu listesi, arama/filtre, oyuncu detayı, sekiz sezon geçmişi, üç profil karşılaştırması ve CSV indirme gerçek veriye bağlandı; henüz hesaplanmayan çıktılar sonuç gibi gösterilmez |
| 4 | Profil ve benzerlik hesaplarını bağla | Kümeleme ve ilk k benzer oyuncu; ön işleme/özellik sürümü ve dakika bilgisi |
| 5 | Kadro optimizasyonunu bağla | Bütçe ve uygun mevki altında kadro; maliyet, puan ve çözücü durumu |
| 6 | Tarihsel veri doğrulanırsa deneyleri genişlet | Sezon ayrımlı değerlendirme ve basit referans karşılaştırmaları |
| 7 | Uçtan uca kontrol, dışa aktarma ve yayın | Tekrarlanabilir senaryo, kullanılabilir ekranlar ve uygun dağıtım |
| 8 | Çalışan sistemden tez metni ve sunum | Gerçek deney tabloları, yöntemler, sınırlılıklar ve kılavuza uygun belge |

Web önceliği, veri temizliği veya model doğrulamasının atlanması anlamına gelmez. İlk kullanılabilir ekranlar, analiz çekirdeği geliştirilirken gerçek veriye bağlanır. Tezin tam metni daha sonra hazırlanır; kaynak ve deney kayıtları geliştirme sırasında tutulur.

## Model ve karar bileşenleri

- **K-means:** doğrulanan özelliklerden istatistiksel oyuncu profilleri; küme sayısı ve kararlılık karşılaştırması.
- **En yakın komşu araması:** ölçeklenmiş özelliklerde Öklid uzaklığı veya kosinüs benzerliğiyle alternatif adaylar.
- **Sezonlar arası tahmin — veri doğrulanırsa ek:** belirli bir gelecek sezon metriği için basit referans/Ridge ve Random Forest karşılaştırması. Hedef, dönem ve değerlendirme oyuncu eşlemesi sonrasında tanımlanacak; başarı önceden varsayılmayacak.
- **İkili doğrusal optimizasyon:** bütçe ve slot kısıtlarını sağlayan kadro seçimi. Bu bileşen makine öğrenmesinden farklı bir matematiksel optimizasyon yöntemidir.

İlk sürümde LLM sohbet arayüzü zorunlu değil. Oyuncu seçiminin gerekçesi hesaplanmış metrik ve kısıtlardan üretilecek.

## İlk ekranlar

Oyuncu keşfi, oyuncu profili/karşılaştırma, benzer adaylar, bütçeli kadro oluşturma ve senaryo sonucu. Veri sezonu, kaynak tarihi ve maliyet türü görünür olacak. Başlangıçtaki kaba Pos alanı doğrudan CB/FB ayrımına çevrilmeyecek; uygun ek kaynak doğrulanana kadar kaba mevki kısıtları kullanılacak.

## Tez referansı

Kullanıcının gönderdiği DD-050 YTÜ Matematik Mühendisliği hazırlama esasları okundu. Belge bir yazım kılavuzu olarak kullanılacak; çalışma sırası kullanıcının web önceliği talebine göre belirlendi. Temel biçim ve bölüm notları [tez format notlarında](../thesis/format_notes.md) kayıtlıdır.
