# Mevkiye göre değer modeli ve beşinci hafta deney protokolü

Bu protokol v2 sonuçları hesaplanmadan 24 Ekim 2026'da yazılmıştır. Amaç fiyatı baştan yalnız gol/asist gibi istatistiklerden üretmek yerine karar anındaki fiyatı ve oyuncunun geçmişini kullanarak 90 günlük değişimi modellemektir. Bir oyuncunun rakamını beklenen değere yaklaştırmak için elle ayar yapılmaz.

## Hedef ve bilgi zamanı

Hedef tarihi t, karar tarihi t−90 gündür. Son fiyat karar tarihinde veya öncesinde bulunmalıdır. Eğitim hedefi, karar tarihinden sonra ve hedef tarihine kadar kaydedilen en son pozitif, çelişkisiz fiyat gözlemidir. Böyle bir güncellemesi bulunmayan oyuncu eğitimde yeni bir fiyat gözlenmiş gibi sayılmaz. Önceki fiyatı aynen tutma, aynı oyuncu ve tarih alt kümesinde ana referanstır.

Performans girdileri yalnız karar tarihinden önce erişilebilir olduğu varsayılan önceki sezon özetleridir. Her sezonun bir sonraki 1 Temmuz'da erişilebilir olduğu kabul edilir. Kaynakların eski yayın sürümleri bulunmadığı için bu bir retrospektif zaman simülasyonudur; gerçek zamanlı yayın geçmişi doğrulanmış bir işlem değildir. Güncel sezonun birkaç haftalık istatistiği tam sezonla aynı gözlem gibi karıştırılmaz.

## Mevki ve özellikler

GK, DF, MF, FW için ayrı modeller ve ayrı özellik adları vardır. Defans fiyat modeline gol/asist/şut girmez. Defansta kazanılan müdahale, top kesme, uzaklaştırma, müdahale, ilerletici pas ve pas yüzdesi; orta sahada asist/yaratıcılık/pas/ilerletme/top kazanma; forvette penaltısız gol/xG/şut/yaratıcılık; kalecide kurtarış, yenilen gol ve maç başına gol yemeden bitirme bulunur. Bu listeler `config/role_value_experiment.json` içinde sabittir.

Her metrikte önceki iki sezonun ayrı oranları, mevcut gözlemlerden hesaplanan ortalama ve iki dönem de varsa değişim kullanılır. Eksik gözlem sıfır değildir; eğitim medyanı ve eksik veri göstergesiyle işlenir. Özelliklerin güncel kaynakta bulunmayanları ve eski sezondan gelenleri ayrıca raporlanır. Stoper/bek veya 6/8/10 numara ayrımı için güvenilir tarihli etiket yoktur; dört kaba gruptan daha ayrıntılı bir model kurulmuş sayılmaz.

Ortak girdiler yaş, lig, önceki sezon süreleri ve kullanım düzeyidir. Fiyatı olan oyuncularda son fiyat, fiyatın yaşı ve karar tarihinden bir yıl önceki fiyatla değişim eklenir. Sözleşme bilgisi geçmişe taşınmaz; geçmiş sözleşme gözlemleri yoktur. Fiyatı olmayanlarda ayrı mevki modeli değer düzeyini tahmin eder; bu durum daha düşük güvenle ve ayrı sonuçlarla gösterilir.

## Eğitim seçimi kalibrasyon ve son değerlendirme

Uygulamadaki dönüşümler: sayım oranları eğitimden öğrenilen mevki öncülüne 450 dakikalık (maç paydasında 5 maçlık) gözlemle yaklaştırılır; log(1+x) uygulanır. Pas yüzdesi 100'e bölünür, per-90 yapılmaz. İki dönemin gözlenmiş ortalaması dönüştürülmüş ölçekte hesaplanır; değişim yalnız ardışık iki sezonun iki gözlemi de varsa bulunur. Eğitimde %1–%99 kırpma, eğitim medyanı, eğitim aralığıyla ölçekleme ve ayrı eksik veri göstergesi kullanılır. Tamamen eksik eğitim özelliği çıkarılır ve adı raporlanır. Bu dönüşümler kaynakta gözlenmiş istatistik üretmez.

Hedef tarihleri üç ayda birdir. Eğitim 2018 Ekim–2023 Temmuz; seçim 2023 Ekim–2024 Nisan; kalibrasyon 2024 Temmuz–2025 Temmuz; yeni son değerlendirme 2025 Ekim, 2026 Ocak ve 2026 Nisan'dır. Önceki v1'in 2024/25 sezon sonu fiyat denetimi yeni son test olarak tekrar adlandırılmaz. Seçim EUR MAE ile yalnız seçim döneminde yapılır; son değerlendirmede başarısız model başka adayla değiştirilmez.

Fiyat değişiminde fiyatı sabit tutma, fiyat geçmişli Ridge/HGB ve mevki istatistikleri de bulunan Ridge/HGB karşılaştırılır. Her mevkinin seçimi ayrıdır. Fiyatı olmayan koşulda mevki medyanı ve mevki özellikli Ridge/HGB, fiyat özelliği kapalı olarak karşılaştırılır. Adaylar ve ayarları yapılandırmada önceden sabitlenir. Üretim için seçilen yapı eğitim+seçim dönemine yeniden uydurulur; kalibrasyon ve son test bu uydurmaya girmez.

Log fiyat değişimi d = log(1+V_hedef) − log(1+V_karar) olarak tanımlanır. Nokta tahmini V_tahmin = exp(log(1+V_karar) + d_tahmin) − 1'dir. Önceki fiyatı sabit tutma d=0 durumudur. Ön işlem ve uç değer sınırları yalnız eğitimden öğrenilir. Aralıklar ayrı kalibrasyon dönemindeki log hata yüzdeliklerinden hesaplanır; güncel fiyat doğruluğu veya %90 kapsama garantisi verilmez.

Tamamlanma ölçütü modelin her örnekte doğru fiyat üretmesi değildir: veri zamanı denetimleri, mevki ayrımı, aynı örneklerde referans karşılaştırması, yeniden üretim, kaynak/tahmin ayrımı ve gerçek sonuçların raporlanmasıdır. Son testte fiyatı sabit tutmayı geçmeyen mevki açıkça işaretlenir. Kaynak kaydının yerine doğrulanmamış güncel tahmin geçirilmez.

Yöntem kaynakları: [scikit-learn veri sızıntısı ve ön işlem](https://scikit-learn.org/stable/common_pitfalls.html), [HistGradientBoostingRegressor](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingRegressor.html).
