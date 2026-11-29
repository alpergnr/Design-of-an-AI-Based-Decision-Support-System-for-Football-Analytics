# Tarihli maliyet ve ilk kadro modeli sözleşmesi

Çalışma tarihi: 24 Ekim 2026. Kullanıcı isteğiyle yalnız localhost üzerinde geliştirilir. İlk senaryo **2024/25 sezonu sonu, 1 Temmuz 2025** içindir; güncel transfer veya ileri sezon başarısı tahmini değildir.

## Kaynak ve kimlik

Hazırlayıcı: https://github.com/dcaribou/transfermarkt-datasets. `scripts/fetch_transfermarkt.py`, hazırlayıcının açık R2 dağıtımından yalnız `players.csv.gz` ve `player_valuations.csv.gz` tablolarını aldı. Sırasıyla 50.149 oyuncu ve 656.301 tarihli değer kaydı vardır. Hash'ler, URL, sütun ve satır sayıları `config/transfermarkt_sources.json` içinde sabittir. Bu dosyaların önceki Kaggle v679 ile byte düzeyinde aynı olduğu varsayılmaz.

NFC/casefold ile aksanı koruyan ad + doğum yılı, tam olarak bir kaynak oyuncusuna karşılık gelirse bağlantı kurulur. Birden çok aday, eşleşmeyen ad veya eksik doğum yılı otomatik kullanılmaz. Ad benzerliğinden kimlik uydurulmaz; eşleşme inceleme tablosu `reports/identity_matching_review.csv` dosyasındadır. Bu, kaynaklar arası ad/doğum yılı tutarlılığıdır; uzman doğrulamalı kimlik doğruluğu oranı değildir. Kaynakta bulunmayan oyuncular dışarıda kalır; optimizasyonun evreni tüm futbolcular değildir.

## Zaman ve maliyet

Her oyuncu için karar tarihi veya öncesindeki **son kayıt** seçilir. Daha yeni değerler kullanılmaz. Son değer sıfır/eksik veya aynı tarihte çelişkiliyse eski pozitif kayda geri dönülmez. Değer 365 günden eskiyse dışlanır. Sıfır fiyat ve varsayılan maliyet doldurulmaz.

Maliyet `historical_market_value_proxy_eur` türünde piyasa değeri göstergesidir. Transfer bedeli, maaş, komisyon veya satışa uygunluk değildir. Güncel oyuncu tablosundaki değer ve güncel ayrıntılı mevki tarihsel senaryoya taşınmaz. Uygunluk, FBref sezonunun GK/DF/MF/FW ailelerinden gelir.

2024/25 sezonunda 2.773 profil vardır; 600 dakika/kalite koşulunu sağlayan 1.842 profilin 1.531'i, 1.517 tekil kaynak oyuncusu maliyet/puan havuzuna girdi. Uygun kayıtlardan 235 eşleşmeyen, 4 belirsiz, 1 doğum yılı eksik, 65 eski değerli ve 6 geçmiş değeri olmayan profil dışarıda kaldı.

## Referans tercih puanı

`config/squad_experiment.json` karar tarihi, ağırlıklar ve çözücü ayarlarını dondurur. Sayımlar toplam dakikadan per-90 hesaplanır. Kalecinin gol yemeden tamamlanan maç oranı maç sayısına bölünür. Pas yüzdesi per-90 yapılmaz. 2017/18–2022/23 aynı ana mevki referansındaki değerler için orta sıra yüzdeliği kullanılır:

`F_mid(x) = (#{a < x} + 0.5 × #{a = x}) / N`.

Yüksek değeri tercih edilen özellikte bu yüzdelik, düşük değeri tercih edilende `1 − F_mid` kullanılır. `q_ir = 100 × Σ_f w_rf × F_rf(x_if)`; her rolün ağırlıkları 1'e toplar. Özellik eksikse o rol için puan üretilmez. Düşük dakika eşiği sessizce aşılmaz.

