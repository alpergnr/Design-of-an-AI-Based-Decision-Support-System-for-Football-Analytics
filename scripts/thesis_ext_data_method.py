"""Thesis extensions: data chapter (3.4–3.8) and method chapter (4.7–4.8).

Executed inside scripts/build_thesis.py with SECTION set to "data" or "method". Numbers come from
reports/player_seasons_quality.json, data/processed/additional_player_seasons.json and
reports/current_player_seasons_quality.json.
"""
_Q = json.loads((ROOT / "reports/player_seasons_quality.json").read_text(encoding="utf-8"))
_A = json.loads((ROOT / "data/processed/additional_player_seasons.json").read_text(encoding="utf-8"))["report"]
_C = json.loads((ROOT / "reports/current_player_seasons_quality.json").read_text(encoding="utf-8"))
_FIELD_TR = {"expected_goals": "Beklenen gol (xG)", "non_penalty_xg": "Penaltısız xG", "progressive_passes": "İlerletici pas",
             "progressive_carries": "İlerletici taşıma", "key_passes": "Kilit pas", "passes_attempted": "Pas denemesi",
             "pass_completion_pct": "Pas isabeti", "tackles": "Toplam müdahale", "clearances": "Uzaklaştırma"}

if SECTION == "data":
    h("3.4. Sezon Bazında Kapsam", 2)
    p("Tablo 3.3, her sezon için kaynak kulüp kayıtlarını, bunlardan üretilen lig bazlı oyuncu-sezon profillerini ve geçici oyuncu kimliklerini göstermektedir. Kaynak kaydı ile profil sayısı arasındaki fark, sezon içinde aynı lig içinde kulüp değiştiren oyuncuların kayıtlarının tek profilde birleştirilmesinden kaynaklanır. Son sütun, en az 600 dakika oynayan ve kalite denetimini geçen saha oyuncularını, yani profil ve benzerlik modellerine girebilecek kayıtları göstermektedir.")
    rows = [[s["season"], num(s["source_records"]), num(s["league_profiles"]), num(s["provisional_player_keys"]), num(s["outfield_eligible"])] for s in _Q["seasons"]]
    rows.append([_A["season"], num(_A["source_rows"]), num(_A["league_profiles"]), num(_A["provisional_players"]), "—"])
    rows.append([_C["season"] + " (devam ediyor)", num(_C["source_rows"]), num(_C["league_profiles"]), num(_C["provisional_players"]), "—"])
    table("Tablo 3.3 Sezon bazında kaynak kaydı ve profil sayıları", ["Sezon", "Kaynak kaydı", "Lig profili", "Geçici oyuncu", "Model uygun saha oyuncusu"], rows, [4.2, 2.6, 2.4, 2.6, 3.2], 10)
    p("2025/26 ve 2026/27 sezonları farklı bir kaynaktan ve farklı bir şemayla geldiği için profil modeline uygunluk bu sezonlarda hesaplanmamıştır. 2026/27 sezonu, kaynak tarihi olan 20 Ekim 2026 itibarıyla yaklaşık dokuz haftalık gözlem içermektedir; bu sezonun sayımları tam sezonla karşılaştırılmamalıdır.")

    h("3.5. Profil Birleştirme Kuralları", 2)
    p("Bir oyuncu aynı sezonda aynı ligde birden fazla kulüpte oynamışsa kayıtları tek bir lig profilinde birleştirilmiştir. Sayım değişkenleri (gol, asist, şut, pas denemesi vb.) toplanmış; oranlar ise ortalaması alınmadan, toplam pay ve paydadan yeniden hesaplanmıştır. Örneğin pas isabeti, iki kulüpteki isabet yüzdelerinin ortalaması değil, toplam tamamlanan pasın toplam pas denemesine oranıdır. Oyuncu farklı liglerde oynamışsa her lig için ayrı profil oluşturulmuştur. 90 dakika başına değer, Eşitlik (3.1) ile hesaplanmıştır.")
    equation("x̃ᵢf = 90 · xᵢf / mᵢ ,   mᵢ > 0", "3.1")
    p("Burada xᵢf, i profilinin f değişkenindeki sezon toplamı, mᵢ ise toplam oynama süresidir (dakika). Düşük dakikalı profillerde oranlar oynak olduğundan modellerde en az dakika eşiği uygulanmış (profil modelinde 600, kadro havuzunda 900 dakika), arayüzde ise düşük örneklem uyarısı gösterilmiştir.")

    h("3.6. Veri Kalitesi Denetimleri", 2)
    flags = _Q["quality_flag_counts"]
    p(f"Veri hattında her kayıt için otomatik kalite denetimleri çalıştırılmıştır. Oynama süresinin maç sayısıyla tutarlılığı, m ≤ 90 · maç koşuluyla denetlenmiştir; bu koşulu sağlamayan {num(flags.get('minutes_exceed_appearance_bound', 0))} kayıt model kullanımından çıkarılmış, ancak arayüzde inceleme gerektiren kayıt olarak gösterilebilir bırakılmıştır. Doğum yılı bulunmayan {num(flags.get('birth_year_unavailable', 0))} kayıt sezonlar arasında bağlanmamıştır; bu oyuncuların her sezonu ayrı bir kimlik olarak kalır. Kaleciye özgü alanlar (kurtarış, yenilen gol, gol yemeden bitirme) yalnız kaleci kayıtlarında beklenmiş, diğer kayıtlarda eksik olmaları hata sayılmamıştır.")
    p("Ayrıca her çalıştırmada kaynak toplamlarının korunduğu denetlenmiştir: birleştirme sonrasında her sezonun toplam dakika, gol ve asist değerleri kaynak dosyalardakiyle aynı olmalıdır. Kaynak dosyaların SHA-256 özetleri bir kilit dosyasında tutulmuş; veri hattı aynı kaynaklarla yeniden çalıştırıldığında çıktı veritabanının özeti değişmemiştir. Tablo 3.4’te başlıca denetimler özetlenmiştir.")
    table("Tablo 3.4 Veri hattındaki kalite denetimleri", ["Denetim", "Kural", "Sonuç"], [
        ["Süre–maç tutarlılığı", "dakika ≤ 90 × maç", f"{num(flags.get('minutes_exceed_appearance_bound', 0))} kayıt ayrıldı"],
        ["Doğum yılı", "Sezonlar arası bağlantı için gerekli", f"{num(flags.get('birth_year_unavailable', 0))} kayıt bağlanmadı"],
        ["Kaynak toplamları", "Birleştirme toplamı değiştirmez", "Tüm sezonlarda korundu"],
        ["Tekrar üretim", "Aynı kaynak → aynı SHA-256", "Çıktı özetleri eşleşti"],
        ["Eksik değer", "Eksik ≠ 0; boş alan sıfırla doldurulmaz", "Güncel sezonda 9 alan eksik"],
    ], [3.8, 6.0, 5.2], 10)

    h("3.7. Güncel Kaynaklarda Eksik Alanlar", 2)
    p(f"2026/27 sezonu kaynağında bazı gelişmiş istatistikler bulunmamaktadır (Tablo 3.5). Bu alanlar sıfır kabul edilmemiş, eksik olarak saklanmıştır. Eksik alanların sonuçları üç noktada görülür: tarihsel dokuz özellikli tarz modeli güncel sezona uygulanmamış; alt rol sınıflandırmasında kısıtlı özellik kümesi kullanılmış; arayüzdeki kartlarda ve yüzdelik karşılaştırmasında bu metrikler gösterilmemiştir.")
    table("Tablo 3.5 2026/27 kaynağında bulunmayan alanlar", ["Alan", "Etkilediği bileşen"], [
        [_FIELD_TR.get(f, f), "Tarz modeli, alt rol (tam küme), kart metrikleri" if f in ("progressive_passes", "progressive_carries", "key_passes", "pass_completion_pct", "passes_attempted") else "Tarz modeli, değer modeli özellikleri" if f in ("expected_goals", "non_penalty_xg") else "Tarz modeli, alt rol (tam küme)"]
        for f in _C["unavailable_fields"]], [5.2, 9.8], 10)

    h("3.8. Bilgi Zamanı Kuralları", 2)
    p("Öngörü deneylerinde en önemli risk, karar anında bilinmesi mümkün olmayan bir bilginin modele girmesidir (bilgi sızıntısı). Bu çalışmada her gözlem için bir karar tarihi s tanımlanmış ve aşağıdaki kurallar uygulanmıştır:")
    for text in (
        "Piyasa değeri olarak yalnız s tarihinde veya öncesinde kaydedilmiş en son değer kullanılır; hedef değer s + 90 gündeki en son kayıttır.",
        "Bir sezonun özet istatistiklerinin, sezonu izleyen 1 Temmuz’da erişilebilir olduğu varsayılır; bu tarihten önceki kararlarda o sezon kullanılmaz.",
        "Ön işlem parametreleri (ölçekleme, eksik değer medyanı, kırpma sınırları) yalnız eğitim döneminden öğrenilir.",
        "Model seçimi, aralık kalibrasyonu ve son değerlendirme birbirinden ayrık zaman dilimlerinde yapılır (Tablo 4.1).",
        "Robust kadro geriye dönük testinde aday havuzu ve maliyetler karar tarihindeki bilgiyle kurulur; gerçekleşen maliyet hedef tarihteki değerlerden hesaplanır.",
    ):
        p("• " + text, 8)
    p("Bu kurallar birim testleriyle denetlenmiştir: değer modeli testleri, karar tarihinden sonraki bir fiyatın veya sezonun hiçbir özelliğe girmediğini doğrulamaktadır. İkinci kuralın bir sınırlılığı, eski yayın sürümleri bulunmadığından kaynak arşivlerinin tam olarak hangi tarihte erişilebilir olduğunun kanıtlanamamasıdır (Bölüm 8.2).")

