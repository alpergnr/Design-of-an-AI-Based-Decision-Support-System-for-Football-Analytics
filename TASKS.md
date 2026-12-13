# Çalışma takibi

## Aktif öncelik — tez (Aralık 2026)

- [x] Yerel yapay zekâ asistanı (Ollama, araç çağırma, sayı/ad denetimi, bulunmayan oyuncu için model çağrılmadan yanıt).
- [x] Yeni arayüz (saha.), sağ altta sohbet düğmesi; tarihsel kadro prototipi kaldırıldı.
- [x] Oyun planı tarzına göre kadro, kimya amaçlı çok amaçlı model, sabitlenebilir oyuncular, tüm sezonlar.
- [x] 2025/26 ilk yarı gelişmiş istatistikleri ve 2025/26–2026/27 ek sezon istatistikleri (profil + asistan).
- [x] Tez `Tez/Futbol_Analitigi_Icin_Yapay_Zeka_Tabanli_Karar_Destek_Sistemi_Tasarimi.docx/.pdf` (DD-050 biçimi, tıklanabilir içindekiler, Word denklemleri).
- [ ] Tezi son değişikliklere göre güncelle (ek sezon istatistikleri, sabitlenebilir oyuncular, sezon havuzları).
- [ ] Danışman geri bildirimi.


## Aktif öncelik — tez v1 (29 Kasım 2026)

- [x] Konformal aralık deneyi: split / Mondrian / normalize / CQR (+ son 2 tarih) aynı dondurulmuş v2 modelinde karşılaştırıldı; seçim yalnız kalibrasyon içi geriye dönük testle yapıldı. CQR seçildi: son test kapsamı %85,4 → %89,1, Winkler skoru 1,361 → 1,133 (`reports/conformal_experiment.json`).
- [x] CQR aralıkları bilinen fiyatlı güncel/geriye dönük öngörülere uygulandı; v2 split aralığı `split_lower_eur/split_upper_eur` olarak korundu.
- [x] Alt roller: Transfermarkt sub_position (Haziran 2026 anlık) + eşleşmeyenler için lojistik regresyon; oyuncu gruplu ayrılmış testte makro-F1 0,735 (tam) / 0,618 (kısıtlı) (`reports/subrole_experiment.json`).
- [x] Robust (Bertsimas–Sim) alt rollü kadro MILP'i; son test tarihlerinde geriye dönük test: aşım %47,4 (Γ=0) → %11,8 (Γ=2), puan kaybı %1,5 (`reports/robust_squad_backtest.json`).
- [x] 2026/27 güncel kadro havuzu (1.049 oyuncu) ve yerel API `mode=current` bağlandı; web'de varsayılan kadro sekmesi.
- [x] Web: alt rol filtresi/rozetleri, CQR aralık etiketi, Bulgular sayfası. 93 Python / 30 web testi geçti.
- [x] İlk tez taslağı (36 sayfa, 32 kaynak) kayıtlı deney dosyalarından üretildi; yerini `reports/Tez_Taslagi.docx` aldı.
- [ ] Uyarlamalı (çevrimiçi) konformal güncelleme; manuel doğrulanmış güncel fiyatlar; tercih puanı ağırlık duyarlılığı.
- [ ] Güncel sezon için ortak özellikli benzerlik modeli.


İşaretler: `[x]` tamamlandı, `[ ]` bekliyor. Çalıştırma raporu, yazılı plandan ayrıdır.

## Aktif öncelik — güncel veriyle uygulama

- [x] Mevki ve geçmiş fiyatlı v2 protokolü sonuçlar görülmeden kaydedildi; dört mevki için ayrı adaylar, önceki iki sezon ve 90 günlük hedef kuruldu.
- [x] Defansta gol/asist/şut kullanılmadığı; karar sonrası fiyat ve sezonların girmediği testlerle doğrulandı.
- [x] Yeni son dönemde aynı 4.335 gözlemde MAE 1,794 milyon EUR, fiyatı sabit tutma 1,983 milyon EUR; dört ailede referans altında hata ölçüldü. Eski v1'in yıllık göreviyle doğrudan karşılaştırılmadı.
- [x] 2025/26 v36 eklendi: toplam 10 sezon, 26.160 kaynak kaydı ve 25.558 lig profili. Önceki dondurulmuş SQLite/kadro ve v1 ağırlıkları korundu.
- [x] 65 Python / 23 web testi, 49.986 satırın bilgi zamanı ve 2.210 güncel profilin checkpoint–web kontrolü geçti; yeniden üretim hash'leri aynı.
- [x] Dört sayfalık 5. hafta raporu, gerçek sonuçlar ve açık eksiklerle Word olarak hazırlandı; sayfalar görsel denetlendi.
- [ ] Güncel kaynak fiyatları, tarihli alt mevkiler/sözleşmeler ve eksik savunma/yaratıcılık istatistikleri tamamlandı.

