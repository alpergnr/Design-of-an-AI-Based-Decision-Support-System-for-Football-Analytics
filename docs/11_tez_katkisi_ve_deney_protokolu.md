# Tez katkısı ve ilk model protokolü

Kullanıcının isteği: matematik mühendisliği kapsamında savunulabilir, makine öğrenmesi ve matematiksel modeller içeren çalışma; geliştirme şimdilik yalnız localhost üzerinde.

## Önerilen ana araştırma hattı

**İstatistiksel oyuncu profilleri ve açıklanabilir benzerlik → zaman ayrımlı performans değerlendirmesi → belirsizlik altında bütçeli kadro seçimi.** Özgünlük, algoritma adlarının sayısından değil; açık araştırma sorusu, literatürle konumlandırma, karşılaştırmalı deney ve tekrar üretilebilir sonuçlardan gelir. “İlk kez yapılmıştır” iddiası sistematik literatür taraması tamamlanmadan kurulmaz. Profil ve futbolcu karşılaştırma sistemlerinin literatürde örnekleri vardır: [PlayeRank](https://arxiv.org/abs/1802.04987), [etkileşimli futbol analitiği paneli](https://arxiv.org/abs/2105.04293).

| Bileşen | Matematiksel yöntem | Ölçülecek araştırma sorusu | Web çıktısı |
| --- | --- | --- | --- |
| Oyuncu profili ve benzerlik — şimdi | K-means, diyagonal kovaryanslı GMM, standartlaştırılmış Öklid uzaklığı | Kümeler ne kadar ayrışıyor ve oyuncu bazında yeniden örneklemede ne kadar kararlı? | İstatistiksel profil, en yakın adaylar, fark yaratan metrikler |
| Geçmişin etkisi — sonraki deney | Ridge / Random Forest ve son sezon referansı; 1, 3 ve tüm geçmiş pencereleri | Daha eski veriler eklemek sonraki sezon hatasını gerçekten azaltıyor mu? | Pencereye göre hata ve örnek kapsamı |
| Çok amaçlı kadro seçimi — çekirdek | İkili doğrusal optimizasyon, epsilon kısıtıyla Pareto cephesi | Aynı mevki kısıtlarında katkı–maliyet dengesi nasıl değişiyor? | Tek kadro yerine farklı bütçe/katkı seçenekleri |
| Belirsizliğe dayanıklı kadro — önerilen ana katkı | Senaryo tabanlı en kötü durum veya Bertsimas–Sim bütçeli belirsizlik modeli | Nominal puandan ne kadar vazgeçilince kötü senaryoya dayanıklılık artıyor? | Nominal ve dayanıklı kadro, senaryo sonuçları |
| Karşı olgusal karar açıklaması — güçlü ek | Oyuncuyu zorunlu seçerek MILP'yi yeniden çözme | Bir adayı içermek için en az ne kadar ek bütçe veya puan fedası gerekir? | “Bu oyuncunun seçilebilmesi için gereken değişim” |
| Duyarlılık ve denetim — çekirdek | Dakika/özellik/ağırlık senaryoları, Jaccard, bootstrap | Sonuçlar küçük varsayım değişikliklerinde aynı kalıyor mu? | Liste ve kadro kararlılığı |

İlk üç bileşen + duyarlılık temel kapsamı sağlar. Dayanıklı optimizasyon önerilen derinleşmedir; karşı olgusal açıklamalar zaman kalırsa eklenir. Pas ağı/oyuncu kimyası için birlikte oynama veya olay verisi; sakatlık için güvenilir tarihli etiket gerekir. Mevcut sezon toplamlarından bunlar varmış gibi üretilmez. Kaleciler ilk saha oyuncusu modeline karıştırılmaz.

## Matematiksel çerçeve

Sayım metrikleri için r_ij = 90 a_ij / m_i. Sayımlar log(1+r_ij) dönüşümünden geçirilir; yüzde metrikleri per-90 yapılmaz. Eğitim medyanı, yüzde 1–99 sınırları ve standartlaştırma parametreleri yalnız eğitim sezonlarından hesaplanır. Sonuç vektörü z_i'dir.

K-means: min Σ_i ||z_i − μ_{c_i}||². GMM: p(z) = Σ_c π_c N(z; μ_c, diag(σ_c²)). Bu deneyde GMM üyelikleri küme modelinin iç olasılıklarıdır; gerçek taktik rolün doğruluk olasılığı değildir. Benzerlik: d(i,j) = sqrt(Σ_f (z_if − z_jf)²). Katkı açıklaması her özellik için (z_if − z_jf)² teriminden gelir; bu bir nedensellik veya oyuncu kalitesi açıklaması değildir.

Planlanan nominal kadro: max Σ_ir q_ir y_ir; bütçe Σ_ir c_i y_ir ≤ B, slot Σ_i y_ir = n_r, tek oyuncu Σ_r y_ir ≤ 1 ve uygunluk y_ir ≤ e_ir. Mevcut kaba mevkiyle ilk model GK/DF/MF/FW kullanır; CB/FB ayrımı ek kaynak doğrulanınca açılır. İstatistiksel küme etiketi slot uygunluğunun yerine geçmez.

Planlanan senaryo modeli: max t, her s senaryosu için t ≤ Σ_ir q_irs y_ir. Bütçe ve slotlar aynı kalır. Bu, seçilen senaryo kümesine karşı en kötü puanı iyileştirir. Senaryolar yalnız karar tarihine kadar olan veri ve geliştirme hatalarından tanımlanmalıdır. Bertsimas–Sim alternatifi koruma düzeyini Γ ile düzenler; yöntem [The Price of Robustness](https://pubsonline.informs.org/doi/abs/10.1287/opre.1030.0065) temelinde incelenecek. Gerçek transfer bedeli yoksa piyasa değeri veya varsayılan maliyet açıkça etiketlenir.

## Başlatılan ilk deneyin dondurulmuş kuralları

Yapılandırma: `config/profile_experiment.json`. İlk deneyin kuralları sonuçlar görülmeden yazıldı.

- Eğitim: 2017/18–2022/23. Model/hiperparametre seçimi: 2023/24. Son değerlendirme: 2024/25. Ön işleme ve modeller son sezonlara yeniden uydurulmaz.
- En az 600 dakika, temel kalite kontrolü geçen kayıtlar. Dokuz özelliğin en fazla biri eksik olabilir; daha fazlası dışlanır. Eksik oranı ayrıca raporlanır.
- DF/MF/FW, kaynağın bildirdiği ana mevkiye göre ayrı modellenir. Yaş, ad, kimlik, lig, kulüp, fiyat, gol, asist ve xG küme girdisi değildir. Aynı oyuncu farklı sezonlarda gözlem oluşturabilir; gelecekte görülmemiş oyuncuya genelleme iddiası kurulmaz.
- Dokuz özellik: şut, kilit pas, ilerletici pas, ilerletici taşıma, pas denemesi, pas isabeti, müdahale, pas arası, uzaklaştırma. Yüzde dışındakiler per-90'dır. İlişkili özelliklerin mesafeye etkisi sonraki özellik çıkarma deneyinde ölçülecek.
- Her ailede K-means/GMM ve k=2,3,4 karşılaştırılır. Yakınsamayan veya eğitim/doğrulamada en az 20 ve %5 büyüklük şartını sağlamayan kümeler elenir. Uygun adaylar içinde doğrulama silhouette değeri en yüksek olan seçilir; eşitlikte K-means ve küçük k tercih edilir.
- Beş bootstrap tekrarı, oyuncu kimliği bazında eğitim satırlarını birlikte örnekler; ön işleme de tekrar uydurulur. Doğrulama gözlemlerinin atamaları referansla ARI üzerinden karşılaştırılır. Beş tekrar ön deneydir; nihai tez için örnek sayısı/süre elverirse artırılır.
- Son test silhouette değeri seçimde kullanılmaz. Silhouette küme ayrışması, ARI tekrar kararlılığı ölçer; taktik rol doğruluğu değildir. [Silhouette açıklaması](https://scikit-learn.org/stable/auto_examples/cluster/plot_kmeans_silhouette_analysis), [ARI](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.adjusted_rand_score.html).
- Web benzerliği aynı sezon ve aynı kaba ana mevki içinde çalışır. Oyuncunun kendisi ve diğer ligdeki aynı kimliği çıkarılır; adaylar oyuncu kimliğinde tekilleştirilir. Mesafe benzerlik yüzdesi veya başarı ihtimali olarak sunulmaz. Her oyuncunun yeterli veriyle kapsamda olduğu ayrıca kontrol edilir.

## Sonraki deneylere geçiş koşulları

Bağımsız kimlik kaynağıyla eşleştirme ve belirsiz adayların incelenmesi, zamanlar arası hedef tablosu için ön koşuldur. 2024/25 değerlendirme sonuçları görüldükten sonra protokol değiştirilirse yeni sürüm keşifsel kabul edilir; aynı son dönem tekrar bağımsız test diye sunulmaz. Sezon verisi sadece o sezonun sonunda bilinir; sezon öncesi transfer kararı deneyinde sonraki sezonun toplamları kullanılamaz. [Veri sızıntısı rehberi](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage).

Geçmiş pencere deneyinde yöntemler aynı değerlendirme oyuncuları üzerinde karşılaştırılmalı; uzun geçmişi olmayan oyuncular için eksik pencere kuralı önceden belirlenmeli ve kapsam kaybı ayrıca raporlanmalıdır. Aksi hâlde daha uzun geçmişin etkisi, daha deneyimli oyuncuların seçilmesiyle karışabilir.

İlk deney sonuçları `reports/04_profile_experiment.md` ve JSON/CSV dosyalarında üretilecek. Henüz çalıştırılmayan tahmin veya optimizasyon için başarı rakamı yazılmayacak.