if SECTION == "method":
    h("4.7. Değerlendirme Ölçütleri", 2)
    p(f"Bu bölümde deneylerde kullanılan ölçütler tanımlanmıştır. Değer öngörüsünde temel ölçüt, EUR ölçeğine geri çevrilmiş öngörülerin ortalama mutlak hatasıdır (Eşitlik 4.16) {c('metrics')}. Hata log ölçeğinde değil EUR ölçeğinde raporlanmıştır, çünkü kullanıcı için anlamlı olan para birimidir.")
    equation("MAE = (1/n) Σᵢ | V̂ᵢ(t) − Vᵢ(t) |", "4.16")
    p("Öngörü aralıklarının kapsamı, gerçekleşen değerin aralığın içinde kaldığı gözlemlerin oranıdır (Eşitlik 4.17). Kapsam tek başına yeterli değildir; çok geniş aralıklar her zaman yüksek kapsam verir. Bu nedenle kapsam, Eşitlik (4.6)’daki Winkler aralık skoru ve medyan aralık genişliğiyle birlikte raporlanmıştır.")
    equation("Kapsam = (1/n) Σᵢ 1{ lᵢ ≤ yᵢ ≤ uᵢ }", "4.17")
    p("Alt rol sınıflandırmasında sınıflar dengesiz olduğundan doğruluk yerine makro-F1 kullanılmıştır. Her k sınıfı için kesinlik Pₖ ve duyarlılık Rₖ hesaplanır; makro-F1 sınıf F1 değerlerinin ağırlıksız ortalamasıdır (Eşitlik 4.18). Böylece az örnekli on numara sınıfı ile çok örnekli stoper sınıfı eşit ağırlık alır. Dengeli doğruluk ise sınıf duyarlılıklarının ortalamasıdır.")
    equation("F1ₖ = 2 Pₖ Rₖ / (Pₖ + Rₖ),   makro-F1 = (1/K) Σₖ F1ₖ", "4.18")
    p(f"Kümeleme modellerinde etiket bulunmadığından içsel bir ölçüt olan silhouette değeri kullanılmıştır {c('clustereval')}. i gözleminin kendi kümesindeki noktalara ortalama uzaklığı a(i), en yakın diğer kümeye ortalama uzaklığı b(i) olmak üzere silhouette Eşitlik (4.19) ile tanımlanır ve −1 ile 1 arasında değer alır. Kümelerin kararlılığı, oyuncu bazında yeniden örneklenmiş veriyle kurulan modellerin atamaları arasındaki düzeltilmiş Rand indeksiyle (ARI) ölçülmüştür; ARI = 1 tam uyumu, 0 rastgele uyumu gösterir.")
    equation("s(i) = ( b(i) − a(i) ) / max{ a(i), b(i) }", "4.19")
    p("Belirsizlik için oyuncu bazlı bootstrap kullanılmıştır: aynı oyuncunun farklı tarihlerdeki gözlemleri bağımsız olmadığından, yeniden örnekleme gözlemler yerine oyuncular üzerinden yapılmış ve iki yöntemin farkı için %95 yüzdelik aralığı raporlanmıştır.")

    h("4.8. Deney Protokolü ve Sızıntı Önlemleri", 2)
    p("Tüm deneylerde aynı protokol izlenmiştir. Önce deney yapılandırması (adaylar, zaman dilimleri, seçim kuralı, eşikler) bir yapılandırma dosyasına yazılmış ve SHA-256 özetiyle kaydedilmiştir. Ardından modeller yalnız eğitim döneminde eğitilmiş, seçim dönemindeki performansa göre aday seçilmiş ve seçilen model son değerlendirme döneminde bir kez ölçülmüştür. Son değerlendirme sonuçlarına bakılarak yapılandırma değiştirilmemiştir; değiştirilmesi gerektiğinde yeni bir deney sürümü açılmıştır.")
    p("Bu protokolün amacı, sonuçların “test kümesine uydurulmasını” önlemektir. Örneğin konformal yöntemin seçimi yalnız kalibrasyon döneminin son iki tarihine bakılarak yapılmış, son test kapsamı seçim kuralında kullanılmamıştır (Bölüm 4.2). Aynı oyuncunun farklı sezonları eğitim ve test dönemlerinde bulunabildiğinden, alt rol deneyinde ayrılmış küme oyuncu kimliğine göre oluşturulmuştur; bir oyuncunun hiçbir profili hem eğitimde hem testte yer almaz.")
