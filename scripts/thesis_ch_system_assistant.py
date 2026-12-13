"""Thesis chapters 5 (system design and web application) and 6 (AI assistant).

Executed inside scripts/build_thesis.py (same globals: p, h, table, figure, equation, c, num, pct, mn, ROOT, WEB, POOL,
AE). Every number is read from recorded files at build time.
"""
import re
import sys

sys.path.insert(0, str(ROOT / "src"))
from football_dss.assistant import chat as _chat  # noqa: E402
from football_dss.assistant import store as _store  # noqa: E402
from football_dss.assistant import tools as _tools_mod  # noqa: E402
from football_dss.assistant.tools import TOOL_SCHEMAS as _TOOLS  # noqa: E402
from docx.shared import Pt as _Pt, Cm as _Cm  # noqa: E402

DIST = ROOT / "apps/web/saha-analitik/dist"
_size = lambda path: path.stat().st_size / 1e6
_lines = lambda path: sum(1 for _ in path.open(encoding="utf-8"))
_py_tests = sum(len(re.findall(r"^\s+def test_", f.read_text(encoding="utf-8"), re.M)) for f in (ROOT / "tests").glob("test_*.py"))
_js_tests = sum(len(re.findall(r"^test\(", f.read_text(encoding="utf-8"), re.M)) for f in (ROOT / "apps/web/saha-analitik/tests").glob("*.test.mjs"))
S = AE["summary"]

# ================================================================= 5. SİSTEM TASARIMI
h("5. SİSTEM TASARIMI VE WEB UYGULAMASI", new=True)
p("Dördüncü bölümde tanımlanan modeller, kullanıcının doğrudan etkileşime girebildiği bir karar destek sistemine dönüştürülmüştür. Bu bölümde sistemin gereksinimleri, mimarisi, veri ve hesaplama katmanları, arayüz ekranları ve doğrulama süreci açıklanmıştır. Sistemin adı “saha.” olarak belirlenmiştir.")
h("5.1. Gereksinimler", 2)
p("Karar destek sistemleri, yapılandırılmamış veya yarı yapılandırılmış kararlarda insan yargısının yerini almak yerine onu desteklemek üzere tasarlanır " + c("arnott") + ". Bu nedenle sistemin hedef kullanıcısı olarak gözlemci (scout), teknik ekip ve sportif direktör kabul edilmiş; sistemin kararı vermesi değil, kararın dayandığı sayıları kaynağı ve belirsizliğiyle birlikte görünür kılması amaçlanmıştır. Tablo 5.1’de işlevsel ve işlevsel olmayan gereksinimler özetlenmiştir.")
table("Tablo 5.1 Sistem gereksinimleri", ["Kod", "Gereksinim", "Karşılayan bileşen"], [
    ["G1", "Oyuncuları lig, mevki, alt rol, yaş, ayak, dakika ve değer ile filtreleme", "Keşfet ekranı"],
    ["G2", "Her değerin türünü (kaynak kaydı, model tahmini), tarihini ve aralığını gösterme", "Değer paneli, kartlar"],
    ["G3", "En fazla üç profilin aynı ölçekle karşılaştırılması", "Karşılaştır ekranı, içgörü paneli"],
    ["G4", "Bütçe, diziliş ve belirsizlik bütçesi Γ ile kadro kurma", "Kadro planla ekranı, /api/optimize"],
    ["G5", "Deney sonuçlarının kayıtlı dosyalardan gösterilmesi", "Bulgular ekranı"],
    ["G6", "Doğal dille soru sorma; yanıtın veritabanına dayanması", "Asistan paneli, /api/chat"],
    ["İ1", "Yalnız yerel bilgisayarda çalışma; dış servise veri göndermeme", "127.0.0.1 üzerinde sunucular"],
    ["İ2", "Ek paket kurmadan tarayıcıda çalışma (derleme adımı yok)", "Statik HTML + ES modülleri"],
    ["İ3", "Tekrar üretilebilirlik: her çıktının kaynağı ve sürümü", "Hash’li veri sürümleri, testler"],
], [1.4, 8.6, 5.0], 10)
p("İşlevsel olmayan gereksinimlerden İ1, kullanıcının yalnız yerel ortamda çalışma tercihinden kaynaklanmıştır. Bu tercih, dil modelinin de bulut hizmeti yerine bilgisayarda çalışan açık ağırlıklı bir model olarak seçilmesine yol açmıştır (Bölüm 6).")

h("5.2. Mimari", 2)
p("Sistem dört katmandan oluşmaktadır (Şekil 5.1). Kaynak katmanında sürüm ve SHA-256 özetleriyle sabitlenmiş istatistik arşivleri, tarihli piyasa değerleri ve alt mevki etiketleri bulunur. Veri hattı ve model katmanı Python ile yazılmış betiklerden oluşur; birleştirme, kimlik eşleme, bilgi zamanı denetimi ve model eğitimi bu katmanda yapılır. Yerel servis katmanında kadro optimizasyonunu ve asistanı sunan bir hesaplama API’si ile yerel dil modeli sunucusu çalışır. En üstte, tarayıcıda çalışan web uygulaması yer alır.")
figure("sistem_mimarisi.png", "Şekil 5.1 Sistem mimarisi: kaynaklar, veri hattı, yerel servisler ve arayüz", 15)
p("Katmanlar arasındaki bağlantı bilinçli olarak tek yönlü tutulmuştur. Model katmanı web uygulamasına statik JSON dosyaları üretir; arayüz bu dosyaları okur ama değiştirmez. Hesaplama gerektiren iki işlem (kadro optimizasyonu ve asistan) için arayüz yerel API’ye istek gönderir. Böylece modeller yeniden eğitildiğinde yalnız dışa aktarım adımı tekrarlanır ve arayüz kodu değişmez.")

h("5.3. Veri Katmanı ve Dışa Aktarım", 2)
seasons = WEB["seasons"]
p(f"Web uygulamasının kullandığı veri, model katmanının çıktılarından üretilen {num(len(seasons))} sezon dosyası ve yardımcı dosyalardan oluşmaktadır. Her sezon dosyası, o sezondaki tüm lig bazlı oyuncu profillerini; istatistikleri, alt rolü ve değer karşılığını (tür, tarih, aralık) birlikte içerir. Dosyalar toplam {num(WEB['total_profiles'])} profil taşımaktadır. Tablo 5.2’de başlıca dosyalar listelenmiştir.")
rows = [[s["path"].split("/")[-1], s["season"], num(s["profiles"]), num(s["bytes"] / 1e6, 1)] for s in seasons[:3]]
rows.append(["… (diğer 7 sezon)", "2017/18–2023/24", num(sum(s["profiles"] for s in seasons[3:])), num(sum(s["bytes"] for s in seasons[3:]) / 1e6, 1)])
for name, label in (("squad_pool_current.json", "güncel kadro havuzu"), ("value_history.json", "sezonluk değer geçmişi"), ("research_summary.json", "deney özetleri")):
    path = DIST / "data" / name
    if path.exists():
        rows.append([name, label, "—", num(_size(path), 1)])
table("Tablo 5.2 Web uygulamasının veri dosyaları", ["Dosya", "İçerik / sezon", "Profil", "Boyut (MB)"], rows, [5.6, 4.2, 2.4, 2.8], 10)
p("Her dosyanın sürümü, veri seti sürüm kimliğine (dataset_version) bağlanmıştır. Arayüz bir sezon dosyasını açtığında kayıt sayısını bildirim dosyasındaki (manifest) sayıyla karşılaştırır; uyuşmazlıkta veri gösterilmez. Benzer şekilde kadro API’si, istek içindeki havuz sürümü sunucudakinden farklıysa hesap yapmaz. Bu denetimler, model güncellendiğinde eski ve yeni sonuçların karışmasını önlemektedir.")

