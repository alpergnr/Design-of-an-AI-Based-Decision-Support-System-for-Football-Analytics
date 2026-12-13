"""Thesis sections on first-half 2025/26 advanced data (3.9), competencies and playing styles (4.9), the chemistry
multi-objective squad model (4.10) and their experiments (7.6). Executed inside build_thesis.py with SECTION set to
"data", "method" or "results"."""
import json as _json
import sys as _sys

_sys.path.insert(0, str(ROOT / "src"))
from football_dss.competencies import COMPETENCIES as _COMP, METRICS as _METRICS, STYLES as _STYLES, HALF_MIN_MINUTES as _HALF_MIN  # noqa: E402
import re as _re  # noqa: E402

# squad_chemistry imports SciPy (solver); the thesis build only needs two constants, read from the source text.
_CHEM_SRC = (ROOT / "src/football_dss/squad_chemistry.py").read_text(encoding="utf-8")
_NONLINK = float(_re.search(r"^NON_LINK_WEIGHT = ([\d.]+)", _CHEM_SRC, _re.M).group(1))
_PRUNE = int(_re.search(r"^PRUNE_PER_ROLE = (\d+)", _CHEM_SRC, _re.M).group(1))

_POOL = _json.loads((ROOT / "data/processed/squad_pool_current.json").read_text(encoding="utf-8"))
_EXP_PATH = ROOT / "reports/style_chemistry_experiment.json"
_EXP = _json.loads(_EXP_PATH.read_text(encoding="utf-8")) if _EXP_PATH.exists() else None
_HALF_DL = _json.loads((ROOT / "data/raw/kaggle/football-players-stats-2025-2026/v25/download.json").read_text(encoding="utf-8"))
_FULL_MIN = 3459549
_ROLE_TR = {"CB": "Stoper", "FB": "Bek", "DM": "Ön libero", "CM": "Merkez OS", "AM": "On numara", "W": "Kanat", "ST": "Santrfor"}
_METRIC_TR = {"npg90": "penaltısız gol", "sot90": "isabetli şut", "npxg90": "penaltısız xG", "ast90": "asist", "kp90": "kilit pas",
              "xag90": "xA", "sca90": "şut yaratan aksiyon", "ppa90": "ceza sahasına pas", "prgp90": "ilerletici pas",
              "prgc90": "ilerletici taşıma", "prgr90": "ilerletici pas alma", "cmppct": "pas isabeti", "loss_per_touch": "top kaybı / temas (ters)",
              "tklw90": "kazanılan müdahale", "int90": "top kesme", "recov90": "top kazanma", "tkl90": "müdahale", "aerpct": "hava topu %",
              "aerwon90": "kazanılan hava topu", "clr90": "uzaklaştırma", "crs90": "orta", "cpa90": "ceza sahasına taşıma",
              "takeon90": "başarılı dripling", "fld90": "kazanılan faul", "onoff90": "sahadayken gol farkı (90)"}

if SECTION == "data":
    h("3.9. 2025/26 Sezonu İçin İlk Yarı Gelişmiş İstatistikleri", 2)
    cov = _POOL["coverage"]
    p(f"Bölüm 3.7’de belirtilen eksikliklerin nedeni, FBref’in 20 Ocak 2026’da Opta kökenli gelişmiş istatistikleri yayından kaldırmasıdır. Bu tarihten sonraki tüm kaynak sürümleri yalnız temel alanları içermektedir. Ancak aynı 2025/26 veri setinin bu tarihten önce oluşturulan sürümleri arşivde korunmaktadır. Kaggle arşivinde gelişmiş alanları içeren son sürüm 25 olarak belirlenmiş; sürüm 26’dan itibaren bu alanların boş olduğu doğrulanmıştır. Sürüm 25, toplam {num(_HALF_DL['total_minutes'])} oyuncu-dakikası içermektedir; bu, sezon sonu kaynağındaki {num(_FULL_MIN)} dakikanın %{num(100 * _HALF_DL['total_minutes'] / _FULL_MIN, 1)} kadarına, yani yaklaşık ilk yarıya karşılık gelir.")
    p(f"Bu sürümden xG, xA, ilerletici pas ve taşıma, kilit pas, şut yaratan aksiyon, müdahale, uzaklaştırma, top kazanma, hava topu, pas isabeti, başarılı dripling ve top kaybı alanları alınmıştır. Tam sezon kaynağında bulunan ama daha önce kullanılmayan orta, isabetli şut, kazanılan faul ve oyuncu sahadayken takımın attığı ve yediği gol alanları da eklenmiştir. Kayıtlar, Bölüm 3.2’deki kimlik kuralıyla (ad ve doğum yılı) 2025/26 profillerine bağlanmış; tam sezon alanları 2.773 profilin 2.771’ine, ilk yarı alanları en az {num(_HALF_MIN)} dakika kuralıyla güncel kadro havuzundaki {num(len(_POOL['candidates']))} adayın {num(cov['with_first_half_advanced'])} tanesine eşlenmiştir.")
    p("Bu yaklaşımın bir sınırlılığı vardır: ilk yarı istatistikleri sezonun ikinci yarısındaki form değişimini yansıtmaz. Bu nedenle iki kaynak birleştirilmemiş, oranlar her kaynağın kendi dakikasıyla hesaplanmış ve her metriğin kaynağı (tam sezon veya ilk yarı) kayıtta tutulmuştur. İlk yarıda 450 dakikanın altında oynayan oyuncularda gelişmiş metrikler eksik kabul edilmiştir.")

