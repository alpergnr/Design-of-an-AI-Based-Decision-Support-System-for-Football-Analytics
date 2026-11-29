# Web uygulaması

Çalışan uygulama [saha-analitik](saha-analitik/README.md) klasöründedir. Ek npm paketi gerektirmeyen HTML/CSS/JavaScript kullanır. Sekiz sezonun denetlenmiş SQLite çıktısı `scripts/export_web_data.py` ile web JSON'larına aktarılır.

Oyuncu keşfi, sezon geçmişi, karşılaştırma, CSV indirme ve veri/yöntem ekranları tamamlandı. İlk makine öğrenmesi deneyinin profil kümeleri ve açıklanabilir benzer adayları oyuncu detayına bağlandı. İlk tarihli piyasa değeri havuzu ve bütçeli 11 modeli `#kadro` ekranına eklendi. İleri sezon tahmini ve robust kadro sonraki aşamalardır. Yeni kadro sürümünün API/sayısal doğrulaması `reports/07_squad_validation.md` içindedir; görsel tarayıcı QA'sı henüz tamamlanmadı. Kullanıcının tercihiyle geliştirme yalnız localhost üzerinde sürer.
