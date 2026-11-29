# Beşinci Hafta İlerleme Raporu

Futbol Analitiği İçin Yapay Zekâ Tabanlı Karar Destek Sistemi Tasarımı

Raporlama aşaması: 5. hafta     Hazırlama tarihi: 24 Ekim 2026

Bu rapor, değerlendirme tarihinde dosyaları ve testleri bulunan çıktıları özetlemektedir. Veri hazırlama hattı ve yerel web arayüzü çalışır durumdadır. Önceki değer modelinin zayıflıkları incelenmiş; mevki, fiyat geçmişi ve bilgi zamanı ayrımı içeren ikinci sürüm ölçülerek arayüze bağlanmıştır.

## 1 Çalışmanın kapsamı ve veri durumu

Çalışmanın amacı, futbolcu istatistiklerinden açıklanabilir oyuncu profilleri ve maliyet göstergeleri üreterek oyuncu inceleme ve kadro planlamasını desteklemektir. Kaynak fiyatı, tarihli arşiv kaydı ve model öngörüsü ayrı türler olarak saklanmaktadır. Sistem yalnız localhost üzerinde çalışmaktadır.

| Gösterge | Doğrulanan kapsam |
| --- | --- |
| Sezonlar | 2017/18–2026/27 arasında 10 sezon |
| Kaynak kulüp sezon kayıtları | 26.160 |
| Lig bazlı oyuncu sezon profilleri | 25.558 |
| Güncel sezon | 2.210 lig profili ve 2.190 geçici oyuncu kimliği |
| Yeni eklenen 2025/26 | 2.839 kaynak kaydı ve 2.773 lig profili |

Profil sayısı benzersiz oyuncu sayısı değildir. Kulüp kayıtları aynı oyuncu, sezon ve lig içinde birleştirilmekte; sayımlar toplanıp oranlar toplam pay ve paydadan yeniden hesaplanmaktadır. Kaynak dosyalar sürüm ve SHA 256 özetleriyle sabitlenmiştir.

## 2 Tamamlanan somut bileşenler

- Çok sezonlu veri temizleme, kimlik bağlantısı, kalite bayrakları ve tekrar üretilebilir SQLite ve JSON çıktıları oluşturuldu.

- Oyuncu keşfi, filtreleme, sezon geçmişi, karşılaştırma, CSV aktarımı ve kaynak tarihleri yerel web arayüzüne bağlandı.

- Geçmiş sezonlarda istatistiksel tarz ve benzerlik deneyi ile tarihsel bütçeli ilk 11 optimizasyonu çalıştırıldı.

- Dört mevki için ayrı değer modelleri, fiyatı sabit tutma referansı ve zaman ayrımlı değerlendirme tamamlandı.


---

## 3 Değer modelinin yeniden tasarlanması

İlk sürüm ortak performans özelliklerinden fiyatı doğrudan tahmin etmekte, geçmiş fiyatı kullanmamaktaydı. Sonradan yapılan denetimde, aynı 2.046 örnekte bu sürümün MAE değeri 7,20 milyon EUR; önceki fiyatı sabit tutmanın MAE değeri 4,76 milyon EUR bulundu. Bu nedenle ilk sürüm ana güncel fiyat olarak kullanılmadı.

İkinci sürümde karar tarihi ile hedef tarihi arasına 90 gün konuldu. Fiyat, fiyatın yaşı ve bir yıl önceki fiyatla değişim yalnız karar tarihinde bilinen kayıtlardan alındı. Önceki iki erişilebilir sezonun istatistikleri, yaş, lig ve kullanım düzeyi eklendi. Süren sezonun kısa gözlemleri tam sezon verisiyle karıştırılmadı.

| Mevki | Denenen performans özellikleri |
| --- | --- |
| Kaleci | Kurtarış ve yenilen gol oranları, maç başına gol yemeden bitirme |
| Defans | Kazanılan müdahale, top kesme, uzaklaştırma, müdahale, ilerletici pas ve pas yüzdesi |
| Orta saha | Asist, kilit pas, ilerletici pas ve taşıma, pas yüzdesi, top kazanma |
| Forvet | Penaltısız gol ve xG, şut, asist, kilit pas ve ilerletici taşıma |

