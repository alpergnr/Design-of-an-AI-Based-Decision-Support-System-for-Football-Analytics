# 3. Veri stratejisi ve kullanım sınırları

Kaynak erişimi başlangıçta **18 Ekim 2026** tarihinde kontrol edildi. Canlı kaynağın sürümü `data/source_lock.json` ile sabitlenir. Ölçülen durum `reports/00_data_audit.md` içinde yer alır.

**Aktif rota güncellemesi:** kullanıcı 2017/18–2024/25 çok sezonlu performans arşivini ana kaynak olarak onayladı. Sekiz sezonun veri hazırlama hattı çalışıyor; kaynak ve sütun hash'leri `config/player_seasons.json` içinde sabit. `data/source_lock.json` yalnız korunan StatsBomb pilotuna aittir. Güncel ölçümler [sekiz sezon raporunda](../reports/02_player_seasons_quality.md), aktif tablolar [ortak veri sözleşmesinde](10_ortak_veri_sozlesmesi.md) yer alır. Aşağıdaki önceki öneriler karar geçmişi olarak korunur.

## Kullanıcının önerdiği kaynaklarla güncelleme

18 Ekim 2026 tarihli [karşılaştırmalı inceleme](../reports/01_dataset_comparison.md), üç Kaggle veri setinin gerçek CSV'lerini değerlendirdi. **Yeni ana kaynak önerisi 2024/25 kapsamlı Kaggle dosyasıdır**; 2025/26 ve 2026/27 aynı gelişmiş alanları içermiyor. Maliyet için tarihsel Transfermarkt verisi, zaman içi değerlendirme için 2017/18–2023/24 arşivi tamamlayıcı adaylardır. Ayrıntı, sürüm ve ölçümler rapordadır. Bu bir kaynak seçimi önerisidir; aşağıdaki olay verisi pilotunun çalışan yapılandırması korunur.

Kaggle rotasında gözlem birimi oyuncu–kulüp–lig–sezon olur. Oyuncu-maç tablosu ve olaydan dakika hesabı bu dosyalardan üretilemez. Sezon içi tarih bölmesi yerine uygun ortak özelliklerle sezonlar arası protokol gerekir. Ayrıntılı CB/FB/W/ST slotları için ek mevki verisi gerekir; mevcut Pos alanı daha kabadır.

## İlk açık veri pilotu

