# İlk web sürümü doğrulama kaydı

Tarih: 18 Ekim 2026. Uygulama: `apps/web/saha-analitik`. Veri sürümü: `e0457e18c301-94a2511abd79`.

## Çalışan kapsam

Gerçek verili oyuncu keşfi, oyuncu/kulüp arama, sezon/lig/mevki/dakika filtreleri, sayfalama ve sıralama; oyuncu detayı ve sezon geçmişi; üç profile kadar karşılaştırma; toplam/per-90 seçimi; CSV aktarımı; kaynak/yöntem sayfası.

Kapsam 2017/18–2024/25, beş lig, 20.575 lig-sezon profili. İlk 2024/25 ekranında en az 600 dakika filtresiyle 1.842 profil bulunur. Öğrenilmiş tahmin, benzerlik sonucu veya maliyet henüz gösterilmez.

## Otomatik kontroller

Sekiz Node testi geçti: Türkçe/aksanlı arama ve filtreler, kalite/dakika kapsamı, per-90 hesabı, sıralamada eksik değerlerin korunması, üç profil sınırı, aynı sezonun ligler arası toplam/dakika hesabı, HTML/CSV güvenliği, sekiz sezon ve geçmiş dosyalarının manifest hash/kayıt sayısı kontrolleri. `node --check dist/app.mjs` başarılı.

Ana veri hattının önceki 22 Python testi ve altı kaynak toplamı/tekrar üretim kontrolü bu sürümün veri tabanıdır; bu arayüz çalışmasında ana dönüşüm kuralları değiştirilmedi.

## Tarayıcıda doğrulananlar

- Yerel sunucu HTTP 200 döndü; gerçek veriler uygulamada yüklendi.
- Salah araması tek uygun profil getirdi: 3.371 dakika, 29 gol; per-90 görünümü 0,77 gol, 0,48 asist ve 0,67 xG gösterdi.
- Mbappé 2024/25: 2.907 dakika, 31 gol; per-90 görünümü 0,96 gol ve 0,80 xG. Sekiz sezonun grafiği ve açılabilir tablosu yüklendi. 2017/18 Monaco / Paris S-G kaydı tek sezonda gösterildi.
- Lewandowski ve Mbappé karşılaştırması çalıştı; üçüncü profil eklendi. Dördüncü profil isteği açık sınır mesajıyla reddedildi; test seçimi kaldırıldı.
- Sonuçsuz arama uygun boş durum ve filtre sıfırlama düğmesi gösterdi.
- 2017/18 + Premier League + GK + en az 2.700 dakika filtresi 14 profil getirdi; CSV düğmesi bu 14 profil için indirme başlattı. CSV içerik kuralları otomatik testte kontrol edildi; indirilen dosya ayrıca açılmadı.
- 390 × 844 görünümünde sayfa genelinde yatay taşma yoktu. Geniş tablolar kendi içinde kaydırılır. Oyuncu detay paneli telefon genişliğine sığdı. Geçici görüntü boyutu geri alındı.
- 2017/18 Ervin Zukanović kaydı varsayılan filtrede dışarıda kaldı; inceleme seçeneği açıldığında göründü ve detayında dakika–maç tutarsızlığı uyarısı gösterildi. Deneme sonunda seçenek kapatıldı.
- İçeriğe geç bağlantısı Enter ile karşılaştırma sayfasını değiştirmeden `main` alanına odaklandı; oyuncu detay paneli Escape ile kapandı.
- Deneme sonunda tarayıcı konsolunda hata veya uyarı kaydı yoktu.

Profil ekranı görüntüsü: `03_web_profile.jpg`. Klavye atlama bağlantısı, sayfa değiştirmeden ana içeriğe odaklanacak şekilde düzenlendi.

## Yayın sonucu

İlk sürüm yalnız sahibine açık olarak başarıyla yayımlandı: [Saha](https://saha-futbol-analitigi.spiffycrow8.chatgpt.site). Kaynak commit'i: `c74f25fe7ca50b2ba8b07a6f127627bc82e64efc`. Dağıtım aracı `succeeded` sonucu ve üretim URL'sini döndürdü; kimlik/sürüm bilgileri `03_site_deployment.json` dosyasında saklandı.

Windows'ta yerel paketleme yardımcısı tamamlanamadı; Git kaynağı başarıyla gönderilip doğrulandıktan sonra desteklenen sunucu tarafı hazırlama kullanıldı. Genel Git ayarı değiştirilmedi; yalnız bu işlemde ilgili depo için sahiplik istisnası tanımlandı.

Üretim bağlantısı tarayıcıda açıldı ve ChatGPT oturum açma ekranı gösterdi. Giriş bilgisi girilmedi; uygulama işlevleri yerel sürümde denetlendi, üretimde giriş sonrası ekran ayrıca test edilmedi. Kullanıcı site sahibi olan hesabıyla oturum açmalıdır. Yerel deneme sunucusu iş bitiminde durdurulur.

## Sonraki teknik aşama

Oyuncu kimliklerini bağımsız kaynakla doğrulamak; mevki ailelerine göre ortak sayım/per-90 özelliklerini seçmek; yalnız geçmiş eğitim sezonlarına uydurulan ölçekleme ile benzerlik ve profil modellerini geliştirmek. Maliyet kaynağının tarihsel eşlemesi ve optimizasyon bu temelin ardından bağlanacak.