### Önceki v1 denetimi ve kaynak araştırması

- [x] Arda Güler bildirimi denetlendi: v1 17,81 milyon EUR; kaynakta 5 Haziran tarihli 90 milyon EUR mevcut. Kaynak kayıtları tüm oyuncularda tahminlerden önce gösterilecek şekilde düzeltildi; tarih/güncellik uyarısı korundu.
- [x] Güçlü fiyat referansı aynı 2.046 hedefte denendi: v1 MAE 7,20 milyon EUR, önceki fiyatı sabit tutma MAE 4,76 milyon EUR. V1 ana güncel fiyat olarak onaylanmadı; deneysel sonuç ayrı duruyor.
- [x] Fiyat geçmişi ve çok sezonlu gelişim kullanan yeni model için yeni değerlendirme protokolü kuruldu ve fiyatı sabit tutma referansına karşı ölçüldü (v2).

- [x] Kullanıcının güncel sezon ve güncel piyasa değeri gereksinimi kaydedildi; tarihsel prototipin bunun yerine geçmediği belirtildi.
- [x] 2026/27 sürüm 8 (20 Ekim 2026, 2.224 kayıt) indirildi ve şema uyumluluğu incelendi.
- [x] Mevcut değer arşivinin son tarihi 12 Haziran olarak ölçüldü; güncel diye kullanılmaması kararlaştırıldı.
- [x] Üç oyuncuda ücretsiz örnek değer API'si denendi; 503 sonuçları kaydedildi.
- [x] Kullanıcının player-scores bağlantısı doğrudan Kaggle v679 dosyalarıyla denetlendi; iki CSV'nin önceki R2 arşiviyle birebir aynı olduğu doğrulandı.
- [x] 2026/27 için 2.190 geçici kimliğin 1.761'i (%80,41) tekil ad/doğum yılıyla bağlandı; kimlik haritası ve güncel fiyat kontrol kuyruğu oluşturuldu. 1.708 arşiv fiyatı güncel diye etiketlenmedi.
- [ ] Kapsamlı güncel piyasa değeri kaynağı ve güncel kulüp üyelikleri doğrulandı.
- [x] Kullanıcı kaynak değerinin eksik olduğu oyuncularda açık model tahmini + aralık gösterimini onayladı; tür/tarih sözleşmesi yazıldı.
- [x] Güncel sezon 2.210 lig profiliyle keşfe varsayılan bağlandı; dokuz sezondaki 22.785 profil kaynak/arşiv/model türüyle sayısal değer aldı.
- [x] Ortak özellikli değer modeli zaman ayrımıyla çalıştı: 13.013 eğitim, 2.164 kalibrasyon, 2.130 son değerlendirme. Ortalama mutlak hata 7,02 milyon EUR; basit referans 9,62 milyon EUR.
- [x] 52 Python / 21 web testi, 19 checkpoint–web değer kontrolü ve aynı hash'lerle yeniden üretim geçti; güncel oyuncu/karşılaştırma paneli tarayıcıda denetlendi.
- [ ] Güncel sezon için ortak özellikli tarz/benzerlik ve tercih puanı sürümü kuruldu (değer modelinden ayrı).
- [ ] Denetlenmiş güncel havuz kadro ekranına bağlandı ve varsayılan yapıldı.

## Aşama 1 — Plan ve fizibilite