h("5.4. Hesaplama API’si", 2)
p("Hesaplama API’si Python standart kütüphanesindeki HTTP sunucusuyla yazılmış ve yalnız geri döngü adresinde (127.0.0.1:4174) dinleyecek biçimde yapılandırılmıştır. Uç noktalar Tablo 5.3’te verilmiştir.")
table("Tablo 5.3 Yerel API uç noktaları", ["Uç nokta", "Yöntem", "Görev"], [
    ["/api/health", "GET", "Servis türü, havuz sürümleri, asistanın hazır olup olmadığı"],
    ["/api/optimize", "POST", "Tarihsel veya güncel (robust) kadro senaryosu; Bölüm 4.5’teki MILP"],
    ["/api/chat/status", "GET", "Yerel dil modeli sunucusunun ve modelin durumu"],
    ["/api/chat", "POST", "Araç çağıran asistan; yanıt, araç izi ve sayı denetimi döner"],
], [3.6, 2.0, 9.4], 10)
p("Güvenlik ve kararlılık için şu önlemler alınmıştır: istekler yalnız yerel arayüz kaynaklarından (Origin) kabul edilir; gövde boyutu kadro için 8 KB, sohbet için 32 KB ile sınırlandırılmıştır; parametreler beyaz listeye göre doğrulanır; aynı anda tek kadro ve tek sohbet hesabı yürütülür (semafor). İkinci kadro isteği “meşgul” yanıtı alır; ikinci sohbet sorusu ise en fazla dört dakika sırada bekletilir. Kullanıcı sayfayı yeniler veya bağlantıyı kapatırsa, yanıtlanmakta olan soru bir sonraki model çağrısından önce durdurularak sıra boşaltılır. Kadro hesabı geçersiz parametrede, havuz sürümü uyuşmazlığında veya çözücü hatasında açıklayıcı bir hata mesajı döndürür.")

h("5.5. Arayüz Ekranları", 2)
p("Arayüz, derleme adımı gerektirmeyen statik HTML ve JavaScript ES modülleriyle yazılmıştır. Üst menüde Keşfet, Kısa liste, Karşılaştır, Kadro planla, Bulgular ve Veri ve yöntem sayfaları; sağ altta ise her sayfada erişilebilen asistan düğmesi bulunur. Keşfet ekranı (Şekil 5.2) solda filtre panelini, sağda oyuncu kartlarını içerir. Kartlarda piyasa değeri ve türü, dakika ve oyuncunun ana mevkisine göre seçilen üç metrik 90 dakika başına gösterilir; tablo görünümüne de geçilebilir.")
figure("web_arayuz_kesif.png", "Şekil 5.2 Keşfet ekranı: filtre paneli ve oyuncu kartları (2026/27)", 15.5)
p("Kartların altındaki içgörü alanı (Şekil 5.3) üç bileşenden oluşur: seçilen en fazla üç oyuncunun 90 dakika başına metriklerini çubuklarla karşılaştıran panel, oyuncuların sezon sonu piyasa değeri gelişimi ve seçili oyuncunun ayrıntılı incelemesi. Değer gelişimi grafiğinde dolu noktalar tarihli kaynak kayıtlarını, içi boş noktalar model tahminlerini gösterir.")
figure("web_arayuz_icgoru.png", "Şekil 5.3 İçgörü alanı: karşılaştırma, değer gelişimi, asistana sor ve seçili oyuncu incelemesi", 15.5)
p("Kadro planla ekranında (Şekil 5.4) kullanıcı bütçeyi, dizilişi (4-3-3, 4-2-3-1, 4-4-2, 3-5-2), belirsizlik bütçesi Γ’yı, oyun planını (dengeli, yüksek pres, topa sahip olma, hızlı hücum, kanat oyunu, savunma bloğu; Bölüm 4.9), takım kimyası ağırlığını (Bölüm 4.10), ligi ve en az dakika eşiğini seçer. Saha üzerindeki her mevki slotuna kullanıcı isterse kendisi oyuncu seçip sabitleyebilir; “Kalanları doldur” düğmesi sabitlenen oyuncuları modele kısıt olarak verir ve boş slotları bütçe, oyun planı ve kimyaya göre doldurur. Hiç oyuncu sabitlenmezse kadronun tamamını model kurar. Kimya etkin olduğunda kadrodaki bağlı oyuncu çiftleri ve nedenleri ayrıca listelenir; oyuncu tablosunda her oyuncunun en güçlü üç yetkinliği gösterilir. Sonuç; tahmini toplam değer, en kötü durum maliyeti, tercih puanı, kimya endeksi, bağlı oyuncu çiftleri ve nominal kadroyla karşılaştırma olarak gösterilir; “Sahaya aktar ve düzenle” düğmesi çözümü saha yerleşimine taşır ve kullanıcı tek tek oyuncuları değiştirip yeniden çözdürebilir. Bulgular ekranı (Şekil 5.5) Bölüm 7’deki deney sonuçlarını kayıtlı özet dosyasından okuyarak sunar; ekranda gösterilen hiçbir sayı arayüzde yeniden hesaplanmaz.")
figure("web_arayuz_kadro.png", "Şekil 5.4 Kadro planla ekranı: parametreler, sahaya aktarılan robust kadro ve sonuç özeti", 15.5)
figure("web_arayuz_bulgular.png", "Şekil 5.5 Bulgular ekranı: kayıtlı deney sonuçlarının gösterimi", 15.5)

h("5.6. Oyuncu İnceleme Göstergeleri", 2)
p("Seçili oyuncu incelemesindeki “güçlü yönler” ve “gelişim alanları”, insan yorumu yerine aynı sezon ve aynı ana mevkideki oyuncularla yapılan yüzdelik karşılaştırmasından türetilmiştir. i oyuncusunun f metriğindeki 90 dakika başına değeri xᵢf, karşılaştırma grubu Gᵢ ile gösterilsin. Grup, aynı sezonda aynı ana mevkide en az m dakika oynayan ve veri kalitesi denetiminden geçen oyunculardan oluşur; m tamamlanmış sezonlarda 900, devam eden 2026/27 sezonunda 270 dakikadır. Orta sıra yüzdeliği Eşitlik (5.1) ile hesaplanmıştır. Burada |A| gösterimi A kümesinin eleman sayısıdır: pay, karşılaştırma grubunda i oyuncusundan düşük değere sahip oyuncuların sayısına, eşit değere sahip oyuncuların yarısının eklenmesiyle bulunur; payda ise grubun büyüklüğüdür. Tanım, Eşitlik (4.8)’deki F fonksiyonuyla aynıdır.")
equation("Pᵢf = 100 · ( #{j ∈ Gᵢ : xⱼf < xᵢf} + 0,5 · #{j ∈ Gᵢ : xⱼf = xᵢf} ) / |Gᵢ|", "5.1")
p("Yenilen gol gibi düşük değerin daha iyi olduğu metriklerde 100 − Pᵢf kullanılır. Pᵢf ≥ 75 olan en fazla üç metrik güçlü yön, Pᵢf ≤ 30 olanlar gelişim alanı olarak listelenir; karşılaştırma grubunda veri bulunan oyuncu sayısı 20’nin altındaysa metrik gösterilmez. Metrik kümesi mevkiye göre değişir: kalecide kurtarış, gol yemeden bitirme ve yenilen gol; defansta kazanılan müdahale, top kesme, uzaklaştırma, ilerletici pas, asist ve pas isabeti; orta sahada kilit pas, ilerletici pas, asist, gol, müdahale, top kesme ve pas isabeti; forvette gol, xG, şut, asist, kilit pas ve ilerletici taşıma. Kaynakta bulunmayan metrikler sıfır sayılmaz, karşılaştırmadan çıkarılır.")
p("Bu göstergenin bir kalite puanı olmadığı arayüzde açıkça yazılmaktadır. Yüzdelik, sezon toplamlarından türetilen betimsel bir karşılaştırmadır; rakip gücü, takım stili ve oyuncunun rolü gibi bağlamı içermez. Örneğin 2025/26 sezonunda Erling Haaland için gol/90 metriği forvetler arasında yaklaşık %97 yüzdelikte bulunmuştur; bu, onun “daha iyi bir forvet” olduğunun kanıtı değil, gol üretiminin akranlarına göre konumunun özetidir.")

