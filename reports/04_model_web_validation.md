# Profil ve benzerlik modelinin web doğrulaması

Model: `style-v1-28d8f17119af9943`. Yerel adres: `http://127.0.0.1:4173/`. Bu değişiklik kullanıcı isteğiyle yalnız yerelde tutuldu; çevrimiçi sürüm güncellenmedi.

## Deney ve otomatik kontroller

13.762 profil kapsamda; 10.353 eğitim, 1.704 doğrulama ve 1.705 son değerlendirme profili. Üç aile için toplam 18 K-means/GMM adayı ve seçilmiş modeller için 15 oyuncu bazlı bootstrap uyarlaması çalıştırıldı. Tüm adaylar yakınsadı ve minimum büyüklük kurallarını sağladı. Dokuz seçili özellikte kabul edilen kayıtlar arasında eksik değer yoktu; medyan işlemi gelecekteki kontrollü eksikler için korunur.

Model ortamında 30 Python testi geçti. Eklenen sekiz test, per-90/yüzde ayrımı, değerlendirmeden ön işlemeye sızıntı olmaması, eğitim medyanı, kalite/dakika kapsamı, kronolojik ayrımlar, son değerlendirmeyi kullanmayan model seçimi, oyuncu bazında bootstrap ve gerçek K-means/GMM uyarlamasını doğrular.

`scripts/verify_profiles.py --rebuild` başarılı: dondurulmuş tekrar çalıştırmada model kimliği, sekiz sezon vektör dosyasının hash'i ve seçilen modellerin doğrulama/son değerlendirme/kararlılık değerleri aynı kaldı. Ayrıca SQLite kaynağından her sezon ve her aile için seçilen toplam 24 profil, kaydedilmiş gerçek modelden geçirilerek web vektörü ve küme atamasıyla karşılaştırıldı; tümü eşleşti.

14 Node testi geçti. Eklenen altı test, benzerlikte birimler, kendisini/farklı sezon ve aileyi dışlama, lig filtresi ve oyuncu tekilleştirmesi, mesafe terimlerinin aritmetiği, model dışı profilde öneri üretmeme, sekiz sezonun vektör/hash/özellik genişliği ve model kimliği kontrollerini kapsar. Arayüz kodunun sözdizimi kontrolü de geçti.

## Tarayıcıda görülen sonuçlar

- Model manifestosu localhost üzerinde HTTP 200 döndü.
- Salah 2024/25 profilinde FW-2 etiketi ve “Pas denemesi yüksek · İlerletici pas yüksek” betimlemesi yüklendi. 426 tekil aday havuzundan ilk sıralar Rafael Leão (yaklaşık 1,00) ve Vinicius Júnior (1,47) oldu. Mesafe kalite veya başarı yüzdesi olarak gösterilmedi.
- Rafael Leão için mesafe açıklaması açıldı; şut/90 2,56 / 3,23 ve pas isabeti %74,2 / %70,6 değerleri aday/seçili biçiminde gösterildi.
- Aday karşılaştırmaya eklendi; seçili düğme ✓ ve `aria-pressed=true` oldu, ikinci tıklamada çıkarıldı. Aday adına tıklama doğru oyuncu profilini açtı.
- Rafael Leão profilinde aynı lig filtresi 88 aday gösterdi; görünen tüm ilk beş aday Serie A içindeydi.
- Keşif 2024/25 açıkken karşılaştırmadan Salah 2017/18 profili açıldı. Öneriler 2017/18 içinde kaldı ve geriye dönük betimsel atama açıklaması gösterildi.
- Alisson için kalecilerin bu saha oyuncusu modelinde olmadığı açıklandı; öneri uydurulmadı.
- Veri/yöntem ekranı üç ailenin model seçimini, doğrulama/son dönem silhouette ve bootstrap ARI değerlerini gerçek manifestodan gösterdi.
- 390 × 844 boyutunda model listesi ve açıklamalar paneli yatay taşma üretmedi: diyalog iç genişlik/kaydırma genişliği 359/359 piksel. Geçici boyut geri alındı.
- Konsolda hata veya uyarı görülmedi. Deneme için eklenen karşılaştırma profilleri kaldırıldı.

Görüntü: `04_model_panel.jpg`. Yerel sunucu kullanıcının talebine uygun açık bırakıldı. Kendi tarayıcısında yeni bileşenleri görmek için sayfayı yenilemesi yeterlidir.

## Sınırlar

Bu çalışma istatistiksel tarz kümelemesi ve yakınlık aramasıdır. Öğrenilmiş ileri sezon performansı, bütçe sonucu, transfer başarısı veya uzman etiketli taktik rol doğruluğu değildir. Kimlikler geçicidir; maliyet eşlemesi bekliyor. Deneyin ayrışma/kararlılık sonuçları `04_profile_experiment.md` dosyasında, tüm adaylar `profile_candidates.csv` dosyasındadır.

Doğrulama silhouette değerlerinin yaklaşık 0,22–0,27 düzeyinde olması, grupların keskin biçimde ayrıldığı iddiasını desteklemez. Bootstrap ortalama ARI değerleri yaklaşık 0,92–0,95 düzeyindedir; bu yalnız belirtilen beş tekrar ve ön işleme/örnekleme tasarımı altındaki atama kararlılığıdır. K-means'in burada seçilmesi tüm futbol verileri için GMM'den üstün olduğu anlamına gelmez.
