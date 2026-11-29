# Saha — Futbol Analitiği

**V2 ve beşinci hafta:** 10 sezon / 25.558 profil. Yeni 90 günlük değer modelleri mevki bazında ayrıdır; son fiyat ve iki önceki erişilebilir sezon kullanılır. Son testte aynı 4.335 gözlemde MAE 1,794 milyon EUR, fiyatı sabit tutma 1,983 milyon EUR. Güncel kaynak fiyatı değildir; kaynak kaydı tarihiyle önde, öngörü ayrı ayrıntıda kalır. [Rapor](../../../reports/5_hafta_ilerleme_raporu.docx) ve [deney](../../../reports/14_role_value_experiment.md).

Güncel tekrar üretim (ana proje klasöründen):

```powershell
.\.venv-models\Scripts\python.exe scripts/train_role_values.py
python scripts/export_web_data.py
.\.venv-models\Scripts\python.exe scripts/verify_role_values.py --rebuild
```

Aşağıdaki v1 komutları eski deneyi korur; güncel model için yukarıdaki v2 komutları kullanılır.

2026/27 güncel sezonu ve 2017/18–2024/25 arşivi üzerinde çalışan araştırma arayüzü. 22.785 profilin tamamında kaynak/arşiv/model türüyle değer karşılığı bulunur. Güncel 2.210 profilin değerleri şimdilik model tahminidir; güncel fiyat kaynağı doğrulanmadı. Keşif, geçmiş ve karşılaştırma; eski sezonlarda tarz/benzerlik ve tarihsel kadro modeli vardır. Kullanıcı yalnız localhost istemektedir; çevrimiçi yayın güncellenmez.

Ana proje klasöründen güncel veriyi ve değerleri tekrar üretmek için:

```powershell
python scripts/build_current_data.py
.\.venv-models\Scripts\python.exe scripts/train_market_values.py
python scripts/export_web_data.py
.\.venv-models\Scripts\python.exe scripts/verify_market_values.py --rebuild
```

Güncel kaynak kaydı `data/manual/verified_market_values.csv` sözleşmesiyle eklenebilir. Bu dosya başlangıçta yalnız başlık içerir; modele ait sayılar kaynak fiyatı sayılmaz. [Sözleşme](../../../docs/14_oyuncu_degeri_sozlesmesi.md) ve [deney](../../../reports/10_market_value_experiment.md) ayrıntıları içerir. Kaynaklar aynı kaldığında yeniden üretimde veriler ve model hash'leri eşleşti.

## Yerel çalıştırma

Arayüz için Node.js 20 veya üzeri kullanılır; ek npm paketi gerekmez. Bu klasörde:

Kadro hesabı ayrıca ana projedeki Python 3.12 `.venv-models` ortamını ve `data/processed/squad_pool_2024_2025.json` havuzunu gerektirir. Bunlar bu bilgisayarda hazırdır. `npm run dev`, arayüzü 4173, yerel hesaplama servisini 4174 portunda başlatır; mevcut uyumlu servisi yeniden kullanır. Kadro servisi yalnız loopback üzerinde dinler. Ctrl+C, bu çalıştırmanın başlattığı servisleri durdurur.

```powershell
npm run dev
```

Tarayıcıda `http://127.0.0.1:4173/` adresini aç. Terminalde Ctrl+C sunucuyu durdurur. HTML dosyasını doğrudan açmak yerine HTTP sunucusunu kullan.

```powershell
npm test
```

Testler arama, filtreleme, sayım/oran ayrımı, eksik değerler, karşılaştırma sınırı, sezon geçmişi birleştirmesi, güvenli CSV ve sekiz sezonun veri bütünlüğünü denetler.

## Özellikler

- Oyuncu/kulüp arama; sezon, lig, kaba mevki ve dakika filtreleri.
- Sıralama, sayfalama ve toplam / 90 dakika başına ölçek seçimi.
- Oyuncu detayları; gerçek gözlemlerden sezon grafiği ve erişilebilir kayıt tablosu.
- En fazla üç profil karşılaştırması; farklı sezonlar açıkça etiketlenir.
- Filtrelenen tüm sonuçları UTF-8 CSV olarak indirme.
- Veri kaynakları, sürümler, hesaplama kuralları ve kalite sınırları.
- Tarayıcıda saklanan karşılaştırma seçimleri; telefon görünümü ve klavye erişimi.
- Üç ana mevki ailesinde seçilmiş K-means profilleri, aynı sezon/mevkide beş benzer aday ve aynı lig filtresi.
- Dokuz boyutlu Öklid mesafesinin farkları; gerçek model seçimi, silhouette ve bootstrap ARI sonuçları.
- Kadro planla: piyasa değeri bütçesi, 4-3-3/4-4-2/3-5-2, lig ve dakika filtreleri; ikili optimizasyonla 11 seçimi.
- Kaba mevki yerleşimi, değer tarihleri, puan/maliyet, çözücü durumu/açıklığı, açgözlü karşılaştırma ve senaryo CSV'si.

