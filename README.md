# Futbol Analitiği İçin Yapay Zekâ Tabanlı Karar Destek Sistemi Tasarımı

## Hızlı başlangıç — web sitesine giriş

Proje klasöründeki **`Saha'yı Başlat.cmd`** dosyasına çift tıkla. Sunucu başlar ve tarayıcıda `http://127.0.0.1:4173/` açılır; giriş/şifre gerekmez. Kapatmak için açılan pencerede Ctrl+C. Terminalden aynı iş:

```powershell
cd apps/web/saha-analitik; npm run dev
```

Kadro hesabı için `.venv-models` Python ortamı gerekir; `npm run dev` hesaplama servisini (`127.0.0.1:4174`) kendisi başlatır. Sayfalar: Keşfet (filtreli oyuncu kartları, seçili oyuncu incelemesi, değer trendi), Kısa liste, Karşılaştır, Kadro planla (`#kadro`), Bulgular (`#bulgular`), Asistan (`#asistan`), Veri ve yöntem.

Keşfet sayfasındaki değer trendi `dist/data/value_history.json` dosyasını kullanır; web verisi yeniden üretildikten sonra:

```powershell
.\.venv-models\Scripts\python.exe scripts/export_value_history.py
```

**Yapay zekâ asistanı** yerel Ollama modeliyle çalışır (varsayılan `qwen2.5:7b`; `SAHA_OLLAMA_MODEL` ile değiştirilebilir). Model sayıları kendisi üretmez: `src/football_dss/assistant/tools.py` içindeki sabit araçlarla `data/processed/assistant.sqlite` veritabanını sorgular, yanıttaki her sayı araç sonuçlarıyla denetlenir. Kurulum: Ollama'yı kur, ardından `ollama pull qwen2.5:7b`.

**Tez v1 (29 Kasım 2026):** konformal kantil regresyonu (CQR) aralıkları, alt roller (stoper, bek, 6, 8, 10, kanat, santrfor), Bertsimas–Sim robust kadro modeli ve 2026/27 güncel kadro ekranı eklendi. Tez taslağı: `reports/Tez_Taslagi_v1.docx` / `.pdf`. Web'de yeni **Bulgular** sayfası deney sonuçlarını gösterir. Yeniden üretim sırası tez Ek A'dadır:

```powershell
.\.venv-models\Scripts\python.exe scripts/run_conformal_experiment.py
.\.venv-models\Scripts\python.exe scripts/apply_conformal_intervals.py
.\.venv-models\Scripts\python.exe scripts/train_subroles.py
.\.venv-models\Scripts\python.exe scripts/run_robust_backtest.py
.\.venv-models\Scripts\python.exe scripts/build_current_squad_pool.py
.\.venv-models\Scripts\python.exe scripts/export_web_data.py
.\.venv-models\Scripts\python.exe scripts/export_research_summary.py
.\.venv-models\Scripts\python.exe -m unittest discover -s tests
cd apps/web/saha-analitik; npm test; npm run dev   # http://127.0.0.1:4173
```

Bu depo bir lisans bitirme tezi ve ona eşlik edecek web uygulaması içindir.

**V2 ve 5. hafta:** 2017/18–2026/27 arasında 10 sezon, 26.160 kaynak kulüp kaydı ve 25.558 lig profili var. Mevkiye göre ayrı fiyat değişimi modelleri; karar öncesi fiyat, iki erişilebilir önceki sezon ve 90 günlük hedefle çalıştı. Yeni son dönemde aynı 4.335 gözlemde MAE 1,794 milyon EUR; fiyatı sabit tutma 1,983 milyon EUR (%9,5 azalma). Defans modelinde gol/asist/şut yoktur. Orta sahada seçim dönemi fiyat geçmişi modelini tercih etti; her performans özelliğinin faydası varsayılmadı.

[5. hafta Word raporu](reports/5_hafta_ilerleme_raporu.docx), [deney sonuçları](reports/14_role_value_experiment.md) ve [protokol](docs/15_mevkiye_gore_deger_modeli_v2.md) hazır. 65 Python / 23 web testi; 49.986 satırın bilgi zamanı, 2.210 güncel profilin model–web eşleşmesi ve aynı hash'lerle yeniden üretim geçti.

