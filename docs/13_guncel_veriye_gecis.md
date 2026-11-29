# Güncel uygulama gereksinimi

24 Ekim 2026 kullanıcı düzeltmesi: **Uygulama güncel oyuncular, güncel sezon istatistikleri ve güncel piyasa değerleriyle çalışmalıdır.** Geçmiş yıllar, model eğitimi ve tez deneyleri için korunur. 2025 tarihli kadro senaryosu güncel uygulamanın yerine geçmez.

Şu an sitedeki kadro ekranı hâlâ 2024/25 tarihsel senaryosudur. Güncel geçişin tamamlandığı söylenmemelidir. Araştırma sonucu ve erişim sınırlılıkları [güncel kaynak raporunda](../reports/08_current_sources_review.md) kayıtlıdır.

**Son uygulama:** keşif 10 sezon ve 25.558 profille çalışıyor. Güncel 2.210 profil / 2.190 geçici oyuncuda mevkiye özel v2 öngörüsü var. Kaynak fiyatı varsa kendi tarihiyle önde kalır; öngörü ayrı görünür. Yeni 90 günlük deneyde aynı 4.335 fiyat gözleminde MAE 1,794 milyon EUR; fiyatı sabit tutma 1,983 milyon EUR. Güncel kaynak kontrolü yapılmış fiyat sayısı hâlâ 0. [V2 protokolü](15_mevkiye_gore_deger_modeli_v2.md), [deney](../reports/14_role_value_experiment.md) ve [5. hafta raporu](../reports/5_hafta_ilerleme_raporu.docx) hazır. Güncel tarz/benzerlik ve kadro bağlantısı ayrıca tamamlanacak.

## Doğrulanan başlangıç

- 2026/27 Kaggle sürüm 8, 20 Ekim 2026 güncellemesi, 2.224 kayıt indirildi ve sütunları incelendi.
- Mevcut piyasa değeri arşivi 12 Haziran 2026'da bitiyor. Bu kaynak Ekim 2026 verisi olarak kullanılamaz.
- Üç oyuncu için ücretsiz örnek piyasa değeri API'si 503 verdi; toplu güncel kaynak olarak doğrulanmadı.
- CIES açık sayfası 21 Ekim tarihli ancak kulüp başına en yüksek tahmini değerle sınırlı. Tam havuzun yerine geçmez; değer tanımı da farklıdır.
- Kullanıcının önerdiği `davidcariboo/player-scores` Kaggle v679 doğrudan indirildi. 50.149 oyuncu ve 656.301 değer kaydı var; iki CSV önceki R2 arşiviyle içerik olarak birebir aynı. Kaggle'ın 5 Eylül güncelleme tarihi fiyatların tarihi değil; son fiyat 12 Haziran.
- 2026/27 için 2.224 kulüp kaydı / 2.190 geçici oyuncu anahtarı ayrı sayıldı. Anahtarların 1.761'i (%80,41) tekil tam ad/doğum yılıyla eşleşti; 422 eşleşmeyen, 5 belirsiz, 2 eksik doğum yılı var. 1.708 pozitif tarihli arşiv fiyatının hiçbiri bu kaynakla Ekim için doğrulanmış sayılmadı.
- `data/processed/current_player_identity_map.json` ve `reports/current_market_refresh_queue.csv` hazır; arşiv değerleri ile güncel değer alanları ayrı. [Doğrudan Kaggle denetimi](../reports/09_kaggle_player_scores_audit.md) tekrar üretilebilir. Güncel kadro henüz hazır değil.

## Uygulama sırası

1. Güncel değer kaynağının erişimini, değer tarihini, kapsamını ve kullanımını küçük gerçek örneklerle doğrula. Güncel oyuncu/kulüp üyeliğini de denetle; 2024/25 kulübünü bugünkü kulüp diye gösterme.
2. 2026/27 istatistiklerini ayrı, kaynak tarihini koruyan tabloya dönüştür. Süren sezonda dakika kapsamını ölç.
3. Geçmiş/güncel gerçekten ortak özelliklerle model sürümü ve puan kurallarını yeniden tanımla. Eksik xG/pas özelliklerini sıfır doldurma; Tkl/TklW gibi farklı tanımları eşdeğer sayma.
4. Güncel kimlik, istatistik ve değerleri birleştir; son değer tarihini ve kapsamdaki/kapsamdışı oyuncu sayılarını kaydet. Her oyuncunun değeri günlük değişmek zorunda değildir; son kaynak değeri ile alınma tarihi ayrı saklanır.
5. Güncel kadro modunu bu denetimler geçince varsayılan yap. Tarihsel senaryoları tez deneyleri için ayrıca koru. “Güncel” etiketi kaynakların gerçek son gözlem tarihine dayanmalı.

Mevcut yerel çalışma tercihi sürer. Kullanıcı ayrıca istemedikçe çevrimiçi yayın, ücretli hizmet satın alma, yeni hesap veya düzenli otomasyon başlatılmaz.
