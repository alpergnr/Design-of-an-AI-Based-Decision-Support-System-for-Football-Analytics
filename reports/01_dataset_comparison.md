# Kullanıcının önerdiği veri setlerinin değerlendirilmesi

İnceleme tarihi: **18 Ekim 2026**. Bu belge veri seçimi önerisidir; model sonucu içermez.

## İnceleme yöntemi

Üç veri setinin resmî Kaggle API metaverileri okundu. Belirtilen sürümlerin ZIP dosyaları indirildi ve içlerindeki altı CSV doğrudan incelendi. Arşivler değiştirilmeden `data/raw/kaggle/` altında tutuldu. Metaveri, arşiv ve CSV SHA-256 özetleri kaydedildi.

Makine tarafından okunabilir ölçümler: [kaggle_source_review.json](kaggle_source_review.json). Alternatif kaynakların doğrulama kapsamı: [dataset_alternatives_metadata.json](dataset_alternatives_metadata.json). Araştırma betiği: `scripts/review_kaggle_sources.py`.

## Üç veri setinde gözlenen durum

| Sezon ve kaynak | Sürüm | Kaynak son güncellemesi | Tam CSV kayıt × sütun | Light CSV kayıt × sütun |
| --- | --- | --- | --- | --- |
| [2024/25](https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2024-2025) | 43 | 23 Haziran 2025 | 2.854 × 267 | 2.854 × 165 |
| [2025/26](https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2025-2026) | 36 | 1 Haziran 2026 | 2.839 × 102 | 2.839 × 53 |
| [2026/27](https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2026-2027) | 7 | 13 Ekim 2026 | 2.179 × 102 | 2.179 × 53 |

Hepsinde Premier League, La Liga, Serie A, Ligue 1 ve Bundesliga kayıtları görüldü. Sayılar benzersiz gerçek oyuncu sayısı değil, CSV kayıt sayısıdır. Aynı isim/doğum yılı farklı kulüp kayıtlarında görünebilir. Tam dosyalarda `(Player, Born)` metin çiftleri sırasıyla 2.707, 2.690 ve 2.145 farklı değer verdi; bunlar doğrulanmış oyuncu kimliği değildir.

Light dosyalar tam dosyanın aynı satır sayısındaki sütun alt kümeleridir. Bunları alt alta eklemek veri miktarını artırmaz, oyuncuları iki kez sayar. İlk incelemede tam satır tekrarı veya `(Player, Born, Squad, Comp)` anahtar tekrarı görülmedi. Bu, tüm ölçümlerin veya eşlemelerin doğru olduğunu kanıtlamaz.

## Kritik şema farkı

| Özellik grubu | 2024/25 tam dosya | 2025/26 tam dosya | 2026/27 tam dosya |
| --- | --- | --- | --- |
| Yaş, doğum yılı, takım, lig, kaba mevki | Var | Var | Var |
| Maç, ilk 11, dakika, gol, asist, şut | Var | Var | Var |
| xG, npxG, xA, xAG | Var | Yok | Yok |
| PrgP, PrgC, PrgR | Var | Yok | Yok |
| Tamamlanan pas, pas yüzdesi, kilit pas | Var | Yok | Yok |
| Tkl, Blocks, Clr | Var | Yok | Yok |
| TklW ve Int | Var | Var | Var |
| Touches, Carries, SCA, GCA | Var | Yok | Yok |
| Temel kaleci istatistikleri | Var | Var | Var |
| PSxG gibi ileri kaleci metriği | Var | Yok | Yok |
| Transfer bedeli / maaş / piyasa değeri | Bulunmadı | Bulunmadı | Bulunmadı |
| Kalıcı oyuncu ID / profil URL'si | Bulunmadı | Bulunmadı | Bulunmadı |

2025/26 ve 2026/27 tam dosyalarının sütun listeleri aynı. Bu 102 sütunun tamamı 2024/25 dosyasında da var. Sütunların bir bölümü farklı kaynak tabloların tekrar eden demografi/istatistik alanlarıdır; 267 sütun, 267 bağımsız model özelliği anlamına gelmez.

Veri kartındaki “250'den fazla sütun” ve gelişmiş istatistik açıklamaları sonraki sezonların incelenen sürümleriyle örtüşmüyor. Sonraki sürümlerde bulunmayan xG/pas/taşıma alanları sıfırla doldurulamaz. Bu, oyuncunun sıfır aksiyon yaptığı anlamına gelmez.

