# Sekiz sezon veri hazırlama raporu

Bu rapor sabit kaynak arşivlerinden hesaplandı. Model eğitimi veya maliyet eşlemesi yapılmadı.

Ham kulüp-sezon kaydı: **21,097**. Lig bazında birleştirilmiş oyuncu-sezon profili: **20,575**.

Model dakika eşiği: **600**. Düşük dakika kayıtları korunur; uygunluk bayrağıyla ayrılır.

| Sezon | Kaynak kaydı | Lig-sezon profili | Eşiği sağlayan profil | Saha oyuncusu model adayı | İnceleme gereken kaynak kaydı |
| --- | --- | --- | --- | --- | --- |
| 2017/2018 | 2549 | 2481 | 1848 | 1718 | 1 |
| 2018/2019 | 2503 | 2447 | 1832 | 1699 | 0 |
| 2019/2020 | 2558 | 2492 | 1820 | 1697 | 0 |
| 2020/2021 | 2634 | 2579 | 1869 | 1740 | 0 |
| 2021/2022 | 2689 | 2635 | 1887 | 1752 | 0 |
| 2022/2023 | 2687 | 2609 | 1886 | 1747 | 0 |
| 2023/2024 | 2623 | 2559 | 1834 | 1704 | 0 |
| 2024/2025 | 2854 | 2773 | 1842 | 1705 | 0 |

## Uygulanan kurallar

- Geçmiş arşivdeki Avg Mins per Match alanı toplam dakika olarak eşlendi; kaynak gol/90 ve asist/90 değerleriyle satır bazında tutarlılığı sınandı.
- Toplamlar toplanır; oranlar ve per-90 metrikler toplam dakika/denemelerden yeniden hesaplanır. Eksik parçalı toplamlar sıfır doldurulmaz.
- Kulüp kayıtları korunur. Aynı geçici oyuncu kimliği, lig ve sezon içindeki kulüp kayıtları ayrıca birleştirilir. Farklı ligler ayrı profil kalır.
- Kaleciye ait metriklerin saha oyuncularındaki yapısal sıfırları uygulanamaz olarak boş bırakılır.
- Oyuncu kimlikleri ad/doğum yılıyla kurulmuş geçici bağlantılardır. Aksan farklılıkları otomatik birleştirilmez; eksik doğum yılı kayıtları sezonlar arasında bağlanmaz.
- Geçersiz süre veya hesap tutarsızlığı olan kayıtlar silinmez; incelemeye ayrılır ve model uygunluğu kapatılır.

## İnceleme ve sınırlılıklar

Temel kalite sorunu bulunan kaynak kaydı: **1**. Eksik doğum yılı kaydı: **8**. Otomatik birleştirilmeyen aksan varyant grubu: **0**.

Aritmetik kontroller, kaynağın tüm ölçüm tanımlarını veya kimlik doğruluğunu bağımsız olarak kanıtlamaz. Eski arşivde kayıp değerlerin önceden sıfır doldurulmuş olma ihtimali kaynak yeniden denetimi olmadan giderilemez. Mevki granülerliği eski/yeni kaynaklar arasında farklıdır. Sadece GK/DF/MF/FW aileleri kullanılır.

## Üretilen dosyalar

- data/processed/football.sqlite: player_club_seasons tablosunda kaynağa izlenebilir kulüp kayıtları; player_seasons tablosunda lig-sezon profilleri ve tekrar hesaplanan oranlar. Liste alanları JSON metni olarak tutulur.
- data/processed/players_latest.json: son sezonun web uygulamasına aktarılabilecek verisi; model ve maliyet durumu açık.
- reports/player_seasons_quality.json: kaynak/çıktı hash'leri, sürümler, kapsam ve sorunlar.
- reports/identity_review.json: eksik doğum yılı ve aksan eşleme adayları.

## Sıradaki adım

Önce inceleme gereken kayıtları ve oyuncu bağlantılarını kontrol et; ardından oyuncu keşif/detay ekranını son sezon JSON verisine bağla. Tahmin için sezon bazında ayrılmış, oyuncu bağlantısı denetlenmiş ayrı deney tablosu kurulacak. Bu çıktı henüz eğitim/test ayrımı veya ekonomik değer tablosu değildir.
