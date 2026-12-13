# Buradan başla

> **Not (Aralık 2026):** Bu dosya Ekim 2026 durumunu anlatır. Güncel durum, çalıştırma ve tez üretimi için [README.md](README.md) dosyasına bak.

## Güncel durum ve sonraki adım

**Tamamlanan aşama:** veri hattı ve yerel keşif/karşılaştırma arayüzü 10 sezon ve 25.558 profille hazır. Dört mevki için v2 değer modelleri geçmiş fiyat ve iki erişilebilir önceki sezonla, 90 günlük hedefte ölçüldü. Yeni son dönemde aynı 4.335 gözlemde MAE 1,794 milyon EUR; fiyatı sabit tutma 1,983 milyon EUR. 65 Python / 23 web testi ve tekrar üretim kontrolleri geçti.

**Rapor hazır:** [5. hafta Word raporu](reports/5_hafta_ilerleme_raporu.docx), [deney sonuçları](reports/14_role_value_experiment.md), [v2 protokolü](docs/15_mevkiye_gore_deger_modeli_v2.md). Word raporunun dört sayfası görsel denetlendi. Tamamlanan işler ile veri erişimi ve güncel kadro gibi açık işler ayrı yazıldı.

**Gösterim:** kaynak kaydı varsa tarih ve güncellik uyarısıyla öndedir. V2 öngörüsü ayrı ayrıntıda; kaydı olmayanlarda açık deneysel etikettedir. Güncel kaynaktan kontrol edilmiş fiyat hâlâ yoktur. Eksik ayrıntılı mevki/sözleşme ve savunma/yaratıcılık alanları ile güncel tarz/benzerlik ve kadro bağlantısı sonraki işlerdir. Aşağıdaki eski prototip notları tarihsel kayıttır.

**Çalışma ortamı:** kullanıcının güncel tercihi yalnız localhost. Uygulama `http://127.0.0.1:4173/` üzerinde çalıştırılır; kullanıcı ayrıca istemedikçe çevrimiçi yayın veya güncelleme yapılmaz.

**Kaggle player-scores denetimi:** son sürüm v679 doğrudan indirildi; fiyatlar 12 Haziran 2026'da bitiyor. 2026/27 dosyasındaki 2.190 geçici kimliğin 1.761'i (%80,41) eşleşti. [Ayrıntılı rapor](reports/09_kaggle_player_scores_audit.md), [güncel fiyat kontrol kuyruğu](reports/current_market_refresh_queue.csv) ve `data/processed/current_player_identity_map.json` hazır. Bu kaynak geçmiş değerler ve kimlikler için kullanılacak; güncel fiyat kaynağı ayrıca doğrulanacak.

Kullanıcının onayladığı çok sezonlu ana rota kuruldu: **2017/18–2024/25**, 21.097 kaynak kulüp-sezon kaydı ve 20.575 lig bazlı oyuncu-sezon profili. Veri hazırlama ve kaynak toplamlarının korunması doğrulandı; 22 test geçti. [Kalite raporu](reports/02_player_seasons_quality.md) ayrıntıları gösterir.

**İlk web sürümü hazır:** oyuncu listesi, isim/kulüp/lig/mevki/dakika filtreleri, sekiz sezonun geçmiş grafiği, üç profil karşılaştırması ve CSV indirme çalışıyor. [Çalıştırma talimatları](apps/web/saha-analitik/README.md) ve [doğrulama raporu](reports/03_web_validation.md) kaydedildi. Sekiz web testi geçti. Model puanları, benzerlik sonuçları ve maliyetler sonraki aşamalarda bağlanacak. Oyuncu kimlikleri doğrulanmayı bekleyen geçici ad/doğum yılı eşlemeleridir.

