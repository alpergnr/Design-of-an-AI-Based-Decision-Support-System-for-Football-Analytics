# İlk oyuncu profili ve benzerlik deneyi

Model: `style-v1-28d8f17119af9943`. Çıktılar gerçek çalıştırmadan üretilmiştir.

Eğitim 2017/18–2022/23, model seçimi 2023/24, son değerlendirme 2024/25. Ön işleme ve modeller yalnız eğitim sezonlarına uyduruldu; son değerlendirme seçimde kullanılmadı.

20,575 profilden 13,762 saha oyuncusu profili kapsamda. Hariç tutma nedenleri: `{'below_minutes': 5757, 'not_outfield_family': 1055, 'quality_review': 1}`.

| Ana mevki | Seçilen model | k | Eğitim / doğrulama / son değerlendirme | Doğrulama silhouette | Son dönem silhouette | Bootstrap ARI ort. / en az |
| --- | --- | --- | --- | --- | --- | --- |
| DF | kmeans | 2 | 4291 / 740 / 708 | 0.2198 | 0.2380 | 0.9530 / 0.9257 |
| MF | kmeans | 2 | 3588 / 551 / 567 | 0.2434 | 0.2493 | 0.9514 / 0.9077 |
| FW | kmeans | 2 | 2474 / 413 / 430 | 0.2674 | 0.2453 | 0.9225 / 0.8507 |

## Yorum ve sınırlar

Silhouette ayrışmayı, oyuncu bazında beş bootstrap tekrarının ARI değeri atama kararlılığını ölçer. Bunlar doğruluk, başarı yüzdesi veya gerçek taktik rol etiketi değildir. K-means ve GMM adaylarının tümü `profile_candidates.csv` dosyasındadır. Yakınsama ve minimum küme boyutu kontrol edilir; son değerlendirme zayıfsa gizlenmez.

Dokuz özellik içinde ad, yaş, maliyet, gol/asist veya xG yoktur. Oranlar toplam dakikadan hesaplanır; medyan, kırpma ve ölçek eğitimden gelir. Kaynakların tarihsel sıfırları ve ölçüm tanımlarının eşdeğerliği bağımsız doğrulanmamıştır. Aynı oyuncunun sezonlar arasında tekrar gözlenmesi nedeniyle bu, görülmemiş oyuncuya genelleme deneyi değildir.

Aile içindeki yüksek/düşük etiketler standartlaştırılmış küme merkezinin betimlemesidir. Benzer adaylar aynı sezon ve ana mevki içinde Öklid uzaklığıyla bulunur; aynı kimlik çıkarılır ve adaylar oyuncuda tekilleştirilir. Mesafe transfer uygunluğu veya performans puanı değildir.

Geçmiş sezonların web atamaları eğitim döneminin bitiminde kurulan sabit modelle yapılmıştır. Bu atamalar geriye dönük betimseldir; o eski sezonun sonunda bilinenlerle verilmiş karar gibi kullanılamaz. İlk bağımsız ileri atama dönemi 2023/24'tür.

## Tekrar çalıştırma

Python 3.12 proje ortamında `scripts/train_profiles.py` çalıştırılır. Kurulan sürümler `requirements-models.lock.txt`, ayarlar `config/profile_experiment.json` içindedir. Veri/yapılandırma/kod hash'leri JSON raporunda bulunur. Model dosyaları `artifacts/profiles`, web vektörleri `apps/web/saha-analitik/dist/data/models` içindedir. Tahmin ve kadro optimizasyonu henüz bu deneye dahil değildir.
