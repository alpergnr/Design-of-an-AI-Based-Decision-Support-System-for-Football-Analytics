# 4. Yöntem, matematiksel model ve deney tasarımı

Bu belge genel yöntem taslağıdır. İlk profil/benzerlik deneyinin kesin ayrımları ve kuralları [dondurulmuş protokolde](11_tez_katkisi_ve_deney_protokolu.md), gerçek sonuçları [deney raporunda](../reports/04_profile_experiment.md) bulunur. Aşağıdaki tahmin ve kadro yöntemleri henüz uygulama sonucu değildir. Test sonucu görüldükten sonra başarı ölçütü değiştirilmez.

**Aktif veri güncellemesi:** ana kaynak artık 2017/18–2024/25 sezonluk Kaggle tablolarıdır. [Ortak veri sözleşmesi](10_ortak_veri_sozlesmesi.md) uygulanır. Aşağıdaki oyuncu-maç ve sezon içi %75/%25 tasarımı önceki olay verisi seçeneğine aittir. Ana rotada tahmin için geçmiş sezon özellikleri → sonraki sezon hedefi oluşturulacak; 1 sezon / son 3 sezon / mevcut tüm geçmiş seçenekleri geliştirme dönemlerinde karşılaştırılacak, son test dönemi model seçiminde kullanılmayacak. Tahmin hedefi ve örneklem henüz dondurulmadı. Betimsel son sezon profilleri, ileri sezon tahmini gibi sunulmayacak.

## 4.1 Oyuncu özellikleri

Önce oyuncu-maç tablosu, sonra belirli karar tarihine kadar olan gözlemlerden oyuncu profili üretilecek. Sayım metriklerinde:

`metrik_per90 = 90 × gözlenen_toplam / gözlenen_oynama_dakikası`

Oran metriklerinde başarılı/toplam deneme kullanılır; per-90 dönüşümü yapılmaz. Sıfır denemede oran eksik kabul edilir. Minimum dakika için başlangıç önerisi 600; 450 ve 900 duyarlılık senaryolarıdır. Dönem uzunluğuna uygunluğu veri kalite aşamasında incelenir. Düşük dakika eşikleri sessizce aşılmaz.

Örnek özellik grupları: pas hacmi/tamamlanması, ilerletici pas ve taşıma, şut/xG, top kazanımı ve savunma aksiyonları, aksiyon konumları. Sağlayıcının kaydetmediği metrik devre dışı bırakılır. Sağlayıcının `statsbomb_xg` değeri kaynak özelliğidir; bu tezde eğitilmiş bir tahmin modeli gibi yazılmaz.

Profil keşfinde tarz/hacim özellikleri; performans puanında katkı/başarı özellikleri ayrı listelenir. Oyuncu adı, ID, fiyat ve tezde üretilen puan kümeye girdi yapılmaz. Başlangıç mevkii slot uygunluğu için kullanılabilir; bu, kümenin uzman tarafından doğrulanmış rol etiketi olduğu anlamına gelmez.

Eksik veri tamamlama ve ölçekleme yalnızca geliştirme aralığına uydurulan bir işlem hattında yapılır. [scikit-learn veri sızıntısı rehberi](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage) bu ayrımın neden gerekli olduğunu açıklar.

## 4.2 Basit puan ve benzerlik

Referans puan `q_ir`, oyuncu i'nin r slotundaki kullanılabilir performans puanıdır. Yönü uygun çevrilmiş metriklerin, geliştirme verisine göre hesaplanan standart puanları veya yüzdelikleri ağırlıklandırılır. Hangi yöntem kullanıldığı dondurulur; aynı deneyde karıştırılmaz. Ağırlıklar insan tarafından belirlenen tercih parametreleridir, öğrenilmiş gerçek kalite değildir. Tüm slot puanları karşılaştırılabilir bir sunum ölçeğine getirilecek; puanın dağılımı ve ölçek etkisi raporlanacak.