Ağırlıklar insan tercihidir; bunlar öğrenilmiş kalite katsayıları değildir. Kümeleme/benzerlik modelinin çıktıları oyuncu incelemesini destekler; bu ilk optimizasyonun puanı ayrı ve açık bir referans hesabıdır. Özellikle savunma aksiyonu hacmi, kurtarış ve yenilen gol takım bağlamından etkilenir. Kadro puanının artması maç başarısının arttığını göstermez. Kaleci puanı vardır; eğitilmiş kaleci küme modeli henüz yoktur.

## Model

`i` bir oyuncu–lig–sezon aday profili; `r` kaba mevki; `p(i)` oyuncunun yerel/kaynak kimliğidir. İkili `y_ir` oyuncu profilinin role atanmasını gösterir.

```text
max          Σ_i,r q_ir y_ir
bütçe        Σ_i,r c_i y_ir ≤ B
mevki        Σ_i y_ir = n_r              her r için
uygunluk     y_ir yalnız kaynakta uygun rol için tanımlıdır
tek oyuncu   Σ_(i:p(i)=p),r y_ir ≤ 1     hem yerel hem kaynak kimliğinde
ikili        y_ir ∈ {0,1}
```

Desteklenen dizilişler: 1/4/3/3, 1/4/4/2 ve 1/3/5/2 (GK/DF/MF/FW). CB/FB veya sağ/sol kanat uygunluğu henüz yoktur. Aynı kişinin iki lig profili ayrı gözlem seçenekleridir ve birlikte seçilemez. Çözücü bunlardan birini tercih edebilir; seçilen puan birleşik tüm sezon oyuncu puanı değildir. En uygun lig gözleminin seçilmesi etkisi, sonraki tekil oyuncu-sezon birleştirme duyarlılığında ayrıca incelenmelidir.

SciPy MILP/HiGHS minimizasyonu kullanıldığından puan katsayıları negatif verilir; maliyetler sayısal koşullama için milyon EUR'ya ölçeklenir. İkili sınırlar 0/1'dir. Süre sınırı 10 saniye ve bağıl açıklık toleransı 1e-6. Sonuç ayrıca oyuncu sayısı, mevki, kimlik tekilliği, puan ve tam EUR bütçesiyle bağımsız kontrol edilir. Süre sınırında geçerli çözüm optimum olarak etiketlenmez; çözüm bulunmaması çözümsüzlük kanıtı sayılmaz.

En düşük maliyetli kadro ayrı çözülür. Açgözlü referans sabit GK→DF→MF→FW sırasında puan/maliyet oranıyla seçim yapar; aynı bütçe/uygunluk/tek oyuncu kısıtları uygulanır. Referansın tam kadro kuramaması genel çözümsüzlük anlamına gelmez. Bu oran referansı bütçe artınca aynı kadroyu koruyabilir; genel en güçlü sezgisel yöntem olduğu iddia edilmez.

## Yerel uygulama

- `scripts/build_squad_data.py`: bağlantı, tarihli maliyet ve puan havuzu.
- `scripts/run_squad_experiments.py`: gerçek bütçe senaryoları ve açgözlü karşılaştırma.
- `scripts/serve_squad_api.py`: yalnız `127.0.0.1:4174` üzerinde hesaplama servisi.
- `npm run dev`: `127.0.0.1:4173` arayüzünü açar; hazır Python ortamı/havuz varsa kadro servisini de başlatır. Uyumlu bir servis zaten açıksa yeniden kullanır.

Servis yalnız sabit yerel arayüz origin'lerini kabul eder, istek boyutunu/parametreleri sınırlar ve aynı anda bir hesap çalıştırır. İstekler ham veri veya kullanıcı dosyası değiştirmez. Sonuç CSV'si senaryo/havuz kimliği, karar tarihi, maliyet türü, değer tarihi, puan türü ve çözücü durumunu taşır.

Görsel tarayıcı doğrulaması bu aşamada tamamlanamadı: Windows tarayıcı denetimi geçerli adresi güvenilir belirleyemediğinden durdu. API, matematik ve dosya kontrolleri `reports/07_squad_validation.md` içinde kayıtlıdır. Robust optimizasyon, ağırlık duyarlılığı, yaş/maaş kısıtları ve oyuncu uyumu sonraki aşamalardır.
