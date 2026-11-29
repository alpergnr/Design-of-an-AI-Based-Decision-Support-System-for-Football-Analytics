# Güncel veri kaynakları denetimi — 24 Ekim 2026

Kullanıcı uygulamada güncel oyuncu/istatistik/piyasa değeri istiyor. Önceki 2024/25 ve 1 Temmuz 2025 senaryosu asistanın tarihsel deney tercihiydi; güncel uygulama gereksinimini karşılamıyor. Mevcut site bu denetimle güncel veriye geçmiş sayılmaz.

## Doğrudan doğrulanan veriler

1. [Football Players Stats 2026–2027](https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2026-2027): Kaggle metadata API HTTP 200, sürüm **8**, son güncelleme **20 Ekim 2026 07:26 UTC**. Sürüm arşivi indirildi. İki CSV aynı 2.224 kaydı içeriyor; tam dosya 102, light dosya 53 sütun. Birlikte eklenerek oyuncu sayısı ikiye katlanmaz. Dosya yayın tarihi her satırın son maç tarihi olarak yorumlanmaz.
2. Önceden indirilen Transfermarkt arşivinin 656.301 değer kaydında gerçek maksimum tarih **12 Haziran 2026**. Hazırlayıcı güncellemeleri durdurduğunu bildiriyor: [kaynak depo](https://github.com/dcaribou/transfermarkt-datasets). Dosyayı 24 Ekim'de indirmek içerikteki değerleri Ekim değerleri yapmaz. Sadece karar tarihini değiştirmek güncelleme değildir.
3. Belgelenmiş [ücretsiz örnek API](https://transfermarkt-api.fly.dev/docs) üzerinde, yerel kaynakta doğrulanan kimlikleriyle Erling Haaland, Lamine Yamal ve Mohamed Salah için üç küçük, oran sınırına uyan istek yapıldı. Üçü de HTTP **503** döndü. Güncel değer alınamadı; hizmetin bütün oyuncuları güncel sağlayabildiği doğrulanmadı. Kamuya açık deneme hizmeti toplu üretim kaynağı olarak kabul edilmedi.
4. [CIES Football Observatory](https://football-observatory.com/IMG/sites/values/) açık sayfası **21 Ekim 2026** güncellemesi gösteriyor. Açık kapsam, 70 ligde kulüp başına en yüksek tahmini değer; kiralıklar hariç. Tam oyuncu evreninin indirilebilir ücretsiz veri seti değildir. CIES transfer değeri tahmini ile Transfermarkt piyasa değeri aynı ölçüm gibi birleştirilmez.

Makinece okunur metadata, dosya hash'leri ve istek sonuçları: `reports/current_sources_review.json`. Ham yanıtlar `data/raw/current_source_probe/2026_10_24/`, sezon arşivi `data/raw/kaggle/football-players-stats-2026-2027/v8/dataset.zip` içindedir.

## Model uyumluluğu

Güncel CSV'de gol, asist, dakika, şut, isabetli şut, kazanılan müdahale, pas arası ve kaleci özetleri bulunuyor. Mevcut dokuz özellikli profil modeli ile referans kadro puanının istediği xG/npxG, ilerletici pas/taşıma, kilit pas, pas denemesi/isabeti ve toplam müdahale alanları bulunmuyor. `TklW` kazanılan müdahaledir; toplam müdahale `Tkl` yerine sessizce geçirilmez.

Bu nedenle güncel CSV'yi eski modele doğrudan bağlamak veya eksik gelişmiş alanları sıfır yapmak uygun değildir. Güncel ve geçmiş veride gerçekten ortak özelliklerden yeni bir sürüm kurulmalı ya da gelişmiş güncel özellikleri sağlayan farklı bir istatistik kaynağı doğrulanmalıdır. Sezon devam ettiği için dakika eşikleri ve örneklem boyutu ayrıca incelenmelidir. Mevcut tarihsel modelin değerlendirmesi yeni güncel modelin doğruluğu olarak sunulmaz.

## Sonuç

Güncel sezon istatistik seti bulundu ve indirildi. Tüm hedef oyuncular için Ekim 2026 güncelliği doğrulanmış, kullanılabilir ücretsiz tek bir piyasa değeri tablosu bu incelemede elde edilemedi. Mevcut arşiv ve erişilemeyen örnek API bu ihtiyacı tamamlamıyor. Kapsamlı güncel değer erişimi doğrulanmadan mevcut kadro ekranı “güncel” olarak yeniden etiketlenmeyecek.