**Açık sınırlar:** güncel kaynaktan kontrol edilmiş fiyat henüz 0. Tarihli kaynak kayıtları ana gösterimde kalır; v2 öngörüleri ayrı ve deneysel görünür. Eksik sözleşme, ayrıntılı alt mevki ve bazı savunma/yaratıcılık verileri tamamlanmış sayılmaz. Güncel tarz/benzerlik ve güncel bütçeli kadro sonraki aşamadır; kadro ekranı hâlâ tarihsel prototiptir. Yalnız localhost kullanılır.

V2 tekrar üretim: `.\.venv-models\Scripts\python.exe scripts/train_role_values.py`, ardından `python scripts/export_web_data.py` ve `.\.venv-models\Scripts\python.exe scripts/verify_role_values.py --rebuild`.

Başlangıç tarihi: **18 Ekim 2026**. Güncel sürüm: **gerçek veriye bağlı ilk web uygulaması**.

**Önerilen player-scores kaynağı denetlendi:** Kaggle v679, 50.149 oyuncu / 656.301 değer kaydı; son fiyat tarihi 12 Haziran 2026. 2026/27 geçici kimliklerinde 1.761 / 2.190 (%80,41) tekil tam eşleşme var. [Denetim raporu](reports/09_kaggle_player_scores_audit.md) ve [fiyat yenileme kuyruğu](reports/current_market_refresh_queue.csv) hazır. Mevcut indirilmiş dosyalarla ağsız tekrar üretim: `python scripts/audit_kaggle_market.py`. Bu işlem tarihsel veriyi veya web kadro havuzunu değiştirmez.

**Güncel ana rota:** 2017/18–2024/25 arasındaki sekiz sezonun Kaggle arşivleri ortak yapıya dönüştürüldü. 21.097 kulüp-sezon kaydından 20.575 lig bazlı oyuncu-sezon profili üretildi. [Veri kalite raporu](reports/02_player_seasons_quality.md) ve [güncel veri sözleşmesi](docs/10_ortak_veri_sozlesmesi.md) bu aşamanın çıktılarıdır. Aşağıdaki StatsBomb bölümü önceki olay verisi pilotudur.

## Çok sezonlu veri hazırlama

Python 3.11 veya üzeriyle, ek paket kurmadan ve mevcut yerel ZIP'leri kullanarak:

```powershell
python scripts/build_player_seasons.py
python scripts/verify_player_seasons.py --rebuild
python -m unittest discover -s tests -v
```

Üretilen dosyalar:

- `data/processed/football.sqlite`: orijinal kulüp-sezon kayıtları, birleştirilmiş lig-sezon profilleri ve kaynak metaverileri.
- `data/processed/players_latest.json`: 2024/25 sezonunun web ekranlarına aktarılabilecek 2.773 profili.
- `reports/player_seasons_quality.json`: sürümler, hash'ler, kapsam ve kalite sorunları.
- `reports/identity_review.json`: oyuncu bağlantılarına ilişkin inceleme bilgileri.

Bir dakika–maç tutarsızlığı model kullanımından ayrıldı; doğum yılı eksik sekiz kayıt sezonlar arasında bağlanmadı. Kaynak toplamı/tekrar üretim kontrolleri geçti. Oyuncu keşfi, geçmiş, karşılaştırma, profil modelleri ve benzerlik çalışıyor. İlk tarihli maliyet havuzu ve bütçeli kadro modeli eklendi. İleri sezon tahmini ve belirsizliğe dayanıklı kadro sonraki aşamalardır.

## İlk bütçeli kadro modeli — 24 Ekim 2026

Yerel ekran: `http://127.0.0.1:4173/#kadro`. 2024/25 sezonu sonu için 1.517 tekil oyuncunun 1.531 lig profiliyle, tarihli piyasa değeri bütçesi ve kaba mevki kısıtları altında 11 kişi seçilir. Değer tarihi 1 Temmuz 2025 veya öncesidir; gerçek transfer bedeli/maaş değildir. Puan insan ağırlıklı geçmiş referans yüzdelikleridir; öğrenilmiş kalite veya gelecek performansı değildir.

```powershell
.\.venv-models\Scripts\python.exe scripts/build_squad_data.py
.\.venv-models\Scripts\python.exe scripts/run_squad_experiments.py
```

Kaynaklar başka bilgisayarda yoksa önce `scripts/fetch_transfermarkt.py` çalıştırılır; mevcut hash'li kaynaklar korunur. `npm run dev`, hazır Python ortamı/havuzla hesaplama servisini de başlatır. API yalnız `127.0.0.1:4174` üzerinde çalışır. Sunucu yeniden başlatılmadan havuz dosyaları değiştirilirse eski sürüm kontrolü hata verir; yeniden başlatılmalıdır.