if SECTION == "method":
    h("4.9. Yetkinlik Puanları ve Oyun Planı Profilleri", 2)
    p("Bölüm 4.4’teki tercih puanı, yalnız güncel kaynaklarda bulunan az sayıda alanla tanımlandığından oyuncunun nasıl oynadığını ayırt etmekte sınırlıdır. Kadronun bir oyun planına göre kurulabilmesi için oyuncular dokuz yetkinlik üzerinden betimlenmiştir. Her yetkinlik birkaç metriğin 90 dakika başına (veya oran) değerinden oluşur (Tablo 4.2).")
    table("Tablo 4.2 Yetkinlikler ve oluşturan metrikler", ["Yetkinlik", "Metrikler"],
          [[label, ", ".join(_METRIC_TR.get(m, m) for m in metrics)] for label, metrics in _COMP.values()], [4.2, 10.8], 10)
    p("i oyuncusunun r alt rolündeki m metriği için orta sıra yüzdeliği Pᵢₘ, aynı sezonda aynı alt rolde en az 900 dakika oynayan referans gruba göre Eşitlik (4.8)’deki F fonksiyonuyla hesaplanır; düşük değerin daha iyi olduğu metriklerde 1 − Pᵢₘ kullanılır. Yetkinlik puanı, yetkinliği oluşturan ve oyuncuda bulunan metriklerin yüzdelik ortalamasıdır (Eşitlik 4.20).")
    equation("Cᵢₖ = 100 · (1/|Mᵢₖ|) Σ_{m ∈ Mᵢₖ} Pᵢₘ", "4.20")
    p("Oyun planı s için alt rol r’deki oyuncunun plan puanı, yetkinliklerin plana ve role özgü ağırlıklarla toplamı ile oynama süresi güvenilirliğinin toplamıdır (Eşitlik 4.21). Burada Rᵢ, oyuncunun dakikasının aynı alt roldeki yüzdeliğidir ve 0,15 ağırlık alır; yetkinlik ağırlıklarının toplamı her rol için 0,85’tir. Oyuncuda hiç metriği bulunmayan bir yetkinlik 50 (nötr) kabul edilir; böylece eksik veri oyuncuyu ne ödüllendirir ne cezalandırır. Kaleciler için bütün planlarda Bölüm 4.4’teki puan kullanılır.")
    equation("Qᵢˢ = 0,15 · Rᵢ + Σₖ w_{s,r(i),k} · Cᵢₖ ,   Σₖ w_{s,r,k} = 0,85", "4.21")
    rows = []
    for key, (label, roles) in _STYLES.items():
        for role in ("CB", "FB", "DM", "CM", "AM", "W", "ST"):
            weights = roles[role]
            rows.append([label if role == "CB" else "", _ROLE_TR[role], ", ".join(f"{_COMP[k][0].lower()} {num(100 * v)}" for k, v in sorted(weights.items(), key=lambda kv: -kv[1]))])
    table("Tablo 4.3 Oyun planlarının alt role göre yetkinlik ağırlıkları (%)", ["Oyun planı", "Alt rol", "Ağırlıklar"], rows, [3.8, 2.4, 8.8], 9)
    p("Ağırlıklar öğrenilmemiş, futbol bilgisine dayalı tasarım kararlarıdır: örneğin yüksek preste forvet ve kanatların top kazanma katkısı ağırlık kazanırken, topa sahip olmada stoper ve ön liberonun pas güvenliği ve ilerletmesi öne çıkar. Ağırlıkların keyfiliği, Bölüm 7.6’da rastgele bozulmalara karşı duyarlılık analiziyle ölçülmüştür. Kadro modelinde Eşitlik (4.9)’daki qᵢₛ yerine seçilen planın Qᵢˢ puanı kullanılır; modelin geri kalanı değişmez.")

    h("4.10. Takım Kimyası ve Çok Amaçlı Kadro Modeli", 2)
    p("Bireysel puanların toplamını en büyükleyen bir model, birbirini tanımayan oyunculardan oluşan bir kadro önerebilir. Futbolda birlikte oynamış oyuncuların uyumu ve ortak dil gibi etkenlerin önemli olduğu kabul edilir. Bu çalışmada bu etki, ölçülebilir ve açıklanabilir basit bir bağ tanımıyla modele eklenmiştir. i ve j oyuncuları arasındaki bağ bᵢⱼ ∈ [0, 1], Eşitlik (4.22) ile tanımlanmıştır. Burada δᵢⱼ⁽¹⁾ göstergesi oyuncuların güncel kulübü aynıysa, δᵢⱼ⁽²⁾ 2025/26 sezonunda aynı kulüpte oynayıp güncel kulüpleri farklıysa, δᵢⱼ⁽³⁾ ise aynı milliyettenlerse 1, aksi durumda 0 değerini alır. Bağ 1 ile sınırlandırıldığından, aynı kulüpte oynayan ve aynı milliyetten olan iki oyuncunun bağı 1’i geçmez.")
    equation("bᵢⱼ = min{1, 1,0·𝟙[aynı güncel kulüp] + 0,6·𝟙[2025/26’da aynı kulüp, güncel farklı] + 0,3·𝟙[aynı milliyet]}", "4.22")
    p(f"Bağın kadroya katkısı, oyuncuların sahadaki konumlarının komşuluğuna göre ağırlıklandırılmıştır: komşu alt roller (örneğin bek–kanat, stoper–stoper, ön libero–merkez orta saha) için aᵢⱼ = 1, diğerleri için aᵢⱼ = {num(_NONLINK, 1)}. Kimya endeksi, seçilen on bir oyuncunun tüm çiftleri üzerinden ağırlıklı bağ toplamının, dizilişteki bütün slot çiftleri tam bağlı olsaydı elde edilecek toplama (D_f) oranıdır (Eşitlik 4.23). Endeks 0 ile 100 arasında değer alır.")
    equation("K = 100 · Σ_{i<j} aᵢⱼ bᵢⱼ yᵢ yⱼ / D_f", "4.23")
    p("Çok amaçlı model, ortalama tercih puanı ile kimya endeksini λ ∈ [0, 1] ağırlığıyla birleştiren ağırlıklı toplam yaklaşımıyla kurulmuştur (Eşitlik 4.24). λ = 0 Bölüm 4.5’teki robust modeli verir. Bütçe, slot ve kimlik kısıtları ile Bertsimas–Sim kısıtları aynen korunur.")
    equation("En büyükle  (1 − λ) · (1/n) Σᵢ Σₛ qᵢₛ xᵢₛ + λ · K", "4.24")
    p("K içindeki yᵢyⱼ çarpımı doğrusal değildir. Amaç en büyükleme ve katsayılar pozitif olduğundan, her bağlı çift için 0 ≤ wᵢⱼ ≤ 1 sürekli değişkeni ve wᵢⱼ ≤ yᵢ, wᵢⱼ ≤ yⱼ kısıtları yeterlidir: en iyi çözümde wᵢⱼ = min(yᵢ, yⱼ) = yᵢyⱼ olur. Bu doğrusallaştırmanın doğrusal gevşetmesi zayıftır; bu nedenle her oyuncu için toplanmış Σⱼ wᵢⱼ ≤ (n − 1) yᵢ kısıtı eklenmiştir (Eşitlik 4.25). Bu kısıt, bir oyuncunun en fazla n − 1 = 10 takım arkadaşıyla bağ kurabileceğini ifade eder ve gevşetmeyi belirgin biçimde güçlendirir.")
    equation("wᵢⱼ ≤ yᵢ,   wᵢⱼ ≤ yⱼ,   Σⱼ wᵢⱼ ≤ (n − 1) yᵢ,   0 ≤ wᵢⱼ ≤ 1", "4.25")
    p(f"Model boyutunu sınırlamak için iki yaklaştırma yapılmıştır. Birincisi, kimya etkin olduğunda her alt rolden tercih puanı en yüksek {num(_PRUNE)} ve en ucuz 10 aday tutulur (budama); ikincisi, yalnız milliyetten gelen ve komşu olmayan roller arasındaki küçük bağlar en iyilemeye alınmaz, ancak raporlanan endekste sayılır. Budamanın etkisi Bölüm 7.6’da λ ≈ 0 için tam modelle karşılaştırılarak denetlenmiştir. Ayrıca çözücü süre sınırına ulaşır ve bulduğu çözümün amaç değeri yalnız puanı en büyükleyen kadronun aynı amaçla değerinden düşük kalırsa, ikincisi döndürülür; böylece kimya seçeneği hiçbir zaman daha kötü bir kadro önermez.")