- [x] Tez kapsamı, sorular ve kapsam dışı işler yazıldı.
- [x] Uyarlanabilir 12 haftalık yol haritası yazıldı.
- [x] Yöntem, optimizasyon modeli ve karşılaştırmalı deneyler tasarlandı.
- [x] Web ekranları ve analiz çekirdeğinin bağlantısı planlandı.
- [x] Veri sözlüğü, karar günlüğü, tez iskeleti ve başlangıç kaynakçası oluşturuldu.
- [x] Gerçek veri indirme/ön denetim betiği ve anlamlı çevrimdışı testler yazıldı.
- [x] Betik canlı kaynaktan çalıştırıldı: 380 maç, 20 takım, takım başına 38 maç; iki maçın olay/kadro dosyaları ön denetimden geçti.
- [x] Yedi çevrimdışı test geçti; sabit önbellekten yeniden çalıştırma doğrulandı.
- [x] Kullanıcının üç Kaggle veri seti sürüm bazında indirildi; altı CSV'nin sütun, kayıt ve eksiklikleri incelendi.
- [x] Çok sezonlu alternatifin yedi CSV şeması ve Transfermarkt kaynağının güncellik durumu araştırıldı.
- [x] Kaynak karşılaştırması ve Kaggle ana rota önerisi yazıldı: `reports/01_dataset_comparison.md`.
- [x] Kullanıcının gönderdiği YTÜ Matematik Mühendisliği DD-050 hazırlama esaslarının metni okundu; biçim notları kaydedildi.
- [x] Kullanıcının web uygulamasını önce geliştirme isteğine göre çalışma sırası güncellendi.
- [ ] Teslim tarihi, veri bütçesi ve varsa ek danışman biçim tercihleri netleşti.
- [ ] Danışman geri bildirimi kapsam kararlarına işlendi.

## Aşama 2 — Analize hazır veri

Kullanıcı çok sezonlu ana rotayı onayladı. Aktif çıktı oyuncu–kulüp–lig–sezon ve lig bazlı oyuncu-sezon tablolarıdır. StatsBomb olay/süre hesabı çekirdeğin ön koşulu değil, ayrı bir ek çalışma seçeneğidir.

- [x] Sekiz sezon kaynağı ve sütun eşlemeleri hash'lerle sabitlendi.
- [x] Toplam/per-90 ayrımı ve geçici ad/doğum yılı eşleme kuralları uygulandı; sınırlılıklar yazıldı.
- [x] 21.097 orijinal kayıt korundu; 20.575 lig-sezon profili üretildi.
- [x] Sayımlar birleştirildi, oranlar toplam pay/paydalardan yeniden hesaplandı; başlangıç dakika eşiği 600 olarak yapılandırıldı.
- [x] Bir tutarsız kayıt model kullanımından ayrıldı; eksik doğum yılı olan sekiz kayıt sezonlar arasında bağlanmadı.
- [x] SQLite, son sezon JSON'u ve kalite raporları oluşturuldu.
- [x] 22 test geçti; altı kaynak toplamı iki tabloda uzlaştırıldı ve tekrar üretimde çıktı hash'leri aynı kaldı.
- [x] Kaynaklar arası tekil tam ad/doğum yılı bağlantıları kuruldu; belirsiz/eşleşmeyen adaylar dışarıda bırakıldı ve inceleme tablosu üretildi.
- [ ] Kimlik bağlantıları bağımsız uzman/kayıt denetimiyle doğrulandı.
- [x] İlk istatistiksel profil deneyinin dokuz özelliği, eğitim/seçim/son değerlendirme ayrımı ve yöntem seçimi kuralları donduruldu.
- [x] Tarihli piyasa değeri kaynağının oyuncu eşleme ve karar tarihi kapsamı ölçüldü; güncel ayrıntılı mevki tarihsel modele taşınmadı.
- [ ] Kullanım koşulları ve yayımlanacak çıktılar belirlendi.
- [ ] Tahmin hedefi, sezon ayrımı ve geçmiş pencere karşılaştırmaları donduruldu.

## Aşama 3 — Referans modeller ve benzerlik

- [x] Mevki ailelerine göre insan ağırlıklı geçmiş yüzdelik referans tercih puanı oluşturuldu; öğrenilmiş kalite iddiası yapılmadı.
- [x] İlk profil deneyinde medyan, kırpma ve ölçekleme yalnız eğitim sezonlarına uyduruldu.
- [x] Standartlaştırılmış özelliklerle benzer oyuncu araması, kimlik tekilleştirmesi ve mesafe açıklaması çalıştı.
- [x] Düşük dakika, belirsiz kimlik ve eksik/eski maliyetlerin otomatik dışlanması denetlendi.
- [x] İlk oyuncu profili/benzerlik deney raporu ve açıklamalar yazıldı.