[Maliyet ve model sözleşmesi](docs/12_maliyet_ve_kadro_sozlesmesi.md), [eşleştirme raporu](reports/05_valuation_matching.md), [gerçek bütçe deneyleri](reports/06_squad_optimization.md) ve [doğrulama kaydı](reports/07_squad_validation.md) hazırdır. 41 Python / 18 web testi geçti. 50 milyon EUR örneğinde geçerli kadro maliyeti 49,7 milyon EUR bulundu. Yeni ekranın görsel tarayıcı QA'sı adres doğrulama engeli nedeniyle tamamlanamadı; API ve sayısal kontroller geçti.

## İlk makine öğrenmesi deneyi

13.762 saha oyuncusu profili, dokuz özellik ve üç ana mevki ailesiyle K-means/GMM karşılaştırması çalıştırıldı. Eğitim 2017/18–2022/23, model seçimi 2023/24, son değerlendirme 2024/25. Her ailede 2/3/4 küme adayı denendi; doğrulama ölçütüyle üç ailede de iki kümeli K-means seçildi. Oyuncu bazında beş bootstrap tekrarıyla kararlılık ölçüldü. Silhouette ve ARI doğruluk yüzdesi değildir.

[Tez katkısı ve deney protokolü](docs/11_tez_katkisi_ve_deney_protokolu.md), [gerçek deney raporu](reports/04_profile_experiment.md) ve [web doğrulaması](reports/04_model_web_validation.md) ayrıntıları içerir. Model ortamında 30 Python testi, web tarafında 14 test geçti.

Mevcut Python 3.12 proje ortamında:

```powershell
.\.venv-models\Scripts\python.exe scripts/train_profiles.py
.\.venv-models\Scripts\python.exe scripts/verify_profiles.py --rebuild
.\.venv-models\Scripts\python.exe -m unittest discover -s tests -v
```

Başka bilgisayarda Python 3.12 ile `.venv-models` oluşturulup `requirements-models.lock.txt` kurulur. Ham veri ZIP'leri ayrıca gerekir. Model dosyaları `artifacts/profiles`, web çıktıları `apps/web/saha-analitik/dist/data/models` içindedir. Oyuncu detayında profil kümesi, beş benzer aday, aynı lig filtresi ve mesafeyi oluşturan farklar görülebilir. Sonuçlar istatistiksel tarz yakınlığıdır; transfer başarısı veya taktik rol doğruluğu değildir.

## Web uygulamasını çalıştır

**Güncel çalışma tercihi:** kullanıcının isteğiyle şimdilik yalnız localhost üzerinde geliştirme ve deneme yapılır. Yeni yayın veya mevcut çevrimiçi sürüme güncelleme kullanıcı ayrıca istemedikçe yapılmaz. Önceki özel yayın kaydı aşağıda geçmiş dağıtım bilgisi olarak korunur.