if SECTION == "results" and _EXP:
    h("7.6. Oyun Planı ve Takım Kimyası Deneyleri", 2)
    p(f"Deneyler 2026/27 güncel kadro havuzunda, {_EXP['formation']} dizilişi ve Γ = {_EXP['gamma']} ile yapılmıştır. Önce her oyun planının seçilen kadroyu ne ölçüde değiştirdiği, ardından kimya ağırlığının tercih puanı ile kimya arasındaki ödünleşimi ve son olarak plan ağırlıklarının duyarlılığı incelenmiştir.")
    st = _EXP["styles"]["100"]
    names = {"dengeli": "Dengeli (tercih puanı)", **{k: v[0] for k, v in _STYLES.items()}}
    rows = []
    for key, row in st.items():
        cm = row["competency_means"]
        top = sorted(((v, k) for k, v in cm.items() if v is not None), reverse=True)[:2]
        rows.append([names[key], num(row["mean_score"], 1), num(row["jaccard_vs_dengeli"], 2), num(row["chemistry_index"], 1),
                     ", ".join(f"{_COMP[k][0].lower()} {num(v, 0)}" for v, k in top)])
    table("Tablo 7.8 Oyun planına göre seçilen kadrolar (100 milyon EUR, 4-3-3, Γ = 2)", ["Oyun planı", "Ort. plan puanı", "Jaccard (dengeli)", "Kimya", "En yüksek iki yetkinlik ortalaması"], rows, [4.0, 2.2, 2.4, 1.6, 4.8], 9)
    jac = [row["jaccard_vs_dengeli"] for k, row in st.items() if k != "dengeli"]
    leaders = []
    for comp in ("pas_guvenligi", "top_kazanma", "hava", "ilerletme"):
        best = max(st, key=lambda k: st[k]["competency_means"].get(comp) or 0)
        leaders.append(f"{_COMP[comp][0].lower()} en yüksek “{names[best]}” planında ({num(st[best]['competency_means'][comp], 0)})")
    p(f"Tablo 7.8’de oyun planlarının seçilen kadroyu belirgin biçimde değiştirdiği görülmektedir: dengeli kadroyla ortak oyuncu oranı (Jaccard) planlar arasında {num(min(jac), 2)} ile {num(max(jac), 2)} arasındadır. Seçilen kadroların yetkinlik ortalamaları büyük ölçüde planın amacıyla uyumludur: " + "; ".join(leaders) + ". Bazı yetkinliklerde planlar arasındaki fark küçüktür; örneğin orta yetkinliği kanat oyunu planında beklenenden fazla öne çıkmamıştır, çünkü bu planda bekler ve kanatlar orta yanında şans yaratma ve dripling ağırlığı da taşır. Şekil 7.6, planlara göre kadroların yetkinlik profillerini göstermektedir.")
    figure("oyun_plani_profilleri.png", "Şekil 7.6 Oyun planına göre seçilen kadroların ortalama yetkinlik profilleri (100 milyon EUR)", 15)
    crows = []
    for budget, rows_b in _EXP["chemistry"].items():
        base = rows_b["0"]
        for lam, row in rows_b.items():
            if float(lam) in (0, 0.1, 0.2, 0.3):
                loss = 100 * (base["mean_score"] - row["mean_score"]) / base["mean_score"]
                crows.append([budget if float(lam) == 0 else "", num(float(lam), 2), num(row["mean_score"], 1), "%" + num(loss, 1), num(row["chemistry_index"], 1),
                              num(row["bonded_pairs"]), {"optimal": "optimal", "limit_feasible": "süre sınırı"}.get(row["status"], row["status"]), num(row["seconds"], 1)])
    table("Tablo 7.9 Kimya ağırlığına göre tercih puanı ve kimya endeksi (dengeli plan, 4-3-3, Γ = 2)", ["Bütçe (mn €)", "λ", "Ort. puan", "Puan kaybı", "Kimya", "Bağlı çift", "Durum", "Süre (sn)"], crows, [2.0, 1.2, 1.8, 1.9, 1.6, 1.8, 2.2, 1.6], 9)
    r100 = _EXP["chemistry"]["100"]
    p(f"Tablo 7.9 ve Şekil 7.7, kimya ağırlığının küçük değerlerinde bile kimya endeksinin hızla arttığını, tercih puanı kaybının ise sınırlı kaldığını göstermektedir. Örneğin 100 milyon EUR bütçede λ = 0,2 ile kimya endeksi {num(r100['0']['chemistry_index'], 1)} düzeyinden {num(r100['0.2']['chemistry_index'], 1)} düzeyine çıkarken ortalama puan {num(r100['0']['mean_score'], 1)} düzeyinden {num(r100['0.2']['mean_score'], 1)} düzeyine inmiştir. Bu eğri, karar vericinin kimya için ne kadar bireysel puandan vazgeçmeye razı olduğuna göre seçim yapabileceği bir Pareto yaklaşımı sunmaktadır. Daha büyük λ değerlerinde kazanç azalmakta ve çözüm süresi uzamaktadır; bu nedenle arayüzde λ en fazla 0,3 ile sınırlandırılmıştır.")
    figure("kimya_odunlesim.png", "Şekil 7.7 Kimya ağırlığı λ arttıkça ortalama tercih puanı ve kimya endeksi", 14)
    pc = _EXP["pruning_check"]
    gaps = [100 * (v["full_total_score"] - v["pruned_total_score"]) / v["full_total_score"] for v in pc.values()]
    p(f"Budama denetiminde λ ≈ 0 iken budanmış havuzla (yaklaşık {num(next(iter(pc.values()))['pruned_pool'])} aday) elde edilen toplam puan, tam havuzdaki ({num(next(iter(pc.values()))['full_pool'])} aday) optimumdan en fazla %{num(max(gaps), 2)} farklı bulunmuştur; yani budama, puan odaklı en iyi kadroyu korumaktadır.")
    srows = [[names[k], num(v["mean_jaccard"], 2), num(v["median_jaccard"], 2), num(v["min_jaccard"], 2)] for k, v in _EXP["sensitivity"].items()]
    table(f"Tablo 7.10 Plan ağırlıklarının ±%20 rastgele bozulmasına karşı kadro kararlılığı ({_EXP['sensitivity'][next(iter(_EXP['sensitivity']))]['runs']} tekrar, 100 milyon EUR)", ["Oyun planı", "Ortalama Jaccard", "Medyan", "En düşük"], srows, [5.4, 3.2, 3.2, 3.2], 10)
    p("Tablo 7.10’da her plan için ağırlıklar tek tek U(0,8; 1,2) çarpanlarıyla bozulup yeniden ölçeklenmiş ve seçilen kadro özgün kadroyla karşılaştırılmıştır. Ortalama Jaccard değerinin yüksek olması, kadronun ağırlıkların küçük değişimlerine karşı kararlı olduğunu; düşük olması ise planın birbirine yakın puanlı adaylar arasında seçim yaptığını ve ağırlık seçiminin sonucu etkilediğini gösterir. Bu nedenle plan ağırlıklarının uzman görüşüyle doğrulanması önerilmektedir (Bölüm 8.3).")