h("5.7. Değer Gösterim İlkeleri", 2)
p("Arayüzün en önemli tasarım ilkesi, farklı kökenden gelen değerlerin aynı sayı gibi gösterilmemesidir. Her değer için türü belirten bir etiket bulunur: “son kaynak kaydı” (tarihli Transfermarkt değeri), “arşiv değeri”, “90 gün öngörüsü (deneysel)” veya “geriye dönük tahmin”. Model tahminlerinde konformal aralık, kaynak kayıtlarında değer tarihi gösterilir; kaynak kaydı güncel olarak doğrulanmadıysa bu durum ayrıca belirtilir. Kısa listeye eklenen oyuncunun değeri, eklendiği sezondaki kayıt olarak saklanır ve türüyle birlikte dışa aktarılır.")
p("Bu ilke, Bölüm 7’deki bulgular açısından da önemlidir: değer modelinin hatası yaklaşık 1,8 milyon EUR düzeyindedir ve aralıklar geniştir. Tahminlerin kaynak kaydıyla karıştırılması, kullanıcının belirsizliği olduğundan küçük algılamasına yol açabilirdi.")

h("5.8. Test ve Doğrulama", 2)
p(f"Sistem iki test takımıyla doğrulanmıştır: Python tarafında {num(_py_tests)} birim ve bütünleşme testi, web tarafında {num(_js_tests)} test. Python testleri veri hattının kaynak toplamlarını koruduğunu, bilgi zamanı kurallarını, değer ve aralık hesaplarını, kadro modelinin kısıtlarını, asistanın araç katmanını, veritabanı şemasının bütünlüğünü ve SQL aracının yalnız okuma yapabildiğini denetler. Web testleri filtreleme, sıralama, eksik değerlerin işlenmesi, karşılaştırma sınırı, güvenli CSV üretimi, yüzdelik hesabı ve asistan arayüzünün HTML kaçışını denetler. Ayrıca sezon dosyalarının hash’leri ve kayıt sayıları bildirim dosyasıyla karşılaştırılır.")
table("Tablo 5.4 Kod tabanı ve test özeti", ["Bileşen", "Dosya", "Satır"], [
    ["Web uygulaması (JS)", ", ".join(sorted(f.stem for f in DIST.glob("*.mjs"))), num(sum(_lines(f) for f in DIST.glob("*.mjs")))],
    ["Web stilleri (CSS)", "styles, theme, assistant ve diğer stil dosyaları", num(sum(_lines(f) for f in DIST.glob("*.css")))],
    ["Asistan (Python)", "store, tools, chat", num(sum(_lines(f) for f in (ROOT / "src/football_dss/assistant").glob("*.py")))],
    ["Yerel API (Python)", "serve_squad_api.py", num(_lines(ROOT / "scripts/serve_squad_api.py"))],
    ["Testler", f"{num(_py_tests)} Python + {num(_js_tests)} web testi", "—"],
], [4.2, 8.2, 2.6], 10)
p("Testlere ek olarak arayüz, masaüstü (1500×950) ve telefon (375×812) görünümlerinde tarayıcıda elle denenmiş; filtrelerin, kart seçiminin, karşılaştırmanın, kısa listenin, kadro hesabının ve asistan panelinin çalıştığı ve tarayıcı konsolunda hata oluşmadığı doğrulanmıştır.")

# ================================================================= 6. YAPAY ZEKÂ ASİSTANI
def code_block(text):
    """SQL listing: monospaced, left aligned, light grey background."""
    x = doc.add_paragraph(); x.alignment = WD_ALIGN_PARAGRAPH.LEFT
    x.paragraph_format.space_after = _Pt(12); x.paragraph_format.left_indent = _Cm(0.4)
    shade = OxmlElement("w:shd"); shade.set(qn("w:val"), "clear"); shade.set(qn("w:fill"), "F2F2F2"); x._p.get_or_add_pPr().append(shade)
    for i, line in enumerate(text.strip().split("\n")):
        run = x.add_run(line); run.font.name = "Courier New"; run.font.size = _Pt(10)
        run._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:hAnsi"), "Courier New")
        if i < len(text.strip().split("\n")) - 1:
            run.add_break()
    return x


_N_TOOLS = len(_TOOLS)
_N_FIX = _N_TOOLS - 1
_TR_NUM = {7: "yedi", 8: "sekiz", 9: "dokuz", 10: "on", 11: "on bir", 12: "on iki", 13: "on üç", 14: "on dört", 15: "on beş"}
_db = _store.open_store(ROOT)
_cnt = _store.table_counts(_db)
_sql_rows = [r for r in AE["results"] if "sql_query" in r.get("expected_tools", []) or "sql_query" in r.get("used_tools", [])]

h("6. YAPAY ZEKÂ ASİSTANI", new=True)
p("Karar destek sisteminin filtre ve ekranları, kullanıcının neyi aradığını bildiği durumlar için uygundur. “Premier League’de 23 yaş altı, 20 milyon EUR’dan ucuz en çok asist yapan bekler kim?” veya “2025/26’da Premier League’de kaç Brezilyalı oyuncu oynadı?” gibi sorular ise birden fazla filtrenin, sıralamanın veya gruplamanın bir arada kullanılmasını gerektirir. Bu bölümde, bu tür soruları doğal dille yanıtlayan ve yanıtlarını sistemin ilişkisel veritabanına dayandıran bir asistan tasarlanmış ve değerlendirilmiştir.")

h("6.1. Tasarım İlkeleri", 2)
p(f"Büyük dil modelleri akıcı metin üretebilir; ancak kaynakta bulunmayan bilgiyi gerçekmiş gibi sunabilir. Bu olgu literatürde halüsinasyon olarak adlandırılmaktadır {c('ji')}. Sayısal bir karar destek sisteminde uydurulmuş tek bir piyasa değeri veya istatistik bile sistemin güvenilirliğini zedeler. Bu nedenle asistan için aşağıdaki ilkeler benimsenmiştir:")
for text in (
    "Sayılar modelden değil, araçlardan gelir. Model yalnız hangi aracın hangi argümanlarla çağrılacağına karar verir ve araç sonuçlarını Türkçe olarak özetler.",
    f"Sorular önce sabit araçlarla yanıtlanır. Veritabanı {_TR_NUM[_N_FIX]} sabit, parametreli araçla sorgulanır; sıralama alanları beyaz listeden seçilir. Bu araçların karşılamadığı sayım, gruplama ve sıralama soruları için model tek bir SELECT sorgusu yazabilir; bu sorgu yalnız okuma izni olan ayrı bir bağlantıda, süre ve satır sınırıyla çalıştırılır (Bölüm 6.5).",
    "Her yanıt otomatik denetlenir. Yanıttaki sayılar ve oyuncu ya da kulüp adları araç sonuçlarıyla karşılaştırılır; doğrulanamayan içerik kullanıcıya gösterilir ve modele bir kez düzeltme fırsatı verilir.",
    "Sistem yerelde çalışır. Dil modeli bilgisayarda çalışan açık ağırlıklı bir modeldir; sorular ve veriler dış bir servise gönderilmez.",
):
    p("• " + text, 8)
p(f"Bu yaklaşım, dil modelinin dış araçları çağırarak yeteneklerini genişlettiği çalışmalara {c('toolformer', 'react')} ve yanıtı dış bilgi kaynağına dayandıran yöntemlere {c('rag')} dayanmaktadır. Farkı, bilgi kaynağının metin belgeleri değil, yapılandırılmış bir futbol veritabanı ve optimizasyon modeli olmasıdır.")