Benzerlik referansı, uygun aday ailesi içinde standartlaştırılmış özellik vektörleri arasında Öklid uzaklığıdır. Kosinüs benzerliği ikinci bir seçenek olarak denenebilir. Oyuncunun kendisi çıkarılır, minimum dakika filtresi uygulanır ve aramanın hangi veri tarihinde yapıldığı gösterilir. Tarz benzerliğiyle performans düzeyi ayrı gösterilir; en yakın oyuncu en iyi veya en ucuz oyuncu olmayabilir.

## 4.3 Profil keşfi

K-means ilk referans; veri elverirse GMM ikinci adaydır. Saha oyuncuları içinde kaba mevki ailesi bazında alt analiz gerekebilir; kaleciler ayrı tutulur. Küme sayısı için küçük bir aday aralığı (ör. 3–8), örnek büyüklüğü ve yorumlanabilirlik gözetilerek geliştirme verisinde seçilir. PCA yalnız görselleştirme için başlanır; model girdisi olacaksa ayrıca değerlendirilir.

Değerlendirme: silhouette ve kümelerin büyüklüğü; farklı rastgelelik tohumları/oyuncu örneklemeleri altında eşleşen gözlemler için Adjusted Rand Index; küme merkezlerinin açıklanabilirliği. Bunlar “gerçek taktik rol doğruluğu” ölçüsü değildir. Uzman yorumu alınabilirse ayrı nitel değerlendirme yapılır; yorumlayan kişinin sayısı ve yöntemi yazılır. Profiller ancak incelendikten sonra örneğin “ilerletici pas hacmi yüksek orta saha” gibi betimleyici ad alır.

## 4.4 Slot atamalı kadro modeli

Başlangıç kapsamı **11 kişilik ilk kadro**. Tam transfer/yedek kadro yönetimi sonraki genişlemedir.

Kümeler ve girdiler:

- `I`: aday oyuncular; `R`: dizilişin slot aileleri.
- `n_r`: r ailesinde gereken oyuncu sayısı; toplamı 11.
- `e_ir ∈ {0,1}`: i oyuncusu r slotunda oynatılabilir mi? Kaynak mevki/önceden tanımlanmış kuralla belirlenir.
- `c_i > 0`: ortak birimde tanımlı senaryo veya tarihli gerçek maliyet; `B`: aynı birimde bütçe.
- `q_ir`: karar tarihine kadar hesaplanan slot puanı.
- `a_i`: karar tarihinde mevcutsa yaş; eksikse yaş kısıtı varsayılan olarak kapalıdır.

Karar değişkeni `y_ir ∈ {0,1}`: oyuncu i, r slotuna seçilirse 1.

```text
Amaç:          max Σ_i Σ_r q_ir × y_ir

Bütçe:         Σ_i Σ_r c_i × y_ir ≤ B
Slot sayıları: Σ_i y_ir = n_r                       her r için
Tek seçim:     Σ_r y_ir ≤ 1                         her i için
Uygunluk:      y_ir ≤ e_ir                          her i, r için
İkili karar:   y_ir ∈ {0,1}
```

Örnek başlangıç dizilişi: 1 GK, 2 CB, 2 FB, 3 CM, 2 W, 1 ST. Bu sadeleştirme sağ/sol ayak ve kanat ayrımını zorunlu tutmaz; bu gereksinimler eklenirse slot şeması genişletilir. Oyuncunun farklı rollere uygun olması aynı oyuncunun iki kez seçilmesine izin vermez.

Opsiyonel ortalama yaş kısıtı: `Σ_i Σ_r a_i × y_ir ≤ 11 × yaş_limiti`. Sabit 11 kişilik toplam sayesinde doğrusaldır. Mevcut kadroyu koruma/transfer sayısı, ücret bütçesi ve takım başına üst sınır daha sonraki genişlemelerdir.

Başlangıç çözücü adayı [SciPy MILP](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.milp.html); kütüphane minimizasyon yaptığı için amaç katsayıları negatif verilir. Geliştirme sırasında bağımlılık sürümleri test edilip kilitlenecek. Süre sınırında geçerli çözüm bulunmuşsa “kanıtlanmış optimum” denmez; çözücü durumu ve varsa optimalite açığı gösterilir. Çözümsüz durumda başarısızlık düzgün raporlanır.