Kadro dönemi sabit 2024/25, karar tarihi 1 Temmuz 2025'tir. Kaynak 50.149 oyuncu ve 656.301 değer kaydından hash ile sabitlenmiş; 1.531 profil/1.517 oyuncu kullanılabilir bulunmuştur. Piyasa değeri transfer bedeli veya maaş değildir. Kadro puanı insan ağırlıklı referanstır; kümeleme modelinin öğrenilmiş kalite puanı değildir. Eşleşmeyen ve eski/eksik değerli kayıtlar havuza alınmaz. 41 Python ve 18 web testi geçmiştir; yeni kadro ekranının görsel QA'sı tarayıcı adres kontrolü nedeniyle henüz tamamlanmadı.

## Veri akışı

Ana proje klasöründen `python scripts/export_web_data.py` komutu, denetlenen `data/processed/football.sqlite` dosyasını salt okunur açar; dosya hash'ini kalite raporuyla karşılaştırır. Başarılıysa bu uygulamanın `dist/data/` klasörüne sezon JSON'larını, geçmiş kayıtlarını ve hash/kapsam içeren `manifest.json` dosyasını yazar.

Kapsam: 2017/18–2024/25, beş Avrupa ligi, 21.097 kaynak kulüp-sezon kaydından 20.575 lig-sezon profili. Profiller benzersiz oyuncu sayısı değildir. İlk ekran 2024/25 ve en az 600 dakika ile 1.842 profil gösterir. Veriler her sezon için gerektiğinde yüklenir.

Kimlikler ad ve doğum yılına dayalı geçici eşlemelerdir. Bir kaynak kaydı model kullanımından ayrılmış, doğum yılı olmayan sekiz kayıt sezonlar arasında bağlanmamıştır. xG kaynak istatistiğidir; bu uygulamanın tahmini değildir. Kadro ekranında tarihli piyasa değeri göstergeleri vardır; öğrenilmiş kalite puanı veya ileri sezon tahmini bulunmaz.

Model çıktıları ana proje klasöründen `.venv-models/Scripts/python.exe scripts/train_profiles.py` ile oluşturulur. `data/model_manifest.json` ayrı model sürümünü ve `data/models/` sezon vektörlerini tanımlar; temel veri manifestosundaki `model_status=not_trained` veri hazırlama aşamasının tarihsel durumudur. Arayüz gerçek model durumunu ayrı model manifestosundan okur. Kaynak veya model kimliği uyuşmazsa öneri üretilmez. Model testleriyle birlikte 14 web testi geçmiştir.

Eğitim 2017/18–2022/23, seçim 2023/24, son değerlendirme 2024/25. Eski sezonların atamaları geriye dönük betimseldir; o tarihte bilinen bilgilerle karar verilmiş gibi sunulmaz. Kaleciler ve 600 dakikanın altındaki profiller bu modelin dışındadır. Benzerlik, kalite/transfer uygunluğu veya başarı ihtimali değildir.

## Dosyalar ve dağıtım

`dist/index.html`, `styles.css`, `app.mjs` ve `core.mjs` arayüzün kaynak dosyalarıdır; derleme gerekmez. `preview.mjs` yalnız yerel sunucudur. Statik dağıtım `dist/` klasörünü sunar. `.openai/hosting.json` mevcut Sites kimliğini korur; aynı uygulama için yeni Site oluşturulmaz. Erişim başlangıçta yalnız sahibine açıktır.

Ham ZIP, SQLite, kimlik bilgileri ve API anahtarları dağıtım paketine eklenmez. Arayüzün çalışması için gereken işlenmiş istatistikler dağıtımda bulunur. Genel erişim açılmadan önce kaynakların yeniden dağıtım koşulları ayrıca sonuçlandırılmalıdır.