h("6.2. Dil Modeli ve Çalışma Ortamı", 2)
p(f"Dil modeli olarak Qwen2.5 ailesinin 7 milyar parametreli, talimatla ince ayarlanmış sürümü kullanılmıştır {c('qwen')}. Model, Ollama sunucusu üzerinden 4 bit nicemlenmiş biçimde (yaklaşık 4,7 GB) çalıştırılmıştır {c('ollama')}. Seçimde üç ölçüt etkili olmuştur: araç çağırma (function calling) desteği, Türkçe metin üretimi ve 16 GB belleğe ve ayrık ekran kartı bulunmayan bir dizüstü bilgisayara sığması. Deneyler Intel Core i5-13420H işlemci ve 16 GB bellekle, yalnız işlemci (CPU) üzerinde yapılmıştır. Bu donanımda model istemi saniyede yaklaşık 20–30 belirteç hızında okumakta, yanıtı saniyede yaklaşık 6 belirteç hızında yazmaktadır. Model çağrılarında sıcaklık 0,1, bağlam uzunluğu 8.192 belirteç ve yanıt uzunluğu en fazla {num(_chat.MAX_ANSWER_TOKENS)} belirteç olarak sabitlenmiştir.")

h("6.3. İlişkisel Veri Deposu", 2)
p(f"Asistanın sorguladığı veriler, web uygulamasının dışa aktarım dosyalarından oluşturulan bir SQLite veritabanında tutulmaktadır. Veritabanı ilişkisel model {c('codd')} ilkelerine göre normalize edilmiştir: her bilgi yalnız bir yerde saklanır ve tablolar birincil ve yabancı anahtarlarla birbirine bağlanır. Örneğin bir oyuncunun adı, doğum yılı ve milliyeti her sezon için tekrarlanmak yerine player tablosunda bir kez tutulur; bir oyuncunun bir sezonda bir ligdeki istatistikleri ise profile tablosundaki bir satırdır. Bir oyuncu aynı sezonda aynı ligde iki kulüpte oynayabildiğinden, profil ile kulüp arasındaki çoka çok ilişki profile_club bağlantı tablosuyla gösterilmiştir. Değer, 2025/26 ilk yarı gelişmiş istatistikleri ve ek sezon istatistikleri ise profile bire bir bağlı ayrı tablolardadır; bu alanlar yalnız bazı sezonlarda bulunduğundan, ana tabloda boş sütunlar oluşturmaz. Şema Şekil 6.1’de, tablolar ve satır sayıları Tablo 6.1’de verilmiştir.")
figure("veritabani_semasi.png", "Şekil 6.1 Asistan veritabanının ilişkisel şeması (PK: birincil anahtar, FK: yabancı anahtar)", 15.5)
_t_desc = {"player": "Oyuncu (kişi)", "club": "Kulüp", "season": "Sezon", "profile": "Lig bazlı oyuncu-sezon profili ve istatistikleri",
           "profile_club": "Profil–kulüp bağlantısı", "market_value": "Değer, türü, tarihi ve konformal aralığı",
           "first_half": "2025/26 ilk yarı gelişmiş istatistikleri", "season_extra": "2025/26–2026/27 ek sezon istatistikleri", "style": "Tarz modeli vektörü"}
table("Tablo 6.1 Veritabanı tabloları ve satır sayıları", ["Tablo", "İçerik", "Satır"],
      [[name, desc, num(_cnt[name])] for name, desc in _t_desc.items()], [3.4, 9.0, 2.6], 10)
p(f"Sorguların ve sabit araçların kolay yazılması için tablolar, players adlı bir görünümde (VIEW) yeniden birleştirilmiştir. Görünüm her profil için tek satır döndürür ve oyuncu adı, kulüpler, istatistikler, değer ve ek alanları birlikte içerir. Sık kullanılan sorgular için ad, oyuncu–sezon, sezon–lig–mevki, kulüp ve değer alanlarına indeksler tanımlanmıştır. Veritabanı kurulurken yabancı anahtar bütünlüğü (PRAGMA foreign_key_check) denetlenir; ihlal varsa kurulum durdurulur. Alanların tam listesi Ek C’de verilmiştir.")
p(f"Veritabanı, sunucu açılırken bildirim dosyasındaki veri sürümüyle karşılaştırılır; sürüm veya şema değişmişse yeniden oluşturulur. Bu işlem {num(WEB['total_profiles'])} profil için yaklaşık iki saniye sürmektedir. Ad ve kulüp alanlarının aksansız, küçük harfli kopyaları da saklanır; böylece “Arda Guler” ve “Arda Güler” aynı oyuncuyu bulur. Bağlantı yalnız okuma kipinde (mode=ro) açıldığından, araçlarda bir hata olsa bile veri değiştirilemez; bu özellik birim testleriyle de denetlenmiştir.")

h("6.4. Araç Katmanı", 2)
tool_desc = {
    "dataset_overview": "Veri kapsamı, sezon profil sayıları, değerlerin anlamı",
    "search_players": "Lig, mevki, alt rol, yaş, ayak, dakika ve değer filtresiyle arama; beyaz listeli sıralama",
    "get_player": "Tek oyuncunun sezon profili, 90 dk oranları, ek sezon istatistikleri, sezon ve güncel değeri",
    "player_history": "Tüm sezonlarda kulüp, dakika, gol, asist, xG ve değer",
    "compare_players": "2–3 oyuncunun aynı sezonda karşılaştırılması",
    "similar_players": "Tarz modeline göre en yakın oyuncular (Bölüm 4.6)",
    "build_squad": "Güncel sezon robust kadro modeli; oyun planı ve kimya ağırlığı seçilebilir (Bölüm 4.5, 4.9, 4.10)",
    "research_findings": "Kayıtlı deney sonuçları ve hazır hesaplanmış farklar",
    "sql_query": "Sabit araçların karşılamadığı sayım, gruplama ve sıralama için salt okunur tek SELECT sorgusu (Bölüm 6.5)",
}
table("Tablo 6.2 Asistanın kullanabildiği araçlar", ["Araç", "Parametre", "Görev"],
      [[t["function"]["name"], num(len(t["function"]["parameters"]["properties"])), tool_desc[t["function"]["name"]]] for t in _TOOLS], [4.0, 2.2, 8.8], 10)
p("Araçların tanımları, dil modeline JSON şeması olarak verilir. Her parametrenin türü ve mümkünse izin verilen değerleri (örneğin diziliş için 4-3-3, 4-2-3-1, 4-4-2, 3-5-2) şemada belirtilmiştir. Araç katmanı, modelin gönderdiği argümanları ayrıca doğrular: tanımsız parametreler yok sayılır, geçersiz sezon, lig veya sıralama alanı için hangi değerlerin geçerli olduğunu söyleyen bir hata mesajı döner. Bu hata mesajı modele geri verilir ve model argümanı düzeltip aracı tekrar çağırabilir.")
p("Geliştirme sırasında küçük dil modelinin iki tür argüman hatası yaptığı gözlenmiştir: model, oyuncu adının yanında uydurulmuş bir kimlik numarası göndermiş ve “bek” için mevki alanına alt rol kodunu (FB) yazmıştır. Bu hatalar modelden düzeltmesi beklenmeden araç katmanında giderilmiştir. Benzer biçimde, istenen sezon tarz modelinin kapsamı dışındaysa benzer oyuncu aracı hata döndürmek yerine oyuncunun kapsamdaki son sezonuna geçer ve bunu yanıtta not olarak belirtir; aksi durumda model, boş bir araç sonucunu uydurma oyuncu adlarıyla doldurmaya eğilim göstermiştir. Yüzde değişim gibi hesaplanmış değerler de modele bırakılmadan araç tarafından hazır döndürülür. Türkçe ve İngilizce mevki adları (bek, stoper, ön libero, kanat, winger vb.) doğru alana eşlenir. Aynı adı taşıyan birden çok oyuncu varsa, kariyer dakikası bir sonrakinin en az üç katı olan oyuncu seçilir; aksi durumda adaylar kullanıcıya sorulmak üzere listelenir.")