**İlk model adımı tamamlandı:** dokuz ortak özellikte, üç mevki ailesi için 18 K-means/GMM adayı karşılaştırıldı. 13.762 profil kapsama alındı; ön işleme yalnız geçmiş eğitim sezonlarına uyduruldu. Sonuçlar ve benzer oyuncular localhost arayüzüne bağlandı. [Deney raporu](reports/04_profile_experiment.md) ve [tez katkısı planı](docs/11_tez_katkisi_ve_deney_protokolu.md) kaydedildi.

**24 Ekim 2026 güncellemesi:** tekil ad/doğum yılıyla kaynaklar arası bağlantı ve tarihli piyasa değeri eşlemesi yapıldı. 1.517 tekil oyuncunun 1.531 lig profiliyle ilk nominal bütçeli 11 modeli, üç bütçe deneyi ve yerel kadro ekranı hazırlandı. [Kadro sözleşmesi](docs/12_maliyet_ve_kadro_sozlesmesi.md) ve [doğrulama raporu](reports/07_squad_validation.md) ayrıntıları içerir. Bunlar uzman doğrulamalı kimlikler veya gerçek transfer bedelleri değildir.

**Sıradaki adım:** güncel kimlik haritasındaki oyuncu ID'leriyle son piyasa değerlerini doğrulayabilecek kaynağı bulmak, belirsiz kimlikleri incelemek ve 2026/27 ortak özellikli modeli hazırlamak. Güncel havuz hazır olunca kadro ekranına bağlanacak. Tarihsel modelin duyarlılık/robust deneyleri ve görsel kontrolü ayrıca takip ediliyor.