## Aşama 4 — Oyuncu profili keşfi

- [x] Üç ailede K-means/GMM ve 2/3/4 küme olmak üzere 18 aday karşılaştırıldı.
- [x] Doğrulama/son dönem silhouette ve oyuncu bazında beş bootstrap tekrarıyla ARI ölçüldü.
- [x] Küme etiketleri standartlaştırılmış merkezdeki ayırt edici iki özellikten üretildi.
- [x] Rol doğruluğu iddiası yapılmadan kaynak, kimlik ve ayrışma sınırlılıkları yazıldı.
- [x] Zaman ayrımlı betimsel son değerlendirmede 1.705 uygun saha oyuncusu profili raporlandı.
- [ ] Dakika, ilişkili özellikleri çıkarma ve yeniden örnekleme sayısı duyarlılıkları genişletildi.

## Aşama 5 — Kadro optimizasyonu

- [x] Girdi maliyetleri kaynak/tarih/tür alanlarıyla doğrulandı; eksikler doldurulmadı.
- [x] 11 kişilik kadro, kaba mevki uygunluğu ve hem yerel hem kaynak kimliğinde tek oyuncu modeli çalıştı.
- [x] Küçük örneklerde tam sayım ile çözüm kontrolü yapıldı.
- [x] Puan/maliyet oranlı açgözlü referans ve aynı kısıtlarda maliyet/puan karşılaştırması yapıldı.
- [x] Çözümsüzlük ve süre sınırı durumlarının API etiketleri test edildi; süre sınırındaki çözüm optimum sayılmadı.
- [x] 25/50/100 milyon EUR bütçe deneyleri ve seçilen oyuncularda Jaccard değişimi ölçüldü.
- [ ] Ağırlık, dakika ve tekil oyuncu-sezon birleştirme duyarlılığı genişletildi.
- [ ] Robust senaryolar nominal modelle karşılaştırıldı.

## Aşama 6 — Web uygulaması

- [x] Oyuncu listesi ve filtreleri gerçek işlenmiş veriyle bağlandı.
- [x] Oyuncu detayları, sekiz sezon geçmişi ve üç profil karşılaştırması tamamlandı.
- [x] Benzer adaylar ekranı gerçek model vektörlerine bağlandı; sayı/mesafe, kimlik tekilleştirmesi ve kaynak sürümü kontrolleri geçti.
- [x] Yerel senaryo formu, kadro sonucu, referans karşılaştırma ve senaryo CSV'si eklendi; API ve sayısal kontroller geçti.
- [ ] Yeni kadro ekranının tarayıcı etkileşimi ve mobil görsel QA'sı tamamlandı (URL doğrulama engeli nedeniyle bekliyor).
- [x] CSV dışa aktarma ve sonuçların kaynak sürümü eklendi.
- [x] Sekiz web testi, mobil görünüm ve boş sonuç/karşılaştırma sınırı kontrolleri geçti.
- [ ] Klavye erişimi ve veri yükleme hata/tekrar deneme durumları kapsamlı denetlendi.
- [x] İlk sürüm yerelde işlevsel olarak denetlendi ve yalnız sahibine açık yayımlandı; yayın başarı durumu doğrulandı.
- [ ] Üretimde oturum açıldıktan sonraki işlevler ayrıca denetlendi.

## Aşama 7 — İsteğe bağlı doğal dil katmanı

- [ ] Türkçe soruları sınırlı analiz araçlarına dönüştüren tasarım uygulandı.
- [ ] Sayısal iddialar hesaplanan sonuçlarla doğrulandı.
- [ ] Veri dışı sorular ve hatalı parametreler için test seti uygulandı.

## Aşama 8 — Tez ve teslim

- [ ] Başlangıç literatürü genişletildi; her kaynağın tam metni okundu ve notlandı.
- [ ] Deneyler dondurulmuş yapılandırmayla tekrar üretildi.
- [ ] Sonuç tabloları, sınırlılıklar ve katkı ölçülü biçimde yazıldı.
- [ ] Üniversite şablonuna aktarım, kaynakça ve danışman düzeltmeleri tamamlandı.
- [ ] Sunum, demo senaryosu ve yeniden çalıştırma talimatı hazırlandı.