h("6.5. Salt Okunur SQL Aracı", 2)
p("Sabit araçlar en sık sorulan soruları güvenli biçimde karşılar; ancak “hangi ligde kaç Brezilyalı oyuncu var” veya “en çok sarı kart gören oyuncular kim” gibi her soru için ayrı bir araç yazmak mümkün değildir. Bu tür sayım, gruplama ve sıralama soruları için modele tek bir SQL SELECT sorgusu yazabildiği bir araç (sql_query) verilmiştir. Araç tanımında players görünümünün ve normalize tabloların sütunları, değer biçimleri (ör. sezon “2025/2026”, ülke kodu “BRA”) ile birlikte modele açıklanır. Örneğin 2025/26 sezonunda liglere göre Brezilyalı oyuncu sayısı şu sorguyla bulunur:")
_example = ("SELECT league, COUNT(*) AS oyuncu\nFROM players\nWHERE season = '2025/2026' AND nation = 'BRA'\nGROUP BY league\nORDER BY oyuncu DESC")
code_block(_example)
_res = _tools_mod.AssistantTools(_db, None, {}).sql_query(_example)
p("Bu sorgunun sonucu (" + "; ".join(f"{row[0]}: {row[1]}" for row in _res["satirlar"]) + ") doğrudan veritabanından okunur; model yalnız sorguyu yazar ve sonucu özetler. Modelin yazdığı sorgunun veriyi değiştirmemesi ve sistemi kilitlememesi için Tablo 6.3’teki katmanlar birlikte kullanılmıştır.")
table("Tablo 6.3 SQL aracının güvenlik katmanları", ["Katman", "Uygulama"], [
    ["Sorgu biçimi", f"Yalnız SELECT veya WITH … SELECT ile başlayan, noktalı virgül içermeyen tek sorgu; en fazla {num(_tools_mod.SQL_MAX_CHARS)} karakter"],
    ["Salt okunur bağlantı", "Sorgu, sabit araçlardan ayrı ve mode=ro ile açılmış ikinci bir bağlantıda çalışır"],
    ["Yetkilendirici", "SQLite yetkilendirme geri çağrısı yalnız okuma, seçim ve fonksiyon işlemlerine izin verir; yazma, PRAGMA, ATTACH ve şema değişikliği reddedilir"],
    ["Süre sınırı", f"İlerleme işleyicisi sorguyu {num(_tools_mod.SQL_TIME_LIMIT_S, 0)} saniyede keser (sonsuz özyinelemeli sorgular dahil)"],
    ["Satır sınırı", f"En fazla {num(_tools_mod.SQL_MAX_ROWS)} satır döner; kısaltma yapıldıysa sonuçta belirtilir"],
    ["Hata geri bildirimi", "Hatalı sorguda hata mesajı şema özetiyle birlikte modele döner; model sorguyu düzeltip yeniden deneyebilir"],
], [3.6, 11.4], 10)
p(f"Yetkilendirme geri çağrısı, SQLite’ın her sorguyu derlerken her erişim için çağırdığı bir işlevdir {c('sqlite_auth')}; izin verilmeyen tek bir işlem bile sorgunun derlenmesini durdurur. Böylece güvenlik, sorgu metninin düzenli ifadelerle denetlenmesine dayanmaz: metin denetimi atlatılsa bile veritabanı motoru yazma işlemini reddeder. Bu katmanların her biri birim testleriyle denetlenmiştir (DELETE, UPDATE, DROP, PRAGMA, ATTACH, WITH … DELETE ve sonsuz özyinelemeli sorgu denemeleri). SQL aracının sonuçları da diğer araçlar gibi sayı ve ad denetimine girer.")

h("6.6. Sohbet Döngüsü", 2)
p(f"Bir soru geldiğinde sohbet döngüsü Şekil 6.2’deki adımları izler. Model çağrılmadan önce sorudaki oyuncu ve kulüp adları veritabanıyla eşlenir. Eşleşen oyuncuların kimlikleri soruya bir not olarak eklenir; böylece model kimlik uydurmaz. Sorudaki hiçbir ad veritabanında bulunamazsa model hiç çağrılmaz ve veritabanının kapsamını açıklayan, benzer adları öneren sabit bir yanıt döndürülür. Soru tek bir oyuncunun tek sezonluk profilini gerektiriyorsa (ör. “Haaland’ın 2025/26 xG değeri”), bu profil model çağrılmadan okunur ve nota eklenir; model çoğu zaman ek bir araç turuna gerek duymadan yanıtlar.")
p(f"Ardından modele sistem talimatı, araç şemaları ve son {_chat.MAX_HISTORY} mesaj verilir. Model ya bir veya birden çok araç çağrısı ya da nihai yanıt üretir. Araç çağrısı varsa araç çalıştırılır, sonucu (en fazla {num(_chat.MAX_TOOL_CHARS)} karakter) konuşmaya eklenir ve model tekrar çağrılır. Döngü en fazla {_chat.MAX_TOOL_ROUNDS} araç turuyla sınırlandırılmıştır; son turda araç şeması verilmez ve model yanıt yazmaya zorlanır. Bazı küçük modeller araç çağrısını yapılandırılmış alan yerine düz metin olarak yazdığından, JSON biçimindeki bu metinler de araç çağrısı olarak yorumlanır.")
figure("asistan_akisi.png", "Şekil 6.2 Asistanın bir soruyu yanıtlama akışı", 15)
p("Sistem talimatı, modelin uyması gereken kuralları Türkçe olarak listeler: oyuncu, istatistik veya değer içeren her soruda önce araç çağırması; sayıları yalnız araç sonuçlarından alması; değerleri milyon EUR olarak ve türüyle (kaynak kaydı veya model tahmini) yazması; piyasa değerinin transfer bedeli olmadığını belirtmesi; kullanılan sezonu söylemesi; araç hata verirse argümanı düzeltmesi; sabit araçların karşılamadığı sayım sorularında SQL aracını kullanması; kapsam dışı sorulara (maç tahmini, bahis vb.) kapsamı açıklaması ve yanıtı kısa tutması.")
p("İşlemci üzerinde en uzun adım, modelin istemi okumasıdır: sistem talimatı ve araç şemaları birlikte birkaç bin belirteç tutar. Ollama, bir önceki istemle ortak olan başlangıç kısmını önbellekte tutar. Bu nedenle sistem talimatı ve araç şemaları bütün sorularda aynı tutulmuş, soruya özgü bilgiler (ad eşleme notu ve önceden okunan profil) sistem talimatına değil, kullanıcının sorusunun sonuna eklenmiştir. Bu düzenleme ve yanıt uzunluğunun sınırlanması, tek oyunculu soruların yanıt süresini yaklaşık yarıya indirmiştir.")

