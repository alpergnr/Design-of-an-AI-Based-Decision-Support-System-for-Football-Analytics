# Oyuncu eşleştirme ve tarihli piyasa değeri denetimi

Havuz sürümü: `squad-v1-46afd80f485f32f9`.

Kaynaklar: hazırlayıcının açık dağıtımından 50.149 oyuncu ve 656.301 tarihli değer kaydı. Dosyalar hash ile `config/transfermarkt_sources.json` içinde sabitlendi; bu dağıtımın Kaggle v679 ile aynı olduğu varsayılmadı.

6653 yerel kimlik için durumlar: `{'unique_exact_name_birth_year': 5657, 'unmatched_exact': 974, 'ambiguous_exact': 14, 'missing_birth': 8}`. Otomatik eşleşme yalnız tekil, aksanı koruyan normalleştirilmiş ad + doğum yılıdır. Yaklaşık/aksan silinmiş ad eşlemesi yapılmadı. Bu kaynaklar arası tutarlılık kontrolüdür; bağımsız uzman tarafından doğrulanmış kimlik doğruluğu değildir.

2024/25: 2773 profilden dakika/kalite koşulunu sağlayan 1842 profil. Tarihli maliyet ve puan koşullarını geçen 1531 profil, 1517 tekil kaynak oyuncusu.

Dışlamalar: `{'quality_or_minutes': 931, 'stale_valuation': 65, 'unmatched_exact': 235, 'ambiguous_exact': 4, 'no_past_valuation': 6, 'missing_birth': 1}`. Mevki kapsamı: `{'GK': 113, 'DF': 637, 'MF': 718, 'FW': 504}`. Lig kapsamı: `{'Serie A': 336, 'La Liga': 304, 'Premier League': 336, 'Ligue 1': 269, 'Bundesliga': 286}`.

## Karar tarihi ve sınırlar

Karar tarihi 1 Temmuz 2025. Her oyuncu için bu tarih veya öncesindeki son değer seçildi; bir yıldan eski, eksik/sıfır veya aynı tarihte çelişkili son değerler kullanılmadı. Güncel oyuncu tablosundaki piyasa değeri ve mevki bu tarihsel karara taşınmadı. Mevki uygunluğu 2024/25 FBref kaba aileleridir.

Maliyet EUR cinsinden tarihli piyasa değeri göstergesidir; gerçek transfer bedeli, maaş veya kulübün oyuncuyu satmaya razı olduğu tutar değildir. Güncel transfer tavsiyesi yapılmaz. Eşleşmeyen oyuncu sıfır maliyetle veya tahmin edilen kimlikle havuza alınmaz.

Tercih puanı insan tarafından belirlenen ağırlıklarla, 2017/18–2022/23 aynı ana mevki referansındaki özellik yüzdeliklerinden hesaplanır. GK için ayrı referans puanı vardır; bu bir eğitilmiş kaleci kümesi değildir. Özellikle savunma hacmi, kurtarış ve gol yeme takım bağlamından etkilenir. Puan öğrenilmiş evrensel kalite veya gelecekteki başarı tahmini değildir.

Kimlik inceleme tablosu `identity_matching_review.csv`; maliyet/oyuncu havuzu `data/processed` içindedir. Yerel arayüz `dist/data/squad_pool.json` dosyasını kullanır. Kaynak sürüm ve kod hash'leri JSON raporundadır.
