# 1. Tez kapsamı ve araştırma soruları

Durum: başlangıç kapsamı. Aktif gözlem birimi Kaggle arşivlerinden birleştirilmiş oyuncu–lig–sezon profilidir; aşağıdaki oyuncu-maç tasarımı önceki olay verisi rotasına aittir. Matematiksel katkı ve başlatılan ilk model deneyi [güncel protokolde](11_tez_katkisi_ve_deney_protokolu.md) kayıtlıdır. Bölüm, teslim takvimi ve danışman geri bildirimine göre güncellenecek.

## Başlık ve problem

**Futbol Analitiği İçin Yapay Zekâ Tabanlı Karar Destek Sistemi Tasarımı**

Kulüp yöneticisi/gözlemci, istatistikleri benzer olan oyuncular arasından oyun tarzına ve bütçesine uygun adaylar seçmek ister. Sadece gol/asist sıralaması farklı mevkileri karşılaştırmaya yetmez; tek tek iyi oyuncuları seçmek de toplam bütçe ve kadro gereksinimlerini sağlayan bir çözüm üretmeyebilir.

Bu çalışmada gözlem birimi önce **oyuncu-maç**, karar birimi **belirli tarihteki oyuncu profili**, optimizasyon birimi **oyuncu-slot ataması** olacak. Sistem nihai transfer kararını kullanıcıya bırakacak.

## Araştırma soruları

| Kod | Soru | Deney veya kanıt |
| --- | --- | --- |
| AS1 | Etkinlik verisinden yorumlanabilir ve kararlı oyuncu profilleri üretilebilir mi? | Küme merkezleri, silhouette ve yeniden örnekleme kararlılığı; varsa alan uzmanı yorumu |
| AS2 | Özellik benzerliği, kaba mevki eşleşmesinin ötesinde hangi adayları getiriyor? | Aynı aday havuzunda ilk k sonuçların özellik farkları, zaman içi liste kararlılığı ve örnek vaka değerlendirmesi |
| AS3 | Bütçe ve mevki kısıtlı model, aynı koşullardaki basit seçim yöntemine göre nasıl bir sonuç veriyor? | Uygunluk, amaç puanı, maliyet, çözüm süresi ve varsa optimalite açığı |
| AS4 | Bütçe, puan ağırlığı ve veri belirsizliği değiştiğinde karar ne kadar değişiyor? | Bütçe-puan eğrisi, seçilen oyuncu değişimi, senaryo tekrarları |
| AS5 — ek | Sonuçlara bağlı doğal dil açıklamaları sayısal doğruluğu koruyor mu? | Önceden hazırlanmış sorularda hesapla tutarlılık ve kaynak izlenebilirliği |

AS1–AS4 çekirdek kapsamdır. AS5 yeterli zaman varsa yapılır. “Daha iyi” sonucu önceden kabul edilmez; başarısız veya eşdeğer sonuç da raporlanır. Puanın optimizasyonla artması, gerçek maç başarısının arttığını tek başına göstermez.

## Zorunlu teslimler

1. Kaynak sürümü sabitlenmiş ve kalite raporu bulunan gerçek maç verisi.
2. Dakikaya göre normalize edilen, eksik değerleri açık oyuncu özellik tablosu.
3. Referans performans puanı, profil keşfi ve benzer oyuncu araması.
4. Bütçe, 11 kişilik kadro ve slot/mevki gereksinimlerini birlikte sağlayan matematiksel model.
5. Aynı veride referans karşılaştırmaları, bütçe ve ağırlık duyarlılığı.
6. Oyuncu arama, profil karşılaştırma, senaryo oluşturma ve kadro sonucu web ekranları.
7. Yöntem, deney, sınırlılık ve yeniden çalıştırma talimatlarını içeren tez.

## Ek olarak önerilenler

- **Kaynak izi:** her sonuçta veri sürümü, karar tarihi, maliyet türü ve model ayarları.
- **Duyarlılık analizi:** tek bir “en iyi kadro” yerine koşullara bağlı değişimlerin sunulması.
- **Düşük dakika uyarısı:** az gözlemli oyuncuların yüksek per-90 değerlerle aşırı öne çıkmasını görünür kılma.
- **Çözümsüz senaryo açıklaması:** örneğin uygun kaleci veya yeterli bütçe olmadığında gerekçeyi sunma.
- **Karar açıklaması:** seçilen oyuncunun rolü, katkı puanı, maliyeti ve alternatifle farkı.

Bunlar çekirdeği güçlendirir ve önerilen planın içindedir. Kullanıcı hesabı, canlı maç, sakatlık tahmini, görsel video analizi, gerçek zamanlı veri, mobil uygulama ve otomatik transfer bedeli tahmini başlangıç kapsamı dışındadır.

## Katkı nasıl ifade edilecek?

Önerilen katkı, mevcut analitik yöntemlerle matematiksel optimizasyonu bir veri hattında birleştiren ve sonuçlarını karşılaştırmalı deneylerle değerlendiren bir karar destek tasarımıdır. Yeni bir kümeleme algoritması, evrensel oyuncu kalitesi veya ekonomik değerin kesin tahmini iddia edilmeyecek. Kapsamın lisans tezi için yeterliliği danışman/bölüm ölçütleriyle netleşecek.

## Tamamlanma tanımı

Bir kullanıcı sabit veri sürümünde aday havuzunu açabildiğinde, bir oyuncuya benzer alternatifleri inceleyebildiğinde, bütçe ve diziliş girip kısıtları doğrulanmış kadro üretebildiğinde ve aynı senaryoyu tekrar çalıştırıp aynı ayarlarla izleyebildiğinde uygulama çekirdeği tamamlanır. Tez tamamlanması için ayrıca gerçek deney sonuçları, karşılaştırmalar ve üniversite biçimine uygun yazım gerekir.
