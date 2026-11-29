# 8. Başlangıç kaynakları ve okuma sırası

Bu liste ilk araştırma çekirdeğidir; tamamlanmış sistematik literatür taraması değildir. Bağlantı ve özetler 18 Ekim 2026 tarihinde kontrol edildi. Tam metinler okunup yöntem/sınırlılıklar notlandıktan sonra tezde kullanılacak. Bibliyografik kayıtlar `thesis/references.bib` içindedir.

## Önce veri

1. **StatsBomb Open Data:** [resmî depo](https://github.com/hudl/open-data), [veri dokümantasyonu](https://github.com/hudl/open-data/tree/master/doc), [kaynak koşulları](https://github.com/hudl/open-data/blob/master/LICENSE.pdf). Olay/kadro biçimi ve kullanım koşulları için ana kaynak.
2. **Pappalardo ve diğerleri (2019), A public data set of spatio-temporal match events in soccer competitions.** [Makale](https://doi.org/10.1038/s41597-019-0247-7). Olay verisinin kapsamı ve yeniden kullanılabilirliği; alternatif veri setinin temeli. Makalenin lisansı veri dosyalarının tüm koşulları yerine varsayılmayacak.

## Sonra oyuncu değerlendirme

3. **Pappalardo ve diğerleri (2019), PlayeRank: Data-driven Performance Evaluation and Player Ranking in Soccer via a Machine Learning Approach.** [Yayın](https://doi.org/10.1145/3343172), [araştırmacıların kodu](https://github.com/paolocintia/playerank). Çok boyutlu ve rolü gözeten değerlendirme için ilgili çalışma; burada aynı yöntemin uygulanmış olduğu iddia edilmiyor.
4. **Decroos ve diğerleri (2019), Actions Speak Louder than Goals: Valuing Player Actions in Soccer.** [Yayın](https://doi.org/10.1145/3292500.3330758), [yazarın tam metni](https://tomdecroos.github.io/reports/kdd19_tomd.pdf). Aksiyonları bağlam içinde değerlendiren VAEP çerçevesi. İlk çekirdeğe zorunlu eklenmez; basit metriklerin sınırlılıklarını anlamak için okunur.
5. **socceraction araştırma kodu.** [Resmî depo](https://github.com/ML-KULeuven/socceraction). SPADL, xT ve VAEP için uygulama örnekleri. Kendi README'sindeki Python desteği ve geliştirme durumu kontrol edilmeden çekirdek bağımlılık yapılmaz; başlangıçta indirilmedi/kurulmadı.

## Yöntem ve uygulama doğrulaması

6. **scikit-learn — Common pitfalls and recommended practices.** [Resmî rehber](https://scikit-learn.org/stable/common_pitfalls.html). Veri ayrımından sonra ön işleme ve bilgi sızıntısını önleme için.
7. **SciPy — scipy.optimize.milp.** [Resmî API belgesi](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.milp.html). Amaç, ikili değişken sınırları, doğrusal kısıtlar ve çözüm durumu için.

## Literatür tablosu şablonu

Her ek çalışma için aşağıdaki alanlar kaydedilecek:

| Alan | Yazılacak bilgi |
| --- | --- |
| Kimlik | Yazar, yıl, başlık, DOI/kalıcı URL |
| Problem | Hangi karar veya tahmin sorusu? |
| Veri | Lig, sezon, kapsam ve erişim durumu |
| Yöntem | Özellikler, model, kısıtlar |
| Değerlendirme | Referans, veri ayrımı ve ölçüt |
| Sınırlılık | Verinin ve iddianın sınırı |
| Tezle ilişki | Uyarlanan, karşılaştırılan veya kapsam dışında kalan yön |

Aranacak ek başlıklar: football player similarity; role discovery event data; roster selection integer programming; budget constrained squad optimization; explainable sports decision support. Kapsamlı taramada birbiriyle çok benzer çalışmaların tekrarları yerine veri, değerlendirme ve optimizasyon bakımından farklı yaklaşımlar seçilecek. Okunmamış kaynağa tezde sonuç atfedilmeyecek.