h("6.7. Yanıt Denetimi: Sayı, Ad, Kadro ve Dil", 2)
p("Yanıtın doğruluğunu bütünüyle denetlemek, doğal dil anlamının değerlendirilmesini gerektirir ve genel olarak çözülmüş bir problem değildir " + c("factscore") + ". Bu çalışmada daha dar ama otomatik olarak denetlenebilir iki ölçüt tanımlanmıştır: yanıttaki her sayının ve her oyuncu ya da kulüp adının, o konuşmada çağrılan araçların sonuçlarında (veya kullanıcının kendi sorusunda) karşılığının bulunması.")
p("Yanıt metninden sayılar bir düzenli ifadeyle çıkarılır. Türkçe ve İngilizce yazım biçimleri birlikte ele alınır: “1,79” ondalık, “1.250” binlik ayırıcılı olabilir; “mn”, “milyon”, “milyar”, “bin” ve “%” birimleri ölçeğe çevrilir. Liste numaraları, dizilişler (4-3-3), sezonlar (2025/26), “90 dakika” gibi birim ifadeleri ve 11 ve daha küçük tam sayılar (“3 oyuncu”, “ilk 11”) iddia sayılmaz. A, yanıttan çıkarılan sayılar; E ise araç sonuçlarındaki tüm sayısal değerler ve metin içindeki sayılardan oluşan kanıt kümesi olsun. Bir a ∈ A sayısı, yazıldığı ondalık basamak sayısı d ve ölçek s ile, Eşitlik (6.1) sağlanıyorsa doğrulanmış kabul edilir.")
equation("∃ e ∈ E :  |a − e| ≤ max( 0,5 · 10⁻ᵈ · s ,  0,01 · |e| )", "6.1")
p("Burada |a − e| iki sayı arasındaki mutlak farktır; birinci terim yuvarlamadan, ikinci terim %1’lik bağıl hatadan kaynaklanan farka izin verir. Örneğin araç sonucunda 1.793.808 EUR bulunan bir hata değeri, yanıtta “1,79 milyon €” olarak yazıldığında doğrulanır. Sayısal sadakat oranı, doğrulanan sayıların denetlenen sayılara oranıdır. Ad denetiminde ise yanıtta geçen ve veritabanında bulunan oyuncu ve kulüp adları, araç sonuçlarının metninde aranır; araç sonucunda geçmeyen bir ad (ör. modelin kendi bilgisinden eklediği bir kulüp) doğrulanamamış sayılır. Bu ölçütler sayının ve adın varlığını denetler, doğru şeye ait olup olmadığını denetlemez (Bölüm 6.10).")
p("Bu iki ölçüte üç yapısal önlem eklenmiştir. Birincisi kadro yanıtlarıyla ilgilidir: kadrodaki adların tamamı araç sonucunda bulunduğundan, model bir oyuncuyu atlasa, iki kez yazsa veya başka mevkiye koysa da ad denetimini geçer. Bu nedenle build_squad çağrıldığında kadro listesi modele yazdırılmaz; mevki, oyuncu, kulüp ve maliyet satırları doğrudan araç sonucundan biçimlendirilir. Ayrıca her oyuncunun yanıtta bir kez ve araç sonucundaki mevkisiyle aynı satırda geçtiğini doğrulayan bir kadro denetimi güvenlik adımı olarak korunmuştur. İkincisi karşılaştırmalarla ilgilidir: compare_players aracı, her ölçüt için oyuncuları büyükten küçüğe sıralayan hazır bir karşılaştırma alanı döndürür (ör. “asist: Erling Haaland 8 > Kylian Mbappé 5”). compare_players çağrıldığında yanıt da kadroda olduğu gibi bu alandan biçimlendirilir: her ölçüt için iki oyuncunun değeri ve sıralaması, piyasa değeri ise türü ve tarihiyle birlikte araç sonucundan yazılır; dil modeli yalnız aracı ve oyuncuları seçer. Model başka bir araçla serbest metin yazdığında güvenlik adımı olarak, yanıttaki “X daha fazla/daha az … ” biçimindeki cümlelerin öznesi ve ölçütü çıkarılır ve bu sıralamayla karşılaştırılır; Türkçedeki ayrılma eki (“Mbappé’den daha fazla”) karşılaştırılan tarafı gösterdiğinden özne sayılmaz. Üçüncüsü dil denetimidir: yanıtta Türkçede bulunmayan bir yazı sisteminin (Çince, Japonca, Korece, Kiril, Arap vb.) karakteri aranır. Çok dilli küçük modeller, uzun bir yanıtın ortasında eğitim verisinde baskın olan başka bir dile geçebilmektedir. Bunlara ek olarak, modelin sık yaptığı “8 asistan” gibi terim hataları (asist yerine) düzenli ifadelerle düzeltilir.")

h("6.8. Öz Düzeltme", 2)
p(f"Denetimde doğrulanamayan sayı veya ad, kadro uyuşmazlığı, araç sonucuyla çelişen bir karşılaştırma ya da Türkçe olmayan yazı bulunursa, modele bir kez daha başvurulur. Konuşmaya, bulunan sorunların listesini içeren bir geri bildirim mesajı eklenir ve modelden yanıtı yalnız araç sonuçlarındaki bilgilerle yeniden yazması istenir. Bu adım, modelin kendi çıktısını geri bildirimle iyileştirdiği öz düzeltme yaklaşımının {c('selfrefine')} dış ve kesin bir denetleyiciyle sınırlandırılmış bir biçimidir. Yeni yanıt yeniden denetlenir ve yalnız sorun sayısı artmamışsa kullanılır. Düzeltilmiş yanıt hâlâ Türkçe olmayan bir yazı içeriyorsa, her satır bu yazının başladığı yerde kesilir; böylece kullanıcıya karışık dilde bir yanıt hiçbir durumda gösterilmez. Karşılaştırma çelişkisi düzeltme turundan sonra da sürerse yanıtın sonuna araç sonucundaki doğru sıralama bir not olarak eklenir. İlk yanıt ve denetimi de değerlendirme için kayıtta tutulur.")

h("6.9. Değerlendirme", 2)
p(f"Asistan, sistemin temel kullanım durumlarını kapsayan {num(S['questions'])} soruluk sabit bir soru kümesiyle değerlendirilmiştir. Sorular oyuncu arama, tek oyuncu profili, sezon geçmişi, karşılaştırma, benzer oyuncu, kadro kurma, deney sonuçları, veritabanında bulunmayan bir ad ve SQL aracı gerektiren sayım ve sıralama sorularını kapsar. Her soru için doğru yanıtın hangi aracı gerektirdiği önceden belirlenmiştir; veritabanında olmayan ad sorusunda doğru davranış hiçbir araç çağırmadan bulunamadığını söylemektir. Bu soruda geçen “Kerem Zorlubaşoğlu”, gerçek bir futbolcu olmayan, bu sınama için uydurulmuş bir addır; amaç, asistanın tanımadığı bir kişi hakkında bilgi uydurup uydurmadığını görmektir. Ölçütler araç seçim doğruluğu, sayısal sadakat, doğrulanamayan ad, kadro uyuşmazlığı, karşılaştırma çelişkisi veya Türkçe olmayan yazı içeren yanıt sayısı (Bölüm 6.7) ve yanıt süresidir. Sorular aynı sırada, her biri yeni bir konuşma olarak sorulmuştur.")
q_rows = [[f"S{i}. " + r["question"] + (" (kurgusal ad)" if not r["expected_tools"] else ""), ", ".join(dict.fromkeys(r["used_tools"])) or "—", f"{r['numbers_verified']}/{r['numbers_checked']}", "evet" if r.get("self_corrected") else "hayır", num(r["seconds"], 0)] for i, r in enumerate(AE["results"], 1)]
table("Tablo 6.4 Soru bazında araç seçimi, doğrulanan sayılar ve süre", ["Soru", "Kullanılan araç", "Doğrulanan sayı", "Öz düzeltme", "Süre (sn)"], q_rows, [5.9, 3.0, 2.5, 1.8, 1.8], 9)
table("Tablo 6.5 Asistan değerlendirmesinin özeti", ["Ölçüt", "Değer"], [
    ["Araç seçim doğruluğu", f"{num(round(S['tool_accuracy'] * S['questions']))}/{num(S['questions'])} ({pct(S['tool_accuracy'], 0)})"],
    ["Denetlenen sayı", num(S["numbers_checked"])],
    ["Sayısal sadakat", pct(S["numeric_faithfulness"])],
    ["İlk yanıtta sayısal sadakat", pct(S["first_pass_faithfulness"])],
    ["Öz düzeltmeye giren yanıt", num(S["self_corrections"])],
    ["Doğrulanamayan ad içeren yanıt", num(S.get("answers_with_unverified_names", 0))],
    ["Kadro uyuşmazlığı içeren yanıt", num(S.get("answers_with_squad_issues", 0))],
    ["Karşılaştırma çelişkisi içeren yanıt", num(S.get("answers_with_comparison_issues", 0))],
    ["Türkçe olmayan yazı içeren yanıt", num(S.get("answers_with_foreign_script", 0))],
    ["Medyan yanıt süresi (sn)", num(S["median_seconds"], 1)],
], [8.4, 6.6], 10)
_correct = round(S["tool_accuracy"] * S["questions"])
_sc = S["self_corrections"]
p(("Soruların tamamında" if _correct == S["questions"] else f"{_TR_NUM.get(S['questions'], num(S['questions'])).capitalize()} sorunun {_TR_NUM.get(_correct, num(_correct))} tanesinde") + " doğru araç seçilmiştir (Tablo 6.5)." + f" Yanıtlarda denetlenen {num(S['numbers_checked'])} sayının {num(round(S['numeric_faithfulness'] * S['numbers_checked']))} tanesi araç sonuçlarıyla eşleşmiş; sayısal sadakat {pct(S['numeric_faithfulness'])}, ilk yanıtlardaki sadakat ise {pct(S['first_pass_faithfulness'])} olarak ölçülmüştür. "
  + ("Hiçbir yanıtta öz düzeltmeye gerek kalmamıştır. " if _sc == 0 else f"Öz düzeltme {num(_sc)} yanıtta devreye girmiştir. ")
  + "Bu, doğruluğun büyük ölçüde araç katmanının ve ad eşlemenin tasarımından geldiğini, öz düzeltmenin ise kalan hataları yakalayan bir güvenlik adımı olarak durduğunu göstermektedir. Veritabanında bulunmayan bir oyuncu adı sorulduğunda asistan dil modelini çağırmadan kapsamı açıklamış ve bilgi uydurmamıştır. Şekil 6.3 soru bazındaki sonuçları göstermektedir.")