[Sports Reference'ın 20 Ocak 2026 açıklaması](https://www.sports-reference.com/blog/category/advanced-stats/), sağlayıcı anlaşmasının bitmesi sonrasında gelişmiş futbol verilerinin kaldırıldığını bildiriyor. Gözlenen şema daralması bu açıklamayla uyumlu. Kaggle yayımlayıcısının toplama kayıtları incelenmediği için dosya değişiminin kesin nedeni bu araştırmada ayrıca kanıtlanmış sayılmaz.

## Hangi amaç için uygun?

**2024/25:** ayrıntılı oyuncu profilleri, benzerlik, kaba mevki içinde kümeleme ve puan tabanlı kadro optimizasyonu için üçü arasında en güçlü aday. İlk uygulamada bir lig ve yeterli dakika filtresiyle başlamak uygun. Beş ligi birden kullanmak mümkün olsa da lig etkileri ve karşılaştırılabilirlik ayrıca incelenmeli.

**2025/26:** tamamlanmış sezon dönemine ait temel metriklerle karşılaştırma için aday. Maç sayısının bazı kayıtlarda 38'e ulaşması bütün kulüp/oyuncu kapsamının kusursuz olduğunu kanıtlamaz. Gelişmiş 2024/25 özellikleriyle eğitilen bir model aynı biçimde uygulanamaz; ayrı temel özellik modeli gerekir.

**2026/27:** devam eden sezonun sürümlenmiş örneği. İncelenen sürümde `MP` en fazla 8, `Min` en fazla 720. Önceki sezon toplamlarıyla doğrudan karşılaştırma yanıltıcı olur. Minimum dakika ve düşük örneklem bilgisi görünür tutulmalı. Bu sürüm son test için tamamlanmış sezon olarak kullanılmaz.

Bu dosyalar maç olay akışı değil, sezon/kulüp düzeyinde özet kayıtlardır. Tek tek maç koordinatı, aksiyon zamanı veya hafta içi gözlem dizisi üretmezler. Kaggle rotasında veri birimi **oyuncu–kulüp–lig–sezon** olacak; önceki StatsBomb pilotundaki oyuncu-maç ve olaydan dakika hesabı ayrı kalacak. Yalnız bu CSV'lerle sezonu maç tarihine göre %75/%25 ayırmak mümkün değildir.

## Temizleme ve eşleme gereksinimleri

1. Kaynağın `Rk` alanı kalıcı oyuncu ID'si olarak kullanılmamalı. Yerel kimlik kayıtları oluşturulmalı; sezonlar ve maliyet kaynağı arasındaki eşlemeler denetlenmeli.
2. İsim + doğum yılı eşleşmeleri yalnız başlangıç adayıdır. Aksanlar, isim değişimleri, eksik doğum yılı ve aynı isimler için belirsizlik kaydı gerekir. Aynı doğum yılına sahip aynı adın kesin tek oyuncu olduğu varsayılmamalı.
3. `Pos` çoğunlukla DF/MF/FW/GK ve bunların çiftlerini içeriyor. CB/FB/W/ST ayrımını tek başına güvenilir biçimde vermiyor. Ayrıntılı pozisyon kaynağı yoksa önce kaba mevki kısıtları kullanılmalı. Küme adından resmî slot uygunluğu türetilmemeli.
4. Kulüp değiştiren oyuncuların satırları amaç açıkken birleştirilmeli. Sayım alanları toplanabilir; yüzdeler ve per-90 değerler doğrudan toplanmaz/aritmetik ortalamayla birleştirilmez.
5. Kaleci alanlarının saha oyuncularında boş olması yapısal eksikliktir. Bütün sütunları aynı biçimde doldurmak veya boş kaleci alanı nedeniyle saha oyuncularını silmek doğru olmaz.
6. Sonekli alanlar, toplamlar ve zaten per-90 olan alanlar açık sözlüğe eşlenmeli. Bir metriği ikinci kez 90 dakikaya bölmekten kaçınılmalı. Birbirini tekrar eden sütunlar modele ayrı kanıt olarak verilmemeli.

## Tamamlayıcı ve alternatif kaynaklar

### A. Transfermarkt tabanlı veri — bütçe ve pozisyon için tamamlayıcı

[Kaggle veri seti](https://www.kaggle.com/datasets/davidcariboo/player-scores) ve [yayımlayıcının deposu](https://github.com/dcaribou/transfermarkt-datasets), oyuncu kimlikleri/profilleri ve tarihsel piyasa değeri tabloları tanımlıyor. Kaynak bütçe ve ayrıntılı mevki için eşleme adayıdır; maaş veya her oyuncunun gerçek transfer bedeli bulunduğu varsayılmayacak. Piyasa değeri, transfer bedelinin yerine açıklamasız kullanılmaz.

Önemli güncellik sınırı: [yayımlayıcının durum duyurusu](https://github.com/dcaribou/transfermarkt-datasets/discussions/383), güncellemelerin durduğunu; piyasa değeri kayıtlarının 12 Haziran 2026 sonrasını, oyuncu kadrolarının ise 2026/27 sezonunu kapsamadığını belirtiyor. Bu nedenle tarihsel deneylerde kullanılabilir; canlı 2026/27 bütçe kaynağı gibi sunulmamalı.

Bu araştırmada yaklaşık 915 MB olarak listelenen bütün veri paketi indirilmedi. Metaveri ve yayımlayıcı belgeleri incelendi; eşleme başarısı veya seçilen tarihte tüm adayların maliyetinin bulunması henüz doğrulanmadı. Uygulamadan önce yalnız gerekli oyuncu ve tarihsel değer tabloları incelenecek.

### B. FBref 2017–2024 — zaman içi doğrulama için aday

[Veri seti](https://www.kaggle.com/datasets/akshankrithick/fbref-2017-2024-for-europes-top-5-leagues), v2 arşivinde 2017/18–2023/24 için yedi CSV içeriyor. Dosya şemaları okundu: her dosyada 65 sütun, toplam 18.243 kayıt var. xG, pas/taşıma, savunma ve benzeri metrikler içeren sütun adları mevcut.

Ön incelemede bir etiket sorunu bulundu: `Avg Mins per Match` alanında Harry Kane 2023/24 için 2.839, Erling Haaland için 2.552 değeri var. Bunlar maç başına ortalama dakika olamaz; gol ve gol/90 ilişkisiyle birlikte **toplam dakika gibi** davranıyor. Bu yorum doğrulanmadan alan adı esas alınarak dönüşüm yapılmamalı. Ayrıca benzer adların aynı metriği temsil edip etmediği incelenmeli.

Bu kaynak çok sezonlu doğrulama için umut verici ancak henüz tam kalite denetiminden geçmiş birleştirilmiş eğitim verisi değil. Temel temizleme/kimlik ve tanım kontrolünden sonra eski sezonlarda geliştirme, sonraki sezonda değerlendirme yapılabilir.

### C. StatsBomb Open Data — olay düzeyinde çalışma için

[Resmî kaynak](https://github.com/hudl/open-data) olay, kadro ve maç dosyaları sağlar. Önceki pilotumuz burada korunuyor. Konum/aksiyon bağlamıyla çalışma istenirse daha uygun; ancak sezonluk Kaggle tablolarından daha fazla işleme ve süre hesabı gerektirir. İki kaynağın farklı sezon/oyuncu havuzları doğrudan birleştirilmiş tek örneklem gibi kullanılmayacak.

## Önerilen seçim ve sıradaki iş

1. **Ana uygulama:** 2024/25 kapsamlı dosyasıyla oyuncu profili, benzerlik ve kadro modelini kur.
2. **Maliyet:** eşleşme ve tarih kapsamı yeterliyse tarihsel Transfermarkt piyasa değerini açık etiketli bütçe göstergesi yap; aksi durumda senaryo maliyeti kullan.
3. **Sezon karşılaştırması:** 2025/26'yı yalnız ortak temel metrik modelinde değerlendir. Gelişmiş model için geçmiş sezon arşivini kalite denetiminden sonra kullan.
4. **Güncel görünüm:** 2026/27'yi “13 Ekim 2026 sürümü / devam eden sezon” olarak ayrı sun.
5. **Olay verisi:** araştırma soruları gerektirmedikçe StatsBomb'u çekirdeğe zorunlu ekleme.

Sıradaki teknik iş, Kaggle ana rotasında sütun sözlüğü ve oyuncu–kulüp–sezon tablosu kurmak; toplam/per-90 alanları, mevki granülerliği ve oyuncu eşleme kurallarını doğrulamak. Başlangıçtaki olaydan dakika hesabı bu rotanın ön koşulu değildir. Veri seçimi halen araştırma önerisi durumundadır; deney yapılandırması ve ham kaynaklar sessizce değiştirilmedi.

## Kullanım koşulları kaydı

Gönderdiğin üç bağlantıda Kaggle API `MIT` etiketi bildiriyor; geçmiş sezon arşivi de `MIT`, Transfermarkt veri seti `CC0: Public Domain` olarak listeleniyor. Bunlar yayımlayıcı etiketleridir. Tezde FBref/orijinal kaynak ve Kaggle hazırlayıcısı birlikte belirtilmeli; kamuya açık web üzerinden dosya yeniden dağıtımı, kaynak koşulları incelenerek kararlaştırılmalı. API etiketi tüm özgün veri haklarının bağımsız olarak doğrulandığı anlamına gelmez.
