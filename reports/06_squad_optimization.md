# İlk bütçeli kadro deneyi

2024/25 gözlemlerine ve 1 Temmuz 2025 veya öncesindeki tarihli piyasa değerlerine dayalı betimsel senaryodur. Gerçek transfer bedeli/maaş veya gelecek performans tahmini değildir.

Havuz: `squad-v1-46afd80f485f32f9`. Diziliş 1 GK, 4 DF, 3 MF, 3 FW. Puan, insan ağırlıklı eski sezon referans yüzdelikleridir. Aynı oyuncu yerel ve Transfermarkt kimliğinde en fazla bir kez seçilir.

| Bütçe (milyon EUR) | Çözücü durumu | Kadro maliyeti (milyon EUR) | Toplam tercih puanı | Açgözlü puan | Fark | Süre (sn) | Bağıl açıklık |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 25 | optimal | 24.200 | 870.370 | 646.636 (feasible) | 223.73402310000006 | 0.5408 | 0.0 |
| 50 | optimal | 49.700 | 903.247 | 646.636 (feasible) | 256.611129 | 0.5793 | 0.0 |
| 100 | optimal | 99.700 | 936.134 | 646.636 (feasible) | 289.4972574000001 | 0.6185 | 0.0 |

Sıfır bütçe kontrolü: `infeasible`. Ardışık bütçelerde seçilen oyuncuların Jaccard değerleri: `[{'budgets_eur': [25000000, 50000000], 'jaccard': 0.4666666666666667}, {'budgets_eur': [50000000, 100000000], 'jaccard': 0.4666666666666667}]`.

Amaç puanının artması gerçek maç başarısının arttığını göstermez. Açgözlü referans GK→DF→MF→FW sırasıyla puan/maliyet oranına göre seçer; aynı bütçe/uygunluk/tek oyuncu kısıtları kontrol edilir. Tam kadro kuramazsa başarısızlık raporlanır. Optimum ifadesi seçilen amaç ve çözücü toleransıyla sınırlıdır; süre sınırında bulunan kadro optimum diye gösterilmez.

Küçük örneklerde tam sayımla doğrulama `tests/test_squad.py` içinde, kaynak/maliyet eşlemesi `05_valuation_matching.md` içindedir. Robust senaryolar, yaş/maaş, takım kimyası ve ayrıntılı CB/FB slotları bu ilk deneyde yoktur.