**Yayımlanan ilk sürüm:** [Saha — Futbol Analitiği](https://saha-futbol-analitigi.spiffycrow8.chatgpt.site). Yalnız sahibine açıktır; siteyi oluşturan ChatGPT hesabıyla giriş yapılır.

Node.js 20 veya üzeriyle, ek npm paketi kurmadan:

```powershell
cd apps/web/saha-analitik
npm run dev
```

Yerel adres: `http://127.0.0.1:4173/`. [Uygulama talimatları](apps/web/saha-analitik/README.md) ayrıntıları içerir. Veri aktarımını yenilemek için ana proje klasöründen `python scripts/export_web_data.py`, ardından model ortamında `scripts/train_profiles.py` çalıştırılır. Temel verinin değişmesi modelin de yeniden hazırlanmasını gerektirir.

Kaynaklar `config/player_seasons.json`, sütunlar `config/feature_mappings.json` dosyalarında hash ile sabitlenir. Arşivler başka bilgisayara taşınmamışsa önce sabit kaynak sürümleri temin edilmelidir; yalnız kodun kopyalanması ham veriyi içermez.

Amaç: gerçek maç verilerinden oyuncu profilleri oluşturmak, benzer oyuncu alternatifleri bulmak ve bütçe/mevki kısıtları altında kadro seçimini desteklemek. Sonuçlar, veri kapsamını ve varsayımları gösteren bir web arayüzünde sunulacak.

## Önce oku

1. [BAŞLANGIÇ.md](BAŞLANGIÇ.md): senin yapacakların, mevcut durum ve sıradaki çalışma.
2. [Tez kapsamı](docs/01_tez_kapsami.md): problem, araştırma soruları, zorunlu ve ek özellikler.
3. [Yol haritası](docs/02_yol_haritasi.md): 12 haftalık, teslim tarihi öğrenilince uyarlanacak plan.
4. [Veri stratejisi](docs/03_veri_stratejisi.md): kaynaklar, kapsam ve maliyet senaryoları.
5. [Yöntem ve deneyler](docs/04_yontem_ve_deneyler.md): matematiksel model ve başarı ölçümü.
6. [Web mimarisi](docs/05_web_mimarisi.md): ekranlar, veri akışı ve geliştirme sırası.
7. [Tez iskeleti](thesis/tez_iskeleti.md): yazım boyunca doldurulacak bölüm planı.
8. [Görev listesi](TASKS.md): tamamlanan ve bekleyen işler.

## Korunan önceki StatsBomb pilotu

Ek paket kurmadan çalışan veri başlangıç betiği, resmî StatsBomb açık veri deposunun bir commit'ini sabitler; yarışma/sezon kataloğunu, seçilen sezonun maç listesini ve varsayılan olarak ilk iki maçın olay/kadro dosyalarını indirir. Kaynak URL'leri ve SHA-256 özetlerini kaydeder; takım bazında maç kapsamını raporlar. Bu aşamada oyuncu modeli veya web uygulaması henüz uygulanmadı.

Gereksinim: **Python 3.11 veya üzeri**. PowerShell'de proje klasöründe:

```powershell
python scripts/bootstrap_data.py
python scripts/bootstrap_data.py --offline
python -m unittest discover -s tests -v
```

Çıktılar:

- `reports/00_data_audit.md`: okunabilir veri fizibilite raporu.
- `reports/data_audit.json`: denetim ölçümleri.
- `reports/team_coverage.csv`: her takımın maç sayısı.
- `data/source_lock.json`: tekrar üretim için sabit kaynak commit'i.
- `data/raw/statsbomb/<commit>/`: indirilen ham dosyalar ve kaynak manifestosu.

Ham veri Git dışında tutulur; tekrar indirme betiği ve kaynak kaydı paylaşılır. Çevrimdışı çalışma için ilk çevrimiçi indirme tamamlanmış olmalıdır. Kaynak dosyalardaki değişiklikler checksum kontrolünde hata üretir.

Tüm sezon indirmesi daha sonraki aşamada:

```powershell
python scripts/bootstrap_data.py --full-season
```

Bu komut her maç için olay ve kadro dosyalarını indirir; ilk iki maçlık denemeden belirgin biçimde daha fazla trafik/disk kullanır. Örnek indirme bütün sezonun olay verisinin doğrulandığı anlamına gelmez.

## Planlanan çalışma yapısı

```text
config/       Sezon, rastgelelik tohumu ve başlangıç varsayımları
data/         Ham/veri işleme alanları ve maliyet girdi şablonu
docs/         Kapsam, yöntem, mimari, veri sözlüğü ve kararlar
scripts/      Çalıştırılabilir veri başlangıç betiği
src/          Veri hazırlama ve geliştirilecek analiz çekirdeği
apps/web/     Gerçek verili Saha web uygulaması
tests/        Veri kapsamı ve tekrar üretim davranışı testleri
reports/      Gerçek çalıştırma çıktıları
thesis/       Tez taslağı ve kaynakça
```

## Akademik sınırlar

Kümeleme çıktıları istatistiksel oyuncu profilleridir; saha içindeki “gerçek rolün” kesin keşfi olarak sunulmaz. Benzerlik, başarı veya transfer uygunluğu garantisi değildir. Matematiksel optimum seçilen amaç ve kısıtlara göredir; maç kazanma tahmini değildir. Gerçek transfer bedeli/maaş yoksa maliyetler açıkça **senaryo maliyeti** olarak etiketlenir. Bulgular ve performans sonuçları deneyler yapılmadan yazılmaz.

Veri kaynağı: [StatsBomb Open Data](https://github.com/hudl/open-data). Kaynak ve kullanım koşulları [veri stratejisi](docs/03_veri_stratejisi.md) ile [kaynak notlarında](docs/08_kaynaklar.md) kayıtlıdır.
