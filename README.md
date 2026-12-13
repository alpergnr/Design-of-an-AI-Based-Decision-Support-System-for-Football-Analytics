# Futbol Analitiği İçin Yapay Zekâ Tabanlı Karar Destek Sistemi Tasarımı

## Kurulum (yeni bir bilgisayarda, bir kez)

1. [Node.js 20+](https://nodejs.org) ve [Python 3.12](https://www.python.org) kurun.
2. Proje klasöründe Python ortamını oluşturun (kadro hesabı ve asistan için gerekir):

```powershell
py -3.12 -m venv .venv-models
.\.venv-models\Scripts\python.exe -m pip install -r requirements-models.lock.txt
```

3. Yapay zekâ asistanı için [Ollama](https://ollama.com)'yı kurun ve modeli indirin (yaklaşık 4,7 GB): `ollama pull qwen2.5:7b`. Ollama kurulmazsa site ve kadro planlama çalışır, yalnız asistan kapalı görünür.

Python ortamı yoksa site yine açılır; keşif, karşılaştırma ve bulgular sayfaları çalışır, kadro hesabı ve asistan çalışmaz.

## Hızlı başlangıç — web sitesine giriş

Proje klasöründeki **`Saha'yı Başlat.cmd`** dosyasına çift tıkla. Sunucu başlar ve tarayıcıda `http://127.0.0.1:4173/` açılır; giriş/şifre gerekmez. Kapatmak için açılan pencerede Ctrl+C. Terminalden aynı iş:

```powershell
cd apps/web/saha-analitik; npm run dev
```

Kadro hesabı ve asistan için `.venv-models` Python ortamı gerekir; `npm run dev` hesaplama servisini (`127.0.0.1:4174`) kendisi başlatır. Sayfalar: Keşfet (filtreli oyuncu kartları, oyuncu profili, değer trendi), Kısa liste, Karşılaştır, Kadro planla (`#kadro`), Bulgular (`#bulgular`), Veri ve yöntem. Yapay zekâ asistanı sağ alttaki sohbet düğmesinden açılır.

**Yapay zekâ asistanı** yerel Ollama modeliyle çalışır (varsayılan `qwen2.5:7b`; `SAHA_OLLAMA_MODEL` ile değiştirilebilir). Model sayıları kendisi üretmez: `src/football_dss/assistant/tools.py` içindeki sabit araçlarla `data/processed/assistant.sqlite` veritabanını sorgular. Sorudaki oyuncu adları model çağrılmadan önce veritabanında aranır; bulunmayan oyuncu için model çağrılmaz. Yanıttaki her sayı, kulüp ve oyuncu adı araç sonuçlarıyla denetlenir. Kurulum: Ollama'yı kur, ardından `ollama pull qwen2.5:7b`. Değerlendirme: `scripts/evaluate_assistant.py` → `reports/assistant_evaluation.json`.

**Kadro planlama:** 2017/18–2026/27 arasındaki her sezon seçilebilir. Diziliş boş gelir; istenen oyuncular slotlara sabitlenir, kalan slotları model doldurur. Oyun planı tarzı (dengeli, pres, sahiplik, kontra, kanat, blok) oyuncu yetkinliklerinden hesaplanan puanı belirler; kimya ağırlığı aynı kulüp / önceki kulüp / milliyet bağlarını ödüllendirir. Güncel sezonda Bertsimas–Sim robust bütçe (Γ) kullanılır; geçmiş sezonlar nominaldir.

**Son iki sezonun verisi:** FBref, Opta kaynaklı alanları 20 Ocak 2026'da kaldırdı. 2025/26 için xG, kilit pas, ilerletici pas ve savunma alanları sezonun ilk yarısından (Kaggle sürüm 25) ayrı gösterilir. 2025/26 ve 2026/27 için isabetli şut, orta, faul, ofsayt, kart, sahadayken gol ve kaleci alanları tüm sezon kaynağından eklenir.

**Tez:** `Tez/Futbol_Analitigi_Icin_Yapay_Zeka_Tabanli_Karar_Destek_Sistemi_Tasarimi.docx` / `.pdf` (YTÜ DD-050 biçimi). Sayılar üretim anında `reports/*.json` deney dosyalarından okunur. Üretim için `python-docx` ve `matplotlib` kurulu bir Python ile Microsoft Word gerekir. Word adımı denklemleri Word denklem nesnesine çevirir, sayfa numaralarını okur ve PDF'i üretir; İçindekiler, şekil ve tablo listeleri hem Word'de hem PDF'te tıklanabilir. Üretim sırası:

```powershell
py -m pip install python-docx matplotlib   # bir kez
py scripts/build_thesis_figures.py
py scripts/build_thesis_figures_sistem.py
py scripts/build_thesis.py
powershell -ExecutionPolicy Bypass -File scripts/finalize_thesis_word.ps1 -Mode pages
py scripts/build_thesis.py
powershell -ExecutionPolicy Bypass -File scripts/finalize_thesis_word.ps1 -Mode final
```

**Veri ve model yeniden üretimi:**

```powershell
.\.venv-models\Scripts\python.exe scripts/run_conformal_experiment.py
.\.venv-models\Scripts\python.exe scripts/apply_conformal_intervals.py
.\.venv-models\Scripts\python.exe scripts/train_subroles.py
.\.venv-models\Scripts\python.exe scripts/run_robust_backtest.py
.\.venv-models\Scripts\python.exe scripts/export_web_data.py
.\.venv-models\Scripts\python.exe scripts/add_first_half_advanced.py
.\.venv-models\Scripts\python.exe scripts/add_season_extras.py
.\.venv-models\Scripts\python.exe scripts/export_value_history.py
.\.venv-models\Scripts\python.exe scripts/build_current_squad_pool.py
.\.venv-models\Scripts\python.exe scripts/build_season_squad_pools.py
.\.venv-models\Scripts\python.exe scripts/run_style_chemistry_experiment.py
.\.venv-models\Scripts\python.exe scripts/export_research_summary.py
.\.venv-models\Scripts\python.exe -m unittest discover -s tests
cd apps/web/saha-analitik; npm test; npm run dev   # http://127.0.0.1:4173
```

Bu depo bir lisans bitirme tezi ve ona eşlik eden web uygulaması içindir. Aşağıdaki bölümler projenin geliştirme günlüğüdür.

**Mevkiye göre değer modeli ve 5. hafta:** 2017/18–2026/27 arasında 10 sezon, 26.160 kaynak kulüp kaydı ve 25.558 lig profili var. Mevkiye göre ayrı fiyat değişimi modelleri; karar öncesi fiyat, iki erişilebilir önceki sezon ve 90 günlük hedefle çalıştı. Yeni son dönemde aynı 4.335 gözlemde MAE 1,794 milyon EUR; fiyatı sabit tutma 1,983 milyon EUR (%9,5 azalma). [5. hafta raporu](reports/BT_5_Hafta_Raporu_Guncel.docx), [deney sonuçları](reports/14_role_value_experiment.md) ve [protokol](docs/15_mevkiye_gore_deger_modeli_v2.md).

Değer modeli tekrar üretimi: `.\.venv-models\Scripts\python.exe scripts/train_role_values.py`, ardından `python scripts/export_web_data.py` ve `.\.venv-models\Scripts\python.exe scripts/verify_role_values.py --rebuild`.

Başlangıç tarihi: **18 Ekim 2026**. 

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