Tamamlayıcılık, pas bağlantısı veya oyuncular arası kimya ilk amaçta yoktur. Lineer puan toplamı bu etkileri temsil etmez. İleride eklenirse ayrı bir model ve deney gerekir.

## 4.5 Deney protokolü

**A — Betimsel:** seçilen tarihsel sezonun profil ve benzerlik analizi. Sonuçlar o veri kapsamının betimlemesidir; ileri tarih tahmin başarısı olarak sunulmaz.

**B — Zaman ayrımlı:** maç tarihine göre ilk yaklaşık %75 geliştirme, son yaklaşık %25 kilitli test aralığı önerilir. Aynı tarihteki maçlar ikiye bölünmez. Geliştirme içindeki zaman ayrımlarıyla küme sayısı/ayarlar seçilir. Kesim tarihi ve testte yeterli dakika koşulu kalite raporundan sonra, sonuçlara bakılmadan kayıt altına alınır. Testte dakika sağlayan oyuncu sayısı ve dışlananlar raporlanır.

Gelecek dönemde gerçekleşen aynı özellik/puanlar üzerinden **istikrar** incelenebilir. Bunlar bağımsız gerçek oyuncu değeri etiketi değildir. Yeterli veri/etiket yoksa denetimli gelecek performans modeli eklenmez; çekirdekteki kümeleme zaten makine öğrenmesi bileşenidir. Denetimli model eklenirse dönemsel hedef, zaman ayrımı ve basit referans hata ölçüleri ayrı tanımlanır.

**C — Kadro senaryoları:** sabit aday havuzu, maliyet tanımı, puan, slotlar ve karar tarihinde en az üç bütçe seviyesi. Önce slot uygunlukları altında en düşük maliyetli geçerli kadro çözülerek uygulanabilir bütçe aralığı bulunur. Onun altındaki bütçe, çözümsüzlük testi olarak tutulur.

| Deney | Karşılaştırma | Çıktı |
| --- | --- | --- |
| Profil | K-means / varsa GMM | Silhouette, kararlılık ve küme büyüklükleri |
| Benzerlik | Kaba mevki listesi / özellik uzaklığı | İlk k adayların özellik farkları; varsa kör uzman tercihleri |
| Kadro | Uygunluk kontrolü olan açgözlü seçim / MILP | Uygunluk, puan, maliyet, süre; referans başarısızlıkları |
| Bütçe | En az üç ortak bütçe | Puan-maliyet eğrisi ve oyuncu seçim değişimi |
| Ağırlık | Önceden belirlenen ağırlık senaryoları | Seçilen kadroların Jaccard benzerliği ve puan farkı |
| Dakika | Önceden belirlenen eşik senaryoları | Havuz boyutu ve sonuç değişimi |

Açgözlü yöntem slot sırasına duyarlı olabilir; sıra sabitlenir veya geliştirmede belirlenir, sonuçtaki başarısızlık saklanmaz. Geçersiz bir kadro geçerli MILP çözümüyle eşdeğer başarı gibi karşılaştırılmaz. Küçük yapay problemlerde tam sayımla optimum ve kısıtlar doğrulanır; gerçek sezon sonuçları ayrı tutulur.

## 4.6 Tekrar üretim ve raporlama

Her deney: veri commit'i/özellik sürümü, kesim tarihi, örnek filtreleri, aday sayısı, tohum, ağırlıklar, maliyet senaryosu, bütçe, çözücü sürümü/durumu, süre ve çıktı hash'iyle kayıtlanır. Yapılandırma dosyaları ve deney özetleri paylaşılır. Geliştirme ortamı çalışınca bağımlılık kilidi üretilir; yalnızca önerilen paket isimleri tekrar üretim garantisi sayılmaz.

Sonuçların düşük çıkması saklanmaz. “En verimli” ifadesi yalnız kurulan amaç ve kısıtlara bağlanır. Nedensel transfer başarısı, ligler arası genellenebilirlik ve saha dışı etkiler bu deneylerle kanıtlanmış sayılmaz.
