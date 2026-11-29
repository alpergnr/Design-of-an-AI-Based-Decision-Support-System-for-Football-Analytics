# İlk kadro modelinin doğrulama kaydı

24 Ekim 2026. Havuz: `squad-v1-46afd80f485f32f9`. Kullanıcının tercihiyle yerel geliştirme; çevrimiçi yayın güncellenmedi.

## Veriler ve model

Kaynak hash'leri ve kapsam `05_valuation_matching.md` / `valuation_matching.json` içinde; gerçek nominal bütçe deneyleri `06_squad_optimization.md` / `squad_experiments.json` içindedir. 1.531 profil, 1.517 tekil oyuncu, 1 Temmuz 2025 veya öncesindeki en fazla 365 günlük pozitif piyasa değeri göstergeleri kullanılır. Referans puanlar insan ağırlıklı geçmiş sezon yüzdelikleridir.

## Otomatik testler

**41 Python testi geçti.** Yeni 11 test: tekil ve aksanı koruyan ad/doğum yılı bağlantısı; belirsiz eşleşmeyi dışlama; gelecekteki değerleri dışlama ve eskilik; çelişkili/sıfır son değerde eski pozitif değere dönmeme; yüzdelik/eşitlik/yön hesabı; küçük örnekte tam sayım ile MILP optimumunun eşitliği; çok mevkili oyuncunun tek kez seçimi; hem yerel hem kaynak kimliğinde tekillik; sıfır bütçe/eksik mevki/minimum maliyet; süre sınırında bulunan çözümü optimum saymama; eksik açgözlü kadronun global çözümsüzlük sayılmaması; hatalı parametreler ve eski havuz sürümünü reddetme.

İlk test denemesinde Windows sandbox geçici dizin izinleri nedeniyle eski dosya/SQLite testlerinden beşi çalışamadı. Kod değiştirilmeden izinli ortamda tüm 41 test tekrar çalıştırıldı ve geçti.

**18 web testi geçti.** Yeni dört test: seçili oyunculardan maliyet/puan/kalan bütçe uzlaştırması; yinelenen kimlik, yanlış mevki, bütçe aşımı ve puan tutarsızlığını reddetme; CSV'de senaryo/maliyet/değer tarihi/çözücü izi ve formül güvenliği; gerçek havuzdaki pozitif tarihli maliyet, dakika, mevki ve puan terimlerinin tutarlılığı. Uygulama, kadro modülü ve başlatma betiği sözdizimi kontrolleri başarılı.

## Gerçek yerel servis kontrolü

- Arayüz `http://127.0.0.1:4173/` HTTP 200 döndü.
- `http://127.0.0.1:4174/api/health` doğru servis ve havuz kimliğini döndürdü.
- 50 milyon EUR, 4-3-3, tüm ligler, en az 600 dakika isteği: `scenario-6cf556490a871e06`, 11 oyuncu, 49.700.000 EUR, `optimal`. Hesaplanan toplam tercih puanı 903,2474635; bağıl açıklık 0.
- İzinli arayüz origin'i için CORS ön isteği 204 ve doğru origin başlığını döndürdü.
- Negatif bütçe isteği HTTP 400; yabancı origin sağlık isteği HTTP 403 döndü.
- Sıfır bütçe isteği `infeasible` döndü.

## Görsel kontrol sınırı

Windows tarayıcı otomasyonu, mevcut Chrome adresini politika denetimi için güvenilir belirleyemediğinden durdu. Bu aşamadan sonra tarayıcı girdisi yapılmadı. Yeni kadro ekranının gerçek tarayıcı etkileşimleri, mobil yerleşimi ve tarayıcı üzerinden CSV indirmesi **doğrulanmadı**. Önceki profil/benzerlik ekranının daha önceki görsel denetimi bu yeni ekran için kanıt sayılmadı. Ekran görüntüsü üretilmedi.

Kullanıcı `http://127.0.0.1:4173/#kadro` adresini açıp Ctrl+F5 ile yenileyebilir. Web ve hesaplama servisleri kullanım için açık bırakıldı. Yeni ekrana ilişkin sonraki tarayıcı QA çalışması bu sınırdan devam etmelidir.