[StatsBomb Open Data](https://github.com/hudl/open-data), yarışma/sezon kataloğu, maç, olay ve kadro JSON dosyaları sağlar. Başlangıç adayı **Premier League 2015/16**, `competition_id=2`, `season_id=27` olarak seçildi. Tam lig varsayımı, maç listesi ve takım bazında sayımla ayrıca denetlenecek. Güncel oyuncu piyasasını temsil ettiği iddia edilmeyen tarihsel bir yöntem çalışması yapılacak.

İndirme betiği önce iki maçta veri biçimini sınar. Tam sezon işleme başlamadan önce bütün gerekli olay/kadro dosyalarının mevcudiyeti kontrol edilir. Kaynakta görünen sezon adı, tek başına bütün maçların kapsandığını garanti etmez.

Alternatif: Pappalardo ve arkadaşlarının [Wyscout olay veri seti makalesi](https://doi.org/10.1038/s41597-019-0247-7) ve makalede bağlantısı bulunan [veri koleksiyonu](https://doi.org/10.6084/m9.figshare.c.4415000.v2). İlk kaynak ihtiyacı karşılamazsa dosya kapsamı ve veri lisansı ayrı incelenerek geçilir. İki sağlayıcının olay tanımları doğrudan karıştırılmaz.

## Veri katmanları

1. **Ham:** kaynağın değiştirilmemiş JSON dosyaları, commit ve checksum manifestosu.
2. **Ara:** düzleştirilmiş olaylar, takım/oyuncu kimlikleri ve oynama aralıkları.
3. **İşlenmiş:** oyuncu-maç özellikleri, karar tarihindeki oyuncu profilleri ve maliyet senaryoları.
4. **Model çıktısı:** küme, benzerlik listesi, puan, optimizasyon ve deney kayıtları.

Ham veri yerel diskte tutulur; kod, veri sözlüğü ve yeniden oluşturma talimatı sürümlenir. Ham veri ve türetilmiş dosyaların web üzerinden sunulması, ilgili kullanım koşulları değerlendirilerek kararlaştırılır.

## Gerçek performans ve maliyet ayrımı

Maç performans verisi bir transfer maliyet tablosu değildir. Şu üç kavram ayrı tutulur:

- **Piyasa değeri:** bir kaynağın tarihli değer tahmini; gerçekleşen transfer bedeli olarak kullanılmaz.
- **Transfer bedeli/maaş:** erişilebiliyorsa farklı maliyet bileşenleri; süre, para birimi ve tarih bakımından ortak tanıma dönüştürülür.
- **Senaryo maliyeti:** model davranışını araştırmak için varsayılan tutar veya boyutsuz puan. Her sonuçta bu etiket korunur.

İlk planın `cost_mode=scenario` tercihi geçici ve açık bir varsayımdır. Gerçekleşmiş bütçe avantajı veya ekonomik tasarruf bulgusu sayılmaz. Senaryo maliyetlerini doğrudan aynı performans puanından üretip sonra “fırsat oyuncusu bulduk” sonucu çıkarılmayacak. Sabitlenmiş birkaç maliyet düzeniyle duyarlılık incelenecek.

Girdi şablonu: `data/templates/player_costs.csv`. Her aday için pozitif maliyet, birim, tür, tarih ve senaryo/kaynak bilgisi gerekir. Farklı para birimleri ve tarihlerin sessizce toplanması engellenir. Eksik maliyet sıfır olarak doldurulmaz; oyuncu dışlanır veya açık maliyet varsayımı istenir.

## Veri kalitesi kontrolleri

- Maç kimliği tekilliği; doğru lig/sezon; takım başına maç kapsamı ve tarih aralığı.
- Maç bazında olay kimliği tekilliği, oyuncu/kadro bağlantısı ve gerekli alanların doluluğu.
- İlk 11, değişiklikler, kırmızı kartlar ve dönem sonlarından hesaplanan oynama süreleri. Oyuncunun son olayını oynama bitişi sayma hatasından kaçınılır.
- Bir oyuncunun transfer döneminde farklı takımlara ait kayıtlarının ayrılması; birleştirme kuralının açıklanması.
- Metrik bazında eksik kapsam: olay türü kaydedilmemişse “0 olay yaptı” sonucuna gidilmez.
- Per-90 paydası, minimum dakika filtresi ve filtre nedeniyle kaybedilen oyuncular.
- Kalecilerin saha oyuncusu profillerinden ayrılması. Başlangıçtaki kaleci puanı sınırlı metriklerle ve ayrı ölçekle ele alınır.

## Zaman ve örnekleme

Sezon toplamlarıyla tarihsel betimleme ve geleceğe dönük test ayrı protokollerdir. Sezon sonu toplamlarını kullanıp aynı sezon başında karar verilmiş gibi sunulmaz. Karar tarihi deney protokolünde sabitlenir; özellikler ve mevcutsa maliyet bilgisi yalnız o tarihte erişilebilir gözlemlerden gelir. İlk sürüm tek ligde çalışır; ligler arası standartlaştırma/transfer edilebilirlik iddiası sonraki çalışma konusudur.

## Kaynak gösterimi ve yayın

StatsBomb deposunun [README koşulları](https://github.com/hudl/open-data#terms--conditions), yayımlanan analizlerde veri kaynağının belirtilmesini ve logosunun kullanılmasını ister. Tam koşullar [LICENSE.pdf](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) dosyasındadır. Kaynak atfı ve gereken logo web/tez çıktısına ilgili koşullara uygun yerleştirilecek. “Açık veri” ifadesi bütün yeniden dağıtım veya ticari kullanım izinlerinin sınırsız olduğu anlamında kullanılmayacak. Bu başlangıç çalışmasında kamuya açık web yayını yapılmaz; yayın aşaması web geliştirme tamamlandığında ele alınır.