Defans modeline gol, asist ve şut girdileri verilmedi. Her metrikte iki önceki sezon ayrı tutuldu; gözlenmiş dönemlerin ortalaması ve uygun olduğunda değişim hesaplandı. Eksikler gözlenmiş sıfır sayılmadı. Stoper ve bek gibi alt roller için güvenilir tarihli etiket bulunmadığından dört kaba mevki kullanıldı.

Fiyatı olan oyuncuda öğrenilen hedef, logaritmik fiyat değişimidir. Fiyatı bulunmayanlar için aynı mevki ayrımıyla ayrı bir değer düzeyi modeli kuruldu. Ön işlem yalnız eğitim verisine uyduruldu; kalibrasyon ve son test, model uydurmaya katılmadı.

d = ln(1 + Vhedef) − ln(1 + Vkarar)

| Aşama | Hedef tarih aralığı | Gözlem |
| --- | --- | --- |
| Eğitim | Ekim 2018–Temmuz 2023 | 32.945 |
| Aday seçimi | Ekim 2023–Nisan 2024 | 4.319 |
| Aralık kalibrasyonu | Temmuz 2024–Temmuz 2025 | 8.379 |
| Yeni son değerlendirme | Ekim 2025, Ocak ve Nisan 2026 | 4.343 |


---

## 4 Deney sonuçları ve doğrulama

Yeni son değerlendirmede önceki fiyatı bulunan aynı 4.335 gözlem karşılaştırıldı. Modelin MAE değeri 1,794 milyon EUR, fiyatı sabit tutmanın MAE değeri 1,983 milyon EUR oldu. Aynı görev ve örneklerde hata yaklaşık %9,5 azaldı. Bu sonuç doğruluk yüzdesi değildir.

| Mevki | Seçilen yapı | n | MAE
mn EUR | Referans
mn EUR | Aralık
kapsamı |
| --- | --- | --- | --- | --- | --- |
| Kaleci | HGB ve rol | 312 | 0,950 | 1,114 | %90,1 |
| Defans | HGB ve rol | 1.540 | 1,486 | 1,639 | %84,7 |
| Orta saha | HGB ve fiyat | 1.376 | 1,919 | 2,177 | %85,8 |
| Forvet | Ridge ve rol | 1.107 | 2,304 | 2,465 | %84,5 |

HGB histogram tabanlı gradyan artırma, Ridge düzenlileştirilmiş doğrusal regresyondur. Adaylar yalnız seçim döneminde karşılaştırıldı. Orta sahada fiyat geçmişi ağırlıklı aday seçildi; rol istatistiklerini eklemek bu dönemde daha düşük hata sağlamadı. Bu bulgu, her özelliği kullanmanın zorunlu olarak daha iyi sonuç vermediğini göstermektedir.

Aralıklar ayrı dönemdeki log hata dağılımından hesaplandı. Hedef %90 olsa da mevki bazında ölçülen kapsam yaklaşık %84,5–%90,1 arasında kaldı. Oyuncu kimliği bazında 200 bootstrap tekrarında model eksi referans MAE farkının yüzde 95 aralığı -0,242 ile -0,142 milyon EUR oldu. Bu aralık farklı piyasa dönemlerinin belirsizliğini kapsadığı iddiasını taşımaz.

Başlangıç fiyatı kapalı tutulan ayrı değerlendirmede mevki düzeyi modellerinin MAE değerleri 3,37–6,75 milyon EUR aralığındadır. Fiyat geçmişi bulunmayan oyuncularda başarı daha sınırlıdır; kaydı olmayan gerçek oyuncuların güncel hatası ölçülmüş değildir. İlk sürümün yıllık görevi ile ikinci sürümün 90 günlük görevinin MAE değerleri doğrudan karşılaştırılmamaktadır.

## 5 Testler ve tekrar üretim

65 Python testi ve 23 web testi geçti. Defans tahmininin gol, asist ve şut değişiminden etkilenmemesi; gelecekteki fiyat ve sezonların dışlanması; eksik değerler; parasal değerlerin 90 dakika ölçeğine dönüştürülmemesi; dosya hash ve kaynak türleri denetlendi.