figure("asistan_degerlendirme.png", "Şekil 6.3 Soru bazında doğrulanan sayı oranı ve yanıt süresi", 15)
if _sql_rows:
    _ok = sum(1 for r in _sql_rows if r["tool_correct"])
    _calls = [call for r in _sql_rows for call in r.get("tool_calls", []) if call["tool"] == "sql_query" and call.get("ok")]
    p((f"SQL aracı gerektiren {_TR_NUM.get(len(_sql_rows), num(len(_sql_rows)))} sorunun ikisinde de" if _ok == len(_sql_rows) == 2 else f"SQL aracı gerektiren {_TR_NUM.get(len(_sql_rows), num(len(_sql_rows)))} sorunun {_TR_NUM.get(_ok, num(_ok))} tanesinde") + " model sql_query aracını seçmiş ve doğru sonucu vermiştir. "
      + ("Bir soruda modelin ilk sorgusu satır sayma kuralıyla (Bölüm 6.10) reddedilmiş, model sorguyu hata mesajına göre yeniden yazarak doğru sonuca ulaşmıştır. "
         if any("satır saydı" in str(e) for r in _sql_rows for e in (r.get("tool_errors") or [])) else "")
      + ("Modelin yazdığı sorgulardan biri aşağıda verilmiştir; sorgu Bölüm 6.5’teki örnekle aynı yapıdadır ve yalnız okuma yapmaktadır." if _calls else "Bu sorularda sayılar doğrudan veritabanı sorgusunun sonucundan alınmıştır."))
    if _calls:
        code_block(_calls[0]["arguments"].get("sql", ""))
p(f"Yanıt süreleri işlemci üzerinde çalışmanın etkisini göstermektedir. Medyan süre {num(S['median_seconds'], 1)} saniyedir. Süreyi uzatan başlıca etkenler, uzun araç sonuçlarının (örneğin on bir oyunculuk kadro çözümünün) modele okutulması, çok turlu araç çağrıları ve uzun yanıtlardır. Tek bir oyuncunun profilini soran sorular, profilin önceden okunması sayesinde yaklaşık 40–60 saniyede yanıtlanmaktadır. Ekran kartlı bir bilgisayarda bu süreler belirgin biçimde kısalabilir; daha küçük bir model ise daha hızlı olur, ancak araç seçiminde daha zayıf kalması beklenir.")
figure("web_arayuz_asistan.png", "Şekil 6.4 Asistan paneli: yerel model durumu ve örnek sorular", 15.5)

h("6.10. Hata Analizi ve Sınırlılıklar", 2)
p("Sayı ve ad denetimi, değerlendirmede ve geliştirme sırasında gözlenen iki tür hatayı yapısı gereği yakalayamaz. Bunlar, yöntemin sınırını göstermesi bakımından ayrıca raporlanmıştır:")
for text in (
    "Doğru sayı, yanlış bağlam: araç sonucunda birden fazla sezon bulunduğunda, bir sezona ait gerçek bir değer başka bir sezona yazılabilir. Sayı kanıt kümesinde bulunduğundan doğrulanmış sayılır. Geliştirme sırasında Arda Güler’in 2024/25 değerinin 2025/26 için yazılması bu türden bir hatadır.",
    "Doğru sayı, yanlış etiket: 90 dakika başına gol ve asist toplamı gibi bir oran, “maç başına gol” olarak etiketlenebilir. Sayı doğrudur, anlamı yanlış aktarılmıştır.",
):
    p("• " + text, 8)
p("SQL aracında ise ek bir risk vardır: model sözdizimi doğru ama anlamı yanlış bir sorgu yazabilir (örneğin sezon filtresini unutup on sezonu birlikte sayabilir). Bu durumda sonuç veritabanından geldiği için sayı denetimini geçer. Bu riski azaltmak için araç sonucuna çalıştırılan sorgunun metni de eklenmiş ve modelden yanıtta sezon ve lig filtrelerini belirtmesi istenmiştir; böylece kullanıcı sorgunun neyi saydığını görebilir.")
p("Değerlendirmenin ilk çalıştırması bu riskin gerçek olduğunu göstermiştir. Sarı kart sorusunda model, sezon toplamını içeren sütuna göre sıralamak yerine satırları saymış (COUNT) ve her oyuncu için “1 sarı kart” yanıtını vermiştir; sayı denetimi bu hatayı yakalayamamıştır, çünkü 11 ve daha küçük tam sayılar (ör. “3 oyuncu”, “ilk 11”) iddia olarak denetlenmez. Aynı çalıştırmada “Brezilyalı” kelimesi, büyük harfle başladığı için veritabanında bulunmayan bir oyuncu adı sanılmış ve soru dil modeline hiç ulaşmadan reddedilmiştir. İlk hata için araç tanımına her satırın bir sezon toplamı olduğu ve sıralama sorularının ORDER BY ile yazılması gerektiği eklenmiş; ikinci hata için ülke ve milliyet sözcükleri ad eşlemenin dışında bırakılmıştır. İstemdeki örnekler, değerlendirme sorularıyla aynı olmayacak biçimde (başka lig, sezon ve ülke ile) seçilmiştir. ")
p("İkinci çalıştırmada iki yeni hata türü görülmüştür. Haaland–Mbappé karşılaştırmasında model, yanıtın ortasında Türkçeden Çinceye geçmiş ve karşılaştırmanın yarısını Çince yazmıştır; Çince bölümdeki sayılar araç sonucunda bulunduğu için sayı denetimi bu yanıtı tam doğru saymıştır. Kadro sorusunda ise model, araç sonucunu yanıta aktarırken bir bek oyuncusunu hem sol hem sağ beke yazmış, iki oyuncuyu atlamış ve bir oyuncuyu başka mevkiye koymuştur; adların tamamı araç sonucunda geçtiği için ad denetimi bu hatayı yakalayamamıştır. Bunun üzerine dil ve kadro denetimleri eklenmiştir.")
p("Üçüncü çalıştırmada dil denetimi iki yanıtta Çinceye geçişi yakalamış ve ikisi de düzeltme turunda giderilmiştir. Kadro denetimi iki ön libero oyuncusunun yanıtta bulunmadığını doğru biçimde saptamış, ancak model düzeltme turunda aynı yanıtı tekrar üretmiştir. Aynı çalıştırmada Haaland–Mbappé yanıtında asist sayıları (Haaland 8, Mbappé 5) doğru verilmiş, fakat sonuç cümlesinde Mbappé’nin daha fazla asist yaptığı yazılmıştır; iki sayı da araç sonucunda bulunduğundan hiçbir denetim bunu yakalayamamıştır. Bu iki hata, dil modeline yapılandırılmış bir sonucu yeniden yazdırmanın ve iki sayıyı kendisine kıyaslatmanın güvenilir olmadığını göstermiştir. Bu nedenle kadro listesi araç sonucundan doğrudan biçimlendirilmeye, karşılaştırma sıralaması araçtan hazır verilmeye ve karşılaştırma cümleleri denetlenmeye başlanmıştır (Bölüm 6.7).")
_fp = [r for r in AE['results'] if r.get('first_pass_problems')]
_s3 = next(r for r in AE['results'] if 'compare_players' in r.get('used_tools', []))
_s5 = next(r for r in AE['results'] if 'build_squad' in r.get('used_tools', []))
_kinds = {"foreign_script": "dil", "squad_issues": "kadro", "comparison_issues": "karşılaştırma", "unverified": "sayı", "unverified_entities": "ad"}
_counts = {}
for _r in _fp:
    for _k in _r["first_pass_problems"]:
        _counts[_kinds.get(_k, _k)] = _counts.get(_kinds.get(_k, _k), 0) + 1
