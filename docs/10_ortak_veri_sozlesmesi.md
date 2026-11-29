# Ortak çok sezonlu veri sözleşmesi

Aktif şema: `player-seasons-v1`. Ana dönem **2017/18–2024/25**, beş lig. Kaynak sürümleri ve ZIP/CSV hash'leri `config/player_seasons.json`, sütun eşlemeleri `config/feature_mappings.json` içindedir. Eşleme dosyasının hash'i de sabittir.

## Tablolar ve kimlik

`data/processed/football.sqlite` üç tablo içerir:

- `player_club_seasons`: her orijinal oyuncu–kulüp–lig–sezon kaydı; kaynak dosyası/satırı ve kalite bayrakları korunur.
- `player_seasons`: geçici oyuncu kimliği + lig + sezon anahtarında birleştirilmiş profil. Farklı kulüpler liste olur, farklı ligler ayrı profil kalır.
- `dataset_metadata`: kaynaklar, yapılandırma ve işleme kodunun hash'i ile şema bilgileri.

Liste alanları SQLite içinde JSON metni olarak saklanır. `data/processed/players_latest.json`, 2024/25 sezonunun arayüze aktarılabilecek 2.773 profilini içerir.

`player_id`, normalleştirilmiş ad ve doğum yılına dayalı **geçici yerel bağlantıdır**. Sağlayıcı ID'siyle doğrulanmış değildir. Aksan farklılıkları otomatik eşlenmez. Eksik doğum yılı kayıtları ayrı tutulur ve sezonlar arasında bağlanmaz. Aynı ad/doğum yılına sahip farklı kişileri ayırmak için bağımsız kimlik denetimi gerekir.

Kulüp/sezon satırına `record_id`, birleştirilmiş profile `profile_id` verilir. Yaş ve ülke kaynak etiketleridir; ülke adları/kodları sessizce tek standarda çevrilmez. `age_reported` bugünkü yaş veya kesin doğum tarihi değildir.

## Metrikler

Temel alanlar: `minutes`, `appearances`, `goals`, `assists`, `non_penalty_goals`, `penalties_scored`, `expected_goals`, `non_penalty_xg`, `progressive_passes`, `progressive_carries`, `passes_completed`, `passes_attempted`, `key_passes`, `passes_final_third`, `passes_penalty_area`, `tackles`, `tackles_won`, `interceptions`, `clearances`, `shots`.

Kaleci alanları: `saves`, `goals_against`, `clean_sheets`. Bunlar saha oyuncularında NULL'dır; geçmiş arşivin yapısal sıfırları kaleci performansı gibi kullanılmaz.

Geçmiş arşivin `Avg Mins per Match` sütunu toplam dakika olarak eşlendi. Bu yorum tüm geçmiş satırlarda verilen gol/90 ve asist/90 alanlarıyla kontrol edildi. Kaynak xG, projede eğitilmiş bir xG modeli değildir.

Sayım ve ondalıklı toplamlar için `alan_per90 = 90 × toplam / dakika`. Pas yüzdesi `100 × tamamlanan / denenen` olarak hesaplanır. Sıfır paydada oran NULL olur. Kulüpler birleştirilirken önce toplamlar toplanır, sonra oranlar yeniden hesaplanır. Eksik parçalı toplam sıfır doldurularak eksiksiz gösterilmez.

Mevki aileleri yalnız GK/DF/MF/FW'dır. Eski kaynak tek, yeni kaynak bazen çift mevki bildirir. Birleştirmede `reported_primary_position` en yüksek süreli kaynak ana mevkiidir; gerçek mevki bazlı dakika değildir. CB/FB/W/ST uygunluğu çıkarılmaz.

## Kalite ve uygunluk alanları

- `quality_flags`: eksik doğum yılı, tutarsız süre vb.
- `core_quality_ok`: temel aritmetik/tekillik kontrolünde inceleme gerektiren hata yok.
- `meets_minutes_threshold`: başlangıç eşiği 600 dakikayı sağlıyor.
- `eligible_for_outfield_models`: temel kalite/dakika koşullarını sağlayan saha oyuncusu adayı.
- `eligible_for_temporal_linking`: temel kalite ve geçici ad/doğum yılı bağlantısı var; doğrulanmış kimlik anlamına gelmez.

İki kulüpte 400'er dakika oynayan oyuncunun aynı ligdeki 800 dakikası profil eşiğinde dikkate alınır. Düşük dakika kayıtları silinmez. Tutarsız kayıtlar korunur ve model uygunluğu kapatılır. Kaleciler ayrı modellenecek.

## Tekrar üretim ve sınırlar

`scripts/build_player_seasons.py` ek paket/ağ gerektirmeden mevcut ZIP'lerden SQLite/JSON üretir. `scripts/verify_player_seasons.py --rebuild`, çıktı hash'lerinin aynı kaldığını ve dakika, gol, asist, xG, tamamlanan/denenen pas toplamlarının orijinal CSV'lerden iki tabloya korunarak aktarıldığını kontrol eder. SQLite bütünlük kontrolü uygulanır. Kaynak/çıktı/yapılandırma/kod hash'leri ve çalışma sürümleri kalite JSON'unda kayıtlıdır.

Aritmetik kontroller, sağlayıcı ölçüm tanımlarının veya oyuncu kimliklerinin bağımsız doğrulaması değildir. Geçmiş arşivde önceden doldurulmuş olabilecek sıfırların özgün eksiklerden ayırt edilmesi henüz doğrulanmadı. Model özelliklerinin son tanımları model aşamasında dondurulacak.

Piyasa değeri/maaş/transfer bedeli, ayrıntılı taktik slotlar, eğitim/test tablosu, ölçeklenmiş özellikler, kümeler, tahminler ve kadro sonuçları bu hazırlama çıktısında yoktur. Son sezon JSON'u `model_status=not_trained`, `cost_status=not_joined` bilgisini taşır. Farklı lig profillerinin aynı oyuncuya ait olabilmesi, gelecekte kadro seçiminin tek oyuncu kısıtında dikkate alınacaktır.
