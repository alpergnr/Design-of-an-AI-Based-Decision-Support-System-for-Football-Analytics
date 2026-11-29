# Her oyuncu için değer: kaynak ve model sözleşmesi

Kullanıcı 24 Ekim 2026'da keşifte her oyuncunun sayısal değerinin olmasını; kaynak değeri eksikse açıkça model tahmini ve belirsizlik aralığı gösterilmesini onayladı.

**Güncel model:** aşağıdaki fiyat türü ve kaynak önceliği korunarak [v2 protokolü](15_mevkiye_gore_deger_modeli_v2.md) uygulandı. V2 dört mevki, karar öncesi fiyat, önceki iki erişilebilir sezon ve 90 günlük hedef kullanır. [Sonuçlar](../reports/14_role_value_experiment.md) ve [beşinci hafta raporu](../reports/5_hafta_ilerleme_raporu.docx) hazırdır. Aşağıdaki v1 deney açıklaması eski araştırma kaydıdır.

## Gösterim

- Güncel sezonda, kimliği eşleşmiş ve son yedi gün içinde kaynaktan kontrol edilmiş kayıt varsa **Kaynak değeri**. Değerin güncellenme tarihi ve kaynağın kontrol tarihi ayrı alanlardır; değer her gün değişmek zorunda değildir.
- Böyle bir güncel kontrol yoksa ama tekil kimlikte tarihli kaynak kaydı varsa **Son kaynak kaydı** öne alınır. Tarihi ve “güncelliği doğrulanmadı” açıklaması görünürdür. Deneysel model sonucu ayrı ayrıntıda tutulur. Haziran arşivi güncel kaynak değeri sayılmaz.
- Kaynak kaydı hiç yoksa **Model tahmini (deneysel)**, aralık ve eksik/düşük gözlem işaretleriyle gösterilir. Bu sayı güvenilir güncel fiyat olarak onaylanmış değildir.
- Eski sezonlarda karar tarihi sonraki 1 Temmuzdur. Bu tarihte en fazla 180 günlük uygun arşiv fiyatı varsa **Arşiv değeri**, yoksa **Geriye dönük model tahmini** gösterilir. Bunlar önceden dondurulmuş tarihsel kadro deneyine girdi yapılmaz.

## Önceden belirlenen deney

**Sonradan yapılan denetim ve kullanım kararı:** Arda Güler bildiriminden sonra v1, önceki fiyatı sabit tutma referansıyla aynı 2.046 hedefte karşılaştırıldı. MAE: v1 7,20 milyon EUR, referans 4,76 milyon EUR. Önceki mevki/lig medyanını geçmesi yeterli bir kullanım ölçütü değildi. V1 ana güncel fiyat olarak onaylanmadı; orijinal ağırlıkları ve sonuçları araştırma için korunur. Bu inceleme sonrası bir model iyileştirmesi yapılmış veya güncel fiyat doğruluğu kanıtlanmış sayılmaz. [Denetim raporu](../reports/12_value_model_diagnostic.md) ve `config/value_model_release_review.json` kararın kaydıdır.

`config/market_value_experiment.json` modeli ve zaman ayrımını sonuçlar görülmeden sabitler. Eğitim 2017/18–2022/23, aralık kalibrasyonu 2023/24, son değerlendirme 2024/25. Sabit HistGradientBoosting modeli, geçmiş mevki/lig medyanı referansıyla karşılaştırılır. Aynı oyuncunun farklı sezonları ayrımlarda yer alabilir; deney yeni kimlik genellemesini değil zaman içinde değer ilişkisinin taşınmasını inceler.

Fiyat hedefi sezon sonundaki tarihli arşiv değeridir. Kaynak fiyatının tarihi sezon bitiminden önce olabilir; bu eşzamanlı/geriye dönük değerleme çalışmasıdır, ileri tarihli fiyat tahmini deneyi değildir. Üretim modeli değerlendirmeden sonra 2023/24 dahil eğitimle yeniden kurulur; 2024/25 ayrı kalibrasyonda tutulur. Deney modeli ile üretim modeli ayrı kaydedilir.

Her oyuncu-sezon için kulüp/lig gözlemleri sayımlar ve dakika üzerinden birleştirilir; eksik toplamlar sıfır yapılmaz. Aynı kaynak oyuncusu ve sezon için tek hedef kullanılır. Girdiler yaş, maç başına dakika, mevki/lig ve ortak gol/asist/şut/kazanılan müdahale/top kesme/kaleci oranlarıdır. Ad, oyuncu ID'si, kulüp ve piyasa değeri girdiye alınmaz. `TklW`, `Tkl` yerine kullanılmaz; doğrudan kazanılan müdahale özelliğidir.

Süren sezonun toplam dakikasını tamamlanmış sezonla doğrudan karşılaştırmamak için toplam dakika değer özelliği değildir. Düşük gözlemli oranlar yalnız eğitimde bulunan mevki ortalamasına 450 dakikalık öncül ile yaklaştırılır. Bu düzeltmenin güncel sezon başarısı henüz ölçülemez.

Logaritmik mutlak kalibrasyon hatalarının sonlu örneklem sıralı yüzdeliğinden aralık hesaplanır. Hedef %90 olsa da zaman kayması ve tekrar eden oyuncular nedeniyle değiştirilebilirlik varsayımı sağlanmış sayılmaz; gerçek kapsama son değerlendirme sezonunda ölçülür, güncel oyuncularda %90 garanti denmez. Güncel fiyat bulunmadıkça bir model sayısı güncel kaynak değeri olarak doğrulanamaz.

## Kaynak ekleme

`data/manual/verified_market_values.csv` şeması: `transfermarkt_id,value_eur,valuation_date,observed_at,source_url`. Dosya başlangıçta yalnız başlık içerir. Tarihler gelecek olamaz; gözlem süresi denetlenir, negatif/sıfır veya çelişkili kayıtlar reddedilir. ID, güvenli kimlik bağlantısıyla eşleşmelidir. Otomatik veri sağlayıcı daha sonra aynı sözleşmeyi doldurabilir; bu dosyanın varlığı bir sağlayıcıya erişildiği anlamına gelmez.

Yöntem kaynakları: [scikit-learn HistGradientBoostingRegressor](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingRegressor.html), [Tibshirani vd., dağılım kaymasında konformal tahmin](https://www.stat.berkeley.edu/~ryantibs/papers/weightedcp.pdf).
