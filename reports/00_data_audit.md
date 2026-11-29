# İlk veri fizibilite raporu

Üretim zamanı (UTC): 2026-10-18T14:49:19+00:00

Kaynak: [StatsBomb Open Data](https://github.com/hudl/open-data).
Sabit commit: `4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`.

Sezon: **Premier League 2015/2016**.

## Ölçülen kapsam

| Ölçüm | Değer |
| --- | --- |
| Maç listesi | 380 / beklenen 380 |
| Takım sayısı | 20 / beklenen 20 |
| Takım başına maç, en az / en çok | 38 / 38 |
| Yinelenen maç kimliği | 0 |
| Yinelenen ev sahibi-deplasman çifti | 0 |
| Tarih aralığı | 2015-08-08 — 2016-05-17 |
| Maç listesi kapsam kontrolü | GEÇTİ |
| Bu çalıştırmada olay/kadro denetlenen maç | 2 / 380 |

## Örnek olay/kadro dosyaları

| Maç ID | Olay | Olayda oyuncu | Kadroda oyuncu | xG bulunan şut |
| --- | --- | --- | --- | --- |
| 3754097 | 3780 | 28 | 36 | 18 |
| 3754128 | 3711 | 28 | 36 | 19 |

## Yorum ve sonraki adım

Bu çalışma gerçek kaynak dosyalarının indirilmesi ve ön denetimidir. Maç listesinin kapsam kontrolü, bütün sezonun olay/kadro dosyalarının eksiksiz ve hatasız olduğunu kanıtlamaz.

Oynama süresi, özellik tablosu, maliyet verisi, kümeleme, benzerlik ve optimizasyon henüz üretilmedi. xG varsa sağlayıcının metriğidir; bu projede eğitilmiş bir xG modeli değildir.

Sonraki adım: iki maçta süre/özellik hesabını elle doğrulamak; ardından tüm sezonu indirip eksik olay, kadro ve süre kapsamını raporlamak.

Ham verinin yeniden dağıtımı ve web yayını için kaynak koşulları ayrıca değerlendirilecek. README ve kaynak lisansına veri stratejisi belgesinden erişilebilir.
