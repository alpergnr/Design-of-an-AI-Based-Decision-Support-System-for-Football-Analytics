# 5. Web uygulaması ve teknik mimari

Durum: uygulama planı. Bu başlangıç paketinde web ekranları veya servisler henüz çalıştırılmadı/yayımlanmadı.

## Kullanıcı akışı ve ekranlar

| Ekran | Kullanıcı işi | Gösterilecekler ve kabul ölçütü |
| --- | --- | --- |
| Genel görünüm | Veri kapsamını ve mevcut modelleri anla | Lig/sezon, karar tarihi, gözlenen maç/oyuncu sayısı, kaynak ve sınırlılıklar |
| Oyuncu keşfi | Aday havuzunu daralt | Ad, takım, mevki ailesi, dakika ve maliyet filtresi; eksik veri göstergesi |
| Oyuncu detayı | Profili ve alternatifleri incele | Per-90 değerler, örnek sayısı, betimleyici profil ve ilk k benzer oyuncu |
| Karşılaştırma | İki/üç adayın farkını gör | Aynı ölçekli metrik tablosu, radar/çubuk grafik, dakika ve maliyet türü |
| Kadro senaryosu | Bütçe ve slotları belirle | Diziliş, maliyet birimi, bütçe, uygun adaylar ve isteğe bağlı yaş kısıtı |
| Kadro sonucu | Seçimi ve alternatif senaryoları değerlendir | Saha yerleşimi, oyuncu listesi, toplam maliyet/puan, kalan bütçe, çözüm durumu |
| Deney karşılaştırması | Bütçe artınca değişimi gör | Ortak koşullarda puan-bütçe eğrisi, değişen oyuncular ve referans sonuçları |

Ekranlar Türkçe olacak. “Veri tarihi”, “senaryo maliyeti” ve düşük dakika bilgisi sonuçla birlikte görünür. Saha görseli, sayısal sonuçlara yardımcı olur; seçilen rol veya optimum hakkında fazladan iddia taşımaz.

## İlk teknik tercih

Analiz için Python; tablo işleme için pandas/NumPy; profil/benzerlik için scikit-learn; optimizasyon için SciPy MILP adayları. Web arayüzü için [React/TypeScript](https://react.dev/learn/creating-a-react-app), Python hesaplarını çağıran servis için [FastAPI](https://fastapi.tiangolo.com/deployment/) düşünülecek. Bunlar plan tercihidir; bağımlılıklar ilgili aşamada küçük bir kurulumla sınanıp çalışan sürümler kilitlenecek. İlk veri betiği bunları gerektirmez.

Öncelik aynı bilgisayarda uçtan uca çalışan sürümdür. İlk gösterimde yerel Python servisi analiz/optimizasyon çalıştırır; derlenmiş web arayüzü aynı origin üzerinden sunulabilir. Böylece iki farklı hesaplama uygulaması yazmak gerekmez.

```mermaid
flowchart TD
    A[Sabit gerçek olay ve kadro verisi] --> B[Temizleme ve süre hesabı]
    B --> C[Oyuncu özellikleri ve veri kalite raporu]
    C --> D[Profil ve benzerlik modeli]
    C --> E[Slot performans puanları]
    F[Tarihli maliyet veya açık senaryo] --> G[Kadro optimizasyonu]
    E --> G
    D --> H[Python uygulama servisi]
    G --> H
    H --> I[Web arayüzü]
    H --> J[CSV ve deney kaydı]
    H --> K[İsteğe bağlı doğal dil açıklaması]
```

## Dağıtım kararı

Web arayüzünün internette açılması ile Python çözücünün internette çalışması ayrı ihtiyaçlardır. Sites ile yayın seçilirse ön yüz orada sunulabilir; Python/SciPy hesabı için erişilebilir bir HTTPS arka uç veya farklı bir çözücü entegrasyonu gerekir. Sites'ın Worker ortamına mevcut Python sürecini aynen taşımayı varsaymayacağız. Mimari kararı Aşama 6 başında hosting koşulları ve bütçeye göre kesinleşir.

Statik bir gösterim, önceden hesaplanan senaryoları gösterebilir; böyle bir sürümde girilen her yeni bütçenin canlı optimize edildiği izlenimi verilmeyecek. Kullanıcının bütçeyle yeniden hesaplama yapabildiği yerel uygulama, çekirdeğin kabul ölçütüdür. İnternetten canlı hesaplama ayrı dağıtım doğrulaması gerektirir.

## Planlanan servis sözleşmeleri

| İşlem | Girdi | Çıktı |
| --- | --- | --- |
| `GET /api/dataset` | Yok | Kapsam, kaynak commit'i, veri tarihi, model sürümü |
| `GET /api/players` | Mevki, dakika, takım, arama ve sayfalama | Filtreli adaylar ve eksiklik bilgisi |
| `GET /api/players/{id}` | Kaynak oyuncu ID'si, profil tarihi | Özellikler, örnek sayısı, profil ve maliyet bilgisi |
| `GET /api/players/{id}/similar` | k, uygun aday ailesi ve filtreler | Uzaklık/benzerlik ve aynı ölçekte özellik farkları |
| `POST /api/optimize` | Bütçe, maliyet senaryosu, slotlar ve filtreler | Kadro veya açık başarısızlık; amaç, maliyet, durum ve süre |
| `GET /api/runs/{run_id}` | Çalıştırma ID'si | Kaydedilmiş parametre ve hesap sonuçları |
| `POST /api/explain` — ek | Doğrulanmış çalışma ID'si ve kullanıcı sorusu | Sonuçlara bağlı açıklama ve kullanılan kayıtlar |

Karar tarihi her profil/sonuç sorgusunda veri sürümüyle birlikte belirlenir; istemci görüntülediği veriyi farkında olmadan başka sürüme karıştırmaz. Aynı oyuncunun farklı sezon kayıtları ID + kapsam anahtarıyla ayrılır.

## Doğal dil katmanı

Örnek soru: “Bu oyuncuya benzer, aynı slotta oynayabilen ve maliyeti daha düşük üç aday göster.”

İlk sürümde filtre/arama ve şablon açıklama yeterlidir. LLM eklenirse yalnız tanımlı araçları çağırır; benzerlik, bütçe ve kadroyu hesap katmanı üretir. Serbest SQL veya modelin ürettiği sayılar doğrudan kullanılmaz. API anahtarları sunucuda tutulur. Ücretli hizmet çekirdek kullanım için şart yapılmaz. Veri dışındaki sakatlık, sözleşme veya karakter bilgileri üretilmez.

## Kullanılabilirlik ve hata durumları

- Bütçe birimi ve maliyet türü formda açık görünür.
- Filtre sonrası havuz yetersizse kaç uygun aday kaldığı gösterilir.
- Eksik maliyet sıfır kabul edilmez; eksik puan/maliyet ayrı bildirilir.
- Çözümsüz, süre aşımı, geçerli fakat optimumu kanıtlanmamış çözüm ve optimum durumları ayrılır.
- Mobilde tablo yatay kayabilir; filtreler ve sonuçlar klavyeyle kullanılabilir.
- CSV dışa aktarma veri sürümü ve maliyet türünü içerir; açıklamalar hesap kaydına bağlıdır.
