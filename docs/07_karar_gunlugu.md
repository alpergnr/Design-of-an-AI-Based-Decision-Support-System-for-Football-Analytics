# 7. Karar günlüğü

Başlangıç tarihi: 18 Ekim 2026. “Geçici” kararlar veri ve danışman geri bildirimiyle değişebilir. Her değişiklik gerekçesiyle kayıtlanır.

| Kod | Karar | Durum | Gerekçe / yeniden değerlendirme koşulu |
| --- | --- | --- | --- |
| K01 | Kullanıcının e-postasındaki tez başlığı korunacak | Başlangıç | Danışman yeni ad/odak isterse güncelle |
| K02 | Önce plan ve veri fizibilitesi, sonra analitik ve web | Kabul | Kullanıcının adım adım ilerleme isteği |
| K03 | Ücretsiz veri ve yerel geliştirme | Geçici | Bütçe ve kurum erişimi henüz bilinmiyor |
| K04 | StatsBomb Premier League 2015/16, 2/27 | Ön fizibilitede uygun | 380 maç, 20 takım ve takım başına 38 maç ölçüldü; iki maçın olay/kadro dosyaları denetlendi. Tüm sezon olay kalitesi sonraki aşamada |
| K05 | Ham veri commit ve checksum ile sabitlenecek | Kabul | Deneylerin kaynağı tekrar bulunabilsin |
| K06 | Kümeleme çıktısı “istatistiksel profil” olarak adlandırılacak | Kabul | Uzman etiketleri olmadan gerçek rol doğruluğu iddiası kurulamaz |
| K07 | Maliyet verisi ayrı; başlangıçta açık senaryo | Geçici | Kaynak maç istatistiği ile transfer maliyeti aynı veri değil |
| K08 | İlk optimizasyon 11 kişilik, slot atamalı | Başlangıç | Mevki ve bütçe gereksinimlerini uygulanabilir kapsamda karşılar |
| K09 | LLM çekirdek hesaptan sonra, isteğe bağlı | Başlangıç | Sayısal hesap/deneylerin önce doğrulanması gerekir |
| K10 | Tez metni için DD-050 kılavuzu referans | Güncellendi | Kullanıcı YTÜ Matematik Mühendisliği 06.01.2017 revizyonlu hazırlama esaslarını paylaştı; metni okundu, biçim notları kaydedildi |
| K11 | Yeni algoritma veya gerçek saha başarısı iddiası kurulmayacak | Kabul | Katkı tasarım ve ölçülmüş deney üzerinden tanımlanacak |
| K12 | Ana analiz için Kaggle 2024/25 kapsamlı dosyası | Yeni öneri | Kullanıcının üç bağlantısı indirildi; 2024/25'te 267, sonraki sezonlarda 102 sütun ölçüldü. Kaynak seçimi raporu yazıldı; pilot yapılandırma korunur |
| K13 | Kaggle rotasında oyuncu–kulüp–lig–sezon tablosu ve sezonlar arası değerlendirme | Koşullu | Sezonluk özetlerden maç içi zaman bölmesi veya olay koordinatı üretilemez |
| K14 | Transfermarkt verisi tarihsel maliyet/pozisyon adayı | Araştırıldı, eşleme bekliyor | Yayımlayıcı güncellemeleri durdurmuş; güncel 2026/27 kaynağı varsayılmayacak |
| K15 | Önce veri kaynaklarını bildir, sonra web uygulamasını geliştir; tam tezi ardından yaz | Kullanıcı talebi | Web öncelikli plan eklendi; kaynak/deney kayıtları geliştirme sırasında tutulacak |
| K16 | 2017/18–2024/25 çok sezonlu performans verisi ana kaynak olacak | Kullanıcı onayı, uygulandı | Sekiz sezon ortak yapıya dönüştürüldü; K12'deki tek sezon önceliği genişletildi |
| K17 | Veriyi SQLite ve JSON olarak sakla; kaynak kulüp kayıtlarını koru | Uygulandı | Ek paket gerektirmeyen veri hattı; ham kayıtlar ayrı, lig-sezon toplamları ayrı; oranlar yeniden hesaplanır |
| K18 | Oyuncu ID'leri doğrulamaya kadar geçici ad/doğum yılı bağlantıları | Uygulandı | Eksik doğum yılı otomatik bağlanmaz; bağımsız kimlik doğrulaması tamamlanmadı |
| K19 | Güncel uygulama için 2026/27 istatistik ve doğrulanmış son piyasa değeri | Kullanıcı düzeltmesi, aktif | Tarihsel 2024/25 prototipi güncel uygulamanın yerine geçmez; localhost tercihi sürer |
| K20 | player-scores v679'u kimlik ve tarihsel fiyat arşivi olarak kullan | Doğrudan Kaggle dosyalarıyla denetlendi | Önceki R2 içeriğiyle birebir aynı; son değer 12 Haziran 2026. 2026/27 anahtarlarının %80,41'i tekil tam eşleşti; kimlik/fiyat yenileme kuyruğu hazır, güncel fiyat kapsamı henüz doğrulanmadı |
| K21 | v2 nokta modeli dondurulur; yalnız aralık yöntemi değiştirilir | Kabul, 29 Kasım 2026 | Aralık seçiminin nokta modelini etkilememesi ve deneyin ayrıştırılabilmesi için |
| K22 | Aralık yöntemi kalibrasyon içi geriye dönük testle seçilir (kapsam ≥ %88, en düşük Winkler) | Uygulandı | Son test seçimde kullanılmadı; CQR seçildi |
| K23 | Alt rol = kaynak etiketi; yoksa olasılıklı sınıflandırıcı tahmini (≈) | Uygulandı | Etiket tarihsiz anlık görüntüdür; geriye dönük kullanımda sınırlılık olarak yazıldı |
| K24 | Kadro bütçesi Bertsimas–Sim Γ-robust; sapma = CQR üst sınırı − öngörü | Uygulandı | Geriye dönük testte Γ=2 aşımı belirgin düşürdü; web varsayılanı Γ=2 |
| K25 | Teslim: YTÜ akademik takvimine göre birinci dönem sonu; ara rapor istenmiyor | Kullanıcı bilgisi | Tez taslağı doğrudan tam metin olarak geliştirilecek |

## Açık bilgiler

- Verilen DD-050 kılavuzuna ek güncel danışman biçim tercihleri varsa bunlar.
- Teslim tarihi, haftalık kapasite ve danışman geri dönüşü.
- Python/web deneyimi ve varsa başka ekip üyesi.
- Veri erişimi, bütçe ve hedef gösterim biçimi (yerel / internette).
- Gerçek maliyet verisi bulunabilirliği.

Bu bilgiler gelene kadar ilgili taslak kararlar kesinleşmiş sayılmaz; bağımsız açık veri çalışması devam edebilir.