Toplam 49.986 deney satırında bilgi zamanı ve hedef tekilliği kontrol edildi. Güncel 2.210 profilin hesaplaması kaydedilmiş modellerden yeniden üretildi ve web çıktılarıyla eşleşti. Tekrar çalıştırmada model ve veri hash değerleri aynı kaldı. Önceki model ağırlıkları ve tarihsel kadro havuzu korundu.


---

## 6 Açık sınırlılıklar ve tamamlanma durumu

Bu aşamada veri hattı, çalışan yerel arayüz, ölçülmüş mevki bazlı değer deneyi ve tekrar üretim kontrolleri tamamlanmıştır. Ancak tüm sistemin güncel veriyle eksiksiz çalıştığı iddia edilmemektedir. Güncel kaynaktan kontrol edilmiş fiyat sayısı hâlâ sıfırdır. Transfermarkt arşivinin son fiyat tarihi 12 Haziran 2026'dır; bu kayıtlar tarihsiz biçimde bugünün fiyatı olarak sunulmamaktadır.

Güncel 2.190 geçici oyuncunun 582 tanesinde karar anına uygun başlangıç fiyatı, 463 tanesinde erişilebilir önceki sezon istatistiği yoktur. Bu iki grup örtüşebilir. Düşük bilgi durumları ayrı bayraklanmıştır. Sözleşme geçmişi, hava mücadelesi, blok ve bazı güncel yaratıcı pas özellikleri mevcut kaynaklardan elde edilemedi; bu alanlar üretilmiş gerçek gözlem gibi doldurulmadı.

Sezon özetlerinin izleyen 1 Temmuz'da erişilebilir olduğu varsayılmıştır. Kaynakların eski yayın sürümleri bulunmadığı için deney retrospektif zaman simülasyonudur. Aynı oyuncular yıllar arasında tekrarlanabilir. Hedef örnekleri, ilgili 90 günlük dönemde yeni değer kaydı olan oyuncularla koşulludur; sonuçların bütün oyunculara aynı doğrulukla taşındığı söylenemez.

Keşifte tarihli kaynak kaydı varsa öncelikle o gösterilir; v2 öngörüsü ayrı ayrıntıda yer alır. Kaydı olmayanlarda deneysel öngörü açıkça etiketlenir. Kadro ekranı halen 2024/25 tarihsel senaryosudur. Güncel tarz ve benzerlik modeli ile güncel bütçeli kadro bağlantısı tamamlanmış sayılmamaktadır.

## 7 Sonraki çalışma ve kontrol noktaları

- Güncel fiyat kaynağı ve tarihli ayrıntılı mevki, sözleşme ve eksik savunma ve yaratıcılık ölçümleri için erişim araştırmasının sürdürülmesi.

- Fiyatı veya önceki sezonu bulunmayan oyuncularda ayrı doğrulama; dönem, dakika, lig ve yaş gruplarına göre duyarlılık incelemesi.

- Güncel ortak özellikli tarz ve benzerlik modellerinin bağlanması; mevcut tarihsel optimizasyon korunarak güncel kadro senaryosunun ayrıca kurulması.

- Kaynak fiyatı ve model öngörüsüyle kurulan bütçe senaryolarının ayrı raporlanması; belirsizlik altında kadro duyarlılığının incelenmesi.

## 8 Kanıt dosyaları ve kaynaklar

Deney protokolü: docs/15_mevkiye_gore_deger_modeli_v2.md. Sonuçlar: reports/14_role_value_experiment.md. Sayısal kontroller: reports/role_value_validation.json. Model dosyaları: artifacts/role_values_v2. Yerel arayüz: http://127.0.0.1:4173/.

[1] Hubert Sidorowicz, Football Players Stats, Kaggle: 2024/25 v43, 2025/26 v36 ve 2026/27 v8.

[2] akshankrithick, FBref 2017–2024 for Europe’s Top 5 Leagues, Kaggle v2.

[3] dcaribou, Transfermarkt datasets v679 ve güncellemelerin durdurulmasına ilişkin açıklama: github.com/dcaribou/transfermarkt-datasets/discussions/383.

[4] scikit-learn, Common pitfalls and recommended practices ile HistGradientBoostingRegressor ve Ridge belgeleri: scikit-learn.org/stable/.