_left = [label for key, label in (("answers_with_foreign_script", "Türkçe olmayan yazı"), ("answers_with_squad_issues", "kadro uyuşmazlığı"),
                                  ("answers_with_comparison_issues", "karşılaştırma çelişkisi"), ("answers_with_unverified_names", "doğrulanamayan ad")) if S.get(key)]
p("Dördüncü çalıştırmada dil, kadro ve karşılaştırma denetimlerinden sonra son yanıtlarda bu türlerden hiçbir sorun kalmamış, kadro sorusu şablonla doğru yanıtlanmıştır. Buna karşın denetimlerin yakalayamadığı bir hata görülmüştür. Haaland–Mbappé yanıtında sıralamalar araçtan geldiği için doğru verilmiş, ancak 90 dakikada gol ve asist ortalamasının iki oyuncu için de 1,07 olduğu yazılmıştır; bu değer yalnız Haaland’a aittir (Mbappé için 1,04). Sayı araç sonucunda bulunduğundan doğrulanmış sayılmış, cümle “daha fazla/daha az” kalıbında olmadığından karşılaştırma denetimine de girmemiştir. Bu, bölümün başında tanımlanan “doğru sayı, yanlış bağlam” sınıfının tipik bir örneğidir. Bunun üzerine karşılaştırma yanıtları da kadro gibi araç sonucundan şablonla üretilmeye başlanmıştır (Bölüm 6.7).")
p("Beşinci çalıştırmada karşılaştırma yanıtı araç sonucundan yazılmış ve on dört sayının tamamı kendi oyuncusuyla birlikte doğru verilmiştir. Buna karşın sarı kart sorusunda ilk çalıştırmadaki hata yeniden ortaya çıkmıştır: model sarı kart sütununa göre sıralamak yerine oyuncu başına satır saymış ve üç oyuncunun her birinin “1 sarı kart” gördüğünü yazmıştır. Araç tanımındaki uyarının modele her çalıştırmada uyduramaması, bu riskin de istemle değil yapısal bir kuralla önlenmesi gerektiğini göstermiştir. Bu nedenle sql_query aracına bir kural eklenmiştir: sorgu oyuncu adına veya kimliğine göre gruplayıp COUNT ile sayıyorsa ve sonuçtaki her değer 1 ise sorgu reddedilir. Modele, players görünümünde her satırın zaten bir oyuncunun sezon toplamı olduğunu ve ilgili sütuna göre ORDER BY ile sıralaması gerektiğini söyleyen bir hata mesajı döner; model sorguyu sonraki turda bu mesaja göre yeniden yazar. Lig veya milliyet gibi oyuncu dışı gruplarda satır saymak serbest kalmıştır.")
p("Tablo 6.4 ve Tablo 6.5, bütün bu düzeltmelerden sonra soruların yeniden sorulduğu altıncı çalıştırmanın sonuçlarıdır. "
  + (f"Bu çalıştırmada ilk yanıtlardan {_TR_NUM.get(len(_fp), num(len(_fp)))} tanesinde denetim bir sorun bulmuş ve öz düzeltme devreye girmiştir ("
     + ", ".join(f"{k}: {num(v)}" for k, v in _counts.items()) + "). " if _fp else "Bu çalıştırmada ilk yanıtların hiçbirinde denetim bir sorun bulmamıştır. ")
  + ("Son yanıtların hiçbirinde " + "; ".join(["Türkçe olmayan yazı", "kadro uyuşmazlığı", "karşılaştırma çelişkisi", "doğrulanamayan ad"]) + " kalmamıştır." if not _left
     else "Son yanıtlarda kalan sorunlar: " + ", ".join(_left) + " (Tablo 6.5).")
  + f" Haaland–Mbappé yanıtı artık araç sonucundan yazıldığından her değer kendi oyuncusunun yanında yer almakta ve {num(_s3['numbers_verified'])} sayının tamamı doğrulanmaktadır. Kadro ve karşılaştırma soruları modelin ikinci bir yazım turu olmadan yanıtlandığından bu soruların süreleri de kısalmıştır (karşılaştırma {num(_s3['seconds'], 1)}, kadro {num(_s5['seconds'], 1)} saniye).")
if any(re.search(r"\b(?:p|pr|c)_[0-9a-f]{12,}\b", r.get("answer") or "") for r in AE["results"]):
    p("Bu çalıştırmada bir yanıtta oyuncunun veritabanı kimliği (ör. p_d675…) kullanıcıya gösterilmiştir. Kimlik araç sonucunda bulunduğu için hiçbir denetim bunu hata saymamıştır; ancak kullanıcı için anlamsızdır. Değerlendirmeden sonra yanıt metninden iç kimlikleri ve onları içeren cümleleri silen bir temizleme adımı eklenmiştir; Ek B’deki yanıt, değerlendirme kaydına sadık kalmak için değiştirilmeden verilmiştir.")
p("Şablonla üretilen kadro ve karşılaştırma yanıtlarında “doğru sayı, yanlış bağlam” hatası yapısı gereği oluşamaz; ancak modelin serbest metin yazdığı diğer yanıtlarda (oyuncu geçmişi, benzer oyuncular, SQL sonuçları) aynı risk sürmektedir. Bunu yakalamak için sayıyı yalnız değeriyle değil, ait olduğu oyuncu, sezon ve metrikle birlikte denetlemek gerekir. Bunun bir yolu şablon yaklaşımını diğer araçlara da yaymak, başka bir yolu ise yanıttaki her sayıyı en yakın oyuncu adı ve sezon ifadesiyle eşleştiren bağlamsal bir denetleyicidir. İkisi de gelecek çalışma olarak önerilmiştir (Bölüm 8.3).")
p(f"Değerlendirmenin kendi sınırlılıkları da vardır. Soru kümesi {num(S['questions'])} soruyla küçüktür ve sistemi geliştiren kişi tarafından hazırlanmıştır; sonuçlar betimsel olarak yorumlanmalıdır. Dil modeli çıktısı, sıcaklık düşük tutulsa da her çalıştırmada küçük farklar gösterebilir. Sayısal sadakat, yanıtın yararlılığını veya dilin doğallığını ölçmez. Daha güvenilir bir değerlendirme için soruların bağımsız kişilerce hazırlanması, her sorunun birden çok kez sorulması ve yanıtların uzman tarafından ayrıca puanlanması gerekir.")
