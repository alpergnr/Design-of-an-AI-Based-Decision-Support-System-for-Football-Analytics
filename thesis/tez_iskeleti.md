# Tez yazım iskeleti

Başlık: **Futbol Analitiği İçin Yapay Zekâ Tabanlı Karar Destek Sistemi Tasarımı**

Durum: üniversite şablonu gelene kadar içerik planı. Yazar, danışman, üniversite, bölüm ve teslim tarihi henüz belirtilmedi. Tamamlanmış tez metni veya araştırma sonucu değildir.

## Ön sayfalar

Kapak, onay/etik beyan, teşekkür (gerekiyorsa), Türkçe özet, İngilizce abstract, içindekiler, şekil/tablo listeleri, kısaltmalar. Sıra ve zorunluluklar üniversite şablonuna göre düzenlenecek. Özet, yöntem ve gerçek sonuçlar kesinleşince son hâlini alacak.

## 1. Giriş

1.1 Futbol analitiğinde karar problemi ve motivasyon.
1.2 Problem tanımı: oyuncu havuzu, alternatif aday, sınırlı bütçe ve mevki gereksinimi.
1.3 Amaç, araştırma soruları ve ölçülebilir katkılar.
1.4 Kapsam, varsayımlar ve sınırlılıklar.
1.5 Tezin yapısı.

Yazım girdisi: `docs/01_tez_kapsami.md`. Arka plan iddiaları kaynaklandırılacak.

## 2. Literatür ve kavramsal çerçeve

2.1 Olay verisi ve futbol performans metrikleri.
2.2 Oyuncu değerlendirme, profil keşfi ve benzerlik.
2.3 Kadro seçimi ve matematiksel optimizasyon.
2.4 Açıklanabilir karar desteği ve varsa doğal dil arayüzleri.
2.5 Literatür karşılaştırma tablosu ve bu çalışmanın konumu.

Yazım girdisi: `docs/08_kaynaklar.md`, tam metin okuma notları. Literatürde olmayan bir boşluk bulunduğu varsayılmayacak; konum tarama sonunda yazılacak.

## 3. Problem formülasyonu ve veri

3.1 Kullanıcı senaryosu ve karar değişkenleri.
3.2 Veri kaynağı, kapsam ve sabit sürüm.
3.3 Veri temizleme, kimlikler ve oynama süresi.
3.4 Özellik türetme ve veri sözlüğü.
3.5 Maliyet verisi/senaryosu, tarih ve ekonomik yorum sınırları.
3.6 Veri kalite bulguları ve zaman ayrımı.

Beklenen tablo/şekiller: veri akışı; takım/maç kapsamı; eksik alanlar; dakika dağılımı; özellik tanımları. Kaynak olarak gerçek raporlar kullanılacak.

## 4. Yöntem ve sistem tasarımı

4.1 Referans performans puanı ve ağırlıklar.
4.2 Özellik ölçekleme ve profil keşfi.
4.3 Benzer oyuncu araması.
4.4 Slotlu kadro modelinin amaç ve kısıtları.
4.5 Deney protokolü ve karşılaştırma yöntemleri.
4.6 Web mimarisi, servisler ve açıklama katmanı.
4.7 Tekrar üretim, sürümler ve çalışma ortamı.

Yazım girdisi: yöntem/mimari belgeleri; uygulanan son kodla uyumlu hâle getirilecek.

## 5. Uygulama ve deneysel bulgular

5.1 Veri hattının çıktıları.
5.2 Profil kümeleri ve kararlılık.
5.3 Benzerlik örnekleri ve değerlendirme.
5.4 Optimizasyon/referans karşılaştırmaları.
5.5 Bütçe, ağırlık ve dakika duyarlılığı.
5.6 Web kullanım senaryosu ve varsa doğal dil doğruluğu.

Henüz doldurulmadı. Tüm tablo ve grafikler deney kayıtlarından üretilecek. Rastgele veya örnek sayılar bulgu gibi yazılmayacak.

## 6. Tartışma

Araştırma sorularını bulgularla tek tek yanıtla. Basit referansın yeterli olduğu durumları belirt. Amaç puanı ile gerçek maç başarısı farkını; eksik maliyet verisini; tek sezon/lig ve gözlenmeyen saha dışı etkenleri tartış. Uzman doğrulaması yoksa rol doğruluğu hakkında güçlü sonuç çıkarma.

## 7. Sonuç ve gelecek çalışmalar

Gerçekte tamamlanan katkıları yaz. İkinci sezon/lig, kadro etkileşimi, tarihli maliyet, ücret ve transfer yönetimi veya izleme verisi gibi genişlemeleri gerçek sonuçlardan ayır.

## Kaynakça ve ekler

Başlangıç kaynakça dosyası: `references.bib`; üniversitenin kaynak stiline göre aktarılacak.
Ekler: veri sözlüğü, kullanım senaryoları, matematiksel model, deney yapılandırmaları, kurulum ve tekrar çalıştırma yönergesi. Kod deposu ve veri atıfları, paylaşım koşulları gözetilerek verilecek.