İlk özel yayın: [Saha — Futbol Analitiği](https://saha-futbol-analitigi.spiffycrow8.chatgpt.site). Site sahibi olan ChatGPT hesabıyla oturum açılır. Yayın doğrulandı; giriş sonrası üretim arayüzü ayrıca test edilmedi.

Aşağıdaki ilk plan ve alternatif StatsBomb yolu bu güncelleme ışığında okunmalıdır. Ana verinin güncel sözleşmesi [buradadır](docs/10_ortak_veri_sozlesmesi.md).

**Güncel çalışma sırası:** veri setlerini netleştir → web karar destek sistemini geliştir → deney sonuçlarından tez metnini hazırla. Kullanıcının gönderdiği YTÜ Matematik Mühendisliği DD-050 kılavuzu okundu. Güncel sıra ve veri paketi [web öncelikli planda](docs/09_web_once_uygulama_plani.md), biçim notları [tez format dosyasında](thesis/format_notes.md). Aşağıdaki ilk çalışma düzeni bu güncelleme ışığında uygulanacak.

## İlk karar

Hocaya ilettiğin kapsamı koruyacağız. Tezin ana katkısını **oyuncu profili → alternatif aday → kısıtlı kadro seçimi → açıklanabilir karar** zinciri olarak sınırlandıracağız. LLM destekli doğal dil arayüzü, bu çekirdek tamamlandıktan sonra eklenecek. Mevcut yöntemlerin bir araya getirilmesi tek başına yeni bir algoritma iddiası değildir; katkı deneylerle değerlendirilen tasarım ve uygulamadır.

## Şimdi senin yapacakların

1. Bölümünü, teslim tarihini, yaklaşık haftalık çalışma süreni ve Python/web deneyimini paylaş.
2. Gönderdiğin DD-050 kılavuzu okundu ve biçim kuralları kaydedildi. Varsa ek danışman şablonu veya değerlendirme ölçütlerini daha sonra ekleyebilirsin; bu bilgi web geliştirmesini bekletmez.
3. Hocanın konuya geri dönüşünü ve ek sınırlarını paylaş. Mevcut e-posta konu önerisidir; danışman onayı henüz varsayılmıyor.
4. Veri/hizmet bütçesi ve erişimini belirt. Geçici varsayımımız ücretsiz veri, yerel geliştirme ve ücretli API gerektirmeyen çekirdek sistemdir.
5. [Kapsamı](docs/01_tez_kapsami.md) ve [yol haritasını](docs/02_yol_haritasi.md) oku; bilmediğin algoritmaları şu anda öğrenmiş olman gerekmiyor.

Bu bilgiler beklenirken planlama ve açık veri fizibilitesi yapılabilir. Bölümüne özel tez formatı ve kesin takvim bu bilgiler geldikten sonra netleştirilir.

## Birlikte adım adım çalışma düzeni

Her aşamada önce küçük ve çalışır bir çıktı üretilecek, ardından çıktının tezde neyi kanıtladığı yazılacak. Yeni bir algoritmaya sırf daha karmaşık olduğu için geçilmeyecek. Aşamalar [TASKS.md](TASKS.md) üzerinden takip edilecek.

| Aşama | Sen | Geliştirme desteğiyle yapılacak iş | Kontrol noktası |
| --- | --- | --- | --- |
| 1 | Bölüm, takvim, danışman geri bildirimi | Plan, veri erişimi ve kapsam denetimi | Uygulanabilir araştırma soruları ve ölçülen veri kapsamı |
| 2 | Alan kurallarını ve örnek oyuncuları değerlendir | Tüm sezon indirme, temizleme, dakika hesabı | Tekrarlanabilir oyuncu-maç tablosu |
| 3 | Metrik ve ağırlıkların yorumunu kontrol et | Özellikler, basit puan ve benzerlik modeli | Oyuncu karşılaştırma raporu |
| 4 | Profilleri futbol açısından yorumla | Kümeleme, kararlılık ve zaman ayrımı | Kısıtlarıyla birlikte profil değerlendirmesi |
| 5 | Diziliş ve bütçe senaryoları seç | Matematiksel model, çözücü, referans karşılaştırması | Kısıtları sağlayan, tekrar üretilebilir kadrolar |
| 6 | Ekranları dene | Web arayüzü, veri/API bağlantısı, dışa aktarma | Çalışan uçtan uca gösterim |
| 7 | İsteğe bağlı doğal dil sorularını seç | Güvenilir araç çağrıları ve açıklamalar | Sayıları değiştirmeyen, kaynak gösteren açıklama |
| 8 | Danışmanla son değerlendirme | Deney tabloları, tez yazımı ve sunum | Teslim paketi |

## Önceki StatsBomb pilotunun alternatif devam planı

**Kaynak araştırması güncellemesi:** gönderdiğin üç Kaggle veri seti incelendi. [Yeni rapor](reports/01_dataset_comparison.md), ayrıntılı oyuncu analizi için 2024/25 tam dosyasını öneriyor. Bu rota izlenirse sıradaki iş oyuncu–kulüp–sezon tablosu ve sütun/kimlik sözlüğüdür. Aşağıdaki olaydan dakika hesabı, ilk StatsBomb pilotunun alternatif devam yoludur; Kaggle rotası için ön koşul değildir.

Veri denetimi başarılıysa **Aşama 2: olay/kadro verisinden oynama süresi ve oyuncu-maç özellik tablosu oluşturma**. Önce iki maç üzerinde elle doğrulama, sonra tüm sezon işleme yapılacak. Yalnızca maç listesine bakılarak 90 dakika varsayımı yapılmayacak; yedek girişleri, oyuncu çıkışları ve ihraçlar ele alınacak.

Bu aşamanın beklenen dosyaları:

- `src/football_dss/ingest.py`: sabit ham veriyi okur.
- `src/football_dss/minutes.py`: saha içi süre aralıklarını hesaplar.
- `src/football_dss/features.py`: oyuncu-maç metriklerini çıkarır.
- `data/processed/player_match.parquet`: işlenmiş analiz tablosu.
- `reports/01_data_quality.md`: kapsam, eksik veri ve dakika kontrolü.

Bunlar **bir sonraki aşamanın planıdır**; şu an geliştirilmiş sayılmaz.
