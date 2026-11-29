"""Create the editable week-five report from measured, saved evidence."""
from pathlib import Path
import json

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports/5_hafta_ilerleme_raporu.docx"


def tr(value, digits=0):
    return f"{value:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def main():
    model = json.loads((ROOT / "reports/role_value_experiment.json").read_text(encoding="utf-8"))
    verification = json.loads((ROOT / "reports/role_value_validation.json").read_text(encoding="utf-8"))
    tests = json.loads((ROOT / "reports/week5_verification.json").read_text(encoding="utf-8"))
    web = json.loads((ROOT / "apps/web/saha-analitik/dist/data/manifest.json").read_text(encoding="utf-8"))
    assert verification["model_id"] == model["model_id"] == web["market_values"]["model_id"]
    assert verification["rebuild_identical"] is True
    score = model["overall_paired_evaluation"]
    gain = 100 * (1 - score["model"]["mae_eur"] / score["persistence"]["mae_eur"])
    ci = score["bootstrap"]["model_minus_persistence_mae_eur_ci95"]
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin, section.right_margin, section.top_margin, section.bottom_margin = Cm(3.5), Cm(2.5), Cm(3), Cm(3)
    section.header_distance, section.footer_distance = Cm(1.3), Cm(1.5)
    for name in ("Normal", "Title", "Subtitle", "Heading 1", "Heading 2", "List Bullet", "List Number", "Caption"):
        style = doc.styles[name]
        style.font.name = "Times New Roman"
        style.font.size = Pt(12)
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.paragraph_format.line_spacing = 1
        style.paragraph_format.space_after = Pt(6)
        style.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        fonts = style.element.rPr.rFonts
        for attribute in list(fonts.attrib):
            if "theme" in attribute.lower():
                del fonts.attrib[attribute]
        fonts.set(qn("w:cs"), "Times New Roman")
        if style.element.pPr is not None:
            for border in list(style.element.pPr.findall(qn("w:pBdr"))):
                style.element.pPr.remove(border)
    doc.styles["Title"].font.size = Pt(17)
    doc.styles["Title"].font.bold = True
    doc.styles["Title"].paragraph_format.space_after = Pt(10)
    for name in ("Heading 1", "Heading 2"):
        doc.styles[name].font.bold = True
        doc.styles[name].paragraph_format.space_before = Pt(10)
        doc.styles[name].paragraph_format.space_after = Pt(6)
    doc.styles["Normal"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer.add_run()
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    run._r.addnext(field)
    header = section.header.paragraphs[0]
    header.add_run("Matematik Mühendisliği Bitirme Çalışması").font.size = Pt(10)
    markdown = []

    def para(text, style=None):
        p = doc.add_paragraph(text, style=style)
        p.paragraph_format.widow_control = True
        markdown.append(("- " if style == "List Bullet" else "") + text + "\n")
        return p

    def heading(text):
        doc.add_heading(text, level=1)
        markdown.append("## " + text + "\n")

    def table(headers, rows, widths):
        t = doc.add_table(rows=1, cols=len(headers))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        for cell, text, width in zip(t.rows[0].cells, headers, widths, strict=True):
            cell.text, cell.width = text, Cm(width)
            shade = OxmlElement("w:shd")
            shade.set(qn("w:fill"), "E8ECEC")
            cell._tc.get_or_add_tcPr().append(shade)
        repeat = OxmlElement("w:tblHeader")
        t.rows[0]._tr.get_or_add_trPr().append(repeat)
        for row in rows:
            cells = t.add_row().cells
            for cell, text, width in zip(cells, row, widths, strict=True):
                cell.text, cell.width = str(text), Cm(width)
        for i, row in enumerate(t.rows):
            props = row._tr.get_or_add_trPr()
            props.append(OxmlElement("w:cantSplit"))
            for cell in row.cells:
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                margins = OxmlElement("w:tcMar")
                for side in ("top", "bottom", "left", "right"):
                    edge = OxmlElement("w:" + side)
                    edge.set(qn("w:w"), "75")
                    edge.set(qn("w:type"), "dxa")
                    margins.append(edge)
                cell._tc.get_or_add_tcPr().append(margins)
                for p in cell.paragraphs:
                    p.paragraph_format.space_after = Pt(3)
                    p.paragraph_format.space_before = Pt(3)
                    p.paragraph_format.keep_with_next = i == 0
                    for run in p.runs:
                        run.font.name = "Times New Roman"
                        run.font.size = Pt(10.5)
                        run.bold = i == 0
        doc.add_paragraph().paragraph_format.space_after = Pt(0)
        markdown.append("| " + " | ".join(headers) + " |\n| " + " | ".join("---" for _ in headers) + " |")
        markdown.extend("| " + " | ".join(str(x) for x in row) + " |" for row in rows)
        markdown.append("")

    def newpage():
        doc.add_page_break()
        markdown.append("\n---\n")

    doc.add_paragraph("Beşinci Hafta İlerleme Raporu", style="Title")
    markdown.append("# Beşinci Hafta İlerleme Raporu\n")
    para("Futbol Analitiği İçin Yapay Zekâ Tabanlı Karar Destek Sistemi Tasarımı")
    para("Raporlama aşaması: 5. hafta     Hazırlama tarihi: 24 Ekim 2026")
    para("Bu rapor, değerlendirme tarihinde dosyaları ve testleri bulunan çıktıları özetlemektedir. Veri hazırlama hattı ve yerel web arayüzü çalışır durumdadır. Önceki değer modelinin zayıflıkları incelenmiş; mevki, fiyat geçmişi ve bilgi zamanı ayrımı içeren ikinci sürüm ölçülerek arayüze bağlanmıştır.")
    heading("1 Çalışmanın kapsamı ve veri durumu")
    para("Çalışmanın amacı, futbolcu istatistiklerinden açıklanabilir oyuncu profilleri ve maliyet göstergeleri üreterek oyuncu inceleme ve kadro planlamasını desteklemektir. Kaynak fiyatı, tarihli arşiv kaydı ve model öngörüsü ayrı türler olarak saklanmaktadır. Sistem yalnız localhost üzerinde çalışmaktadır.")
    table(["Gösterge", "Doğrulanan kapsam"], [
        ["Sezonlar", "2017/18–2026/27 arasında 10 sezon"],
        ["Kaynak kulüp sezon kayıtları", tr(web["source_records"])],
        ["Lig bazlı oyuncu sezon profilleri", tr(web["total_profiles"])],
        ["Güncel sezon", "2.210 lig profili ve 2.190 geçici oyuncu kimliği"],
        ["Yeni eklenen 2025/26", "2.839 kaynak kaydı ve 2.773 lig profili"],
    ], [6, 9])
    para("Profil sayısı benzersiz oyuncu sayısı değildir. Kulüp kayıtları aynı oyuncu, sezon ve lig içinde birleştirilmekte; sayımlar toplanıp oranlar toplam pay ve paydadan yeniden hesaplanmaktadır. Kaynak dosyalar sürüm ve SHA 256 özetleriyle sabitlenmiştir.")
    heading("2 Tamamlanan somut bileşenler")
    for text in ("Çok sezonlu veri temizleme, kimlik bağlantısı, kalite bayrakları ve tekrar üretilebilir SQLite ve JSON çıktıları oluşturuldu.",
                 "Oyuncu keşfi, filtreleme, sezon geçmişi, karşılaştırma, CSV aktarımı ve kaynak tarihleri yerel web arayüzüne bağlandı.",
                 "Geçmiş sezonlarda istatistiksel tarz ve benzerlik deneyi ile tarihsel bütçeli ilk 11 optimizasyonu çalıştırıldı.",
                 "Dört mevki için ayrı değer modelleri, fiyatı sabit tutma referansı ve zaman ayrımlı değerlendirme tamamlandı."):
        para(text, "List Bullet")
    newpage()
    heading("3 Değer modelinin yeniden tasarlanması")
    para("İlk sürüm ortak performans özelliklerinden fiyatı doğrudan tahmin etmekte, geçmiş fiyatı kullanmamaktaydı. Sonradan yapılan denetimde, aynı 2.046 örnekte bu sürümün MAE değeri 7,20 milyon EUR; önceki fiyatı sabit tutmanın MAE değeri 4,76 milyon EUR bulundu. Bu nedenle ilk sürüm ana güncel fiyat olarak kullanılmadı.")
    para("İkinci sürümde karar tarihi ile hedef tarihi arasına 90 gün konuldu. Fiyat, fiyatın yaşı ve bir yıl önceki fiyatla değişim yalnız karar tarihinde bilinen kayıtlardan alındı. Önceki iki erişilebilir sezonun istatistikleri, yaş, lig ve kullanım düzeyi eklendi. Süren sezonun kısa gözlemleri tam sezon verisiyle karıştırılmadı.")
    table(["Mevki", "Denenen performans özellikleri"], [
        ["Kaleci", "Kurtarış ve yenilen gol oranları, maç başına gol yemeden bitirme"],
        ["Defans", "Kazanılan müdahale, top kesme, uzaklaştırma, müdahale, ilerletici pas ve pas yüzdesi"],
        ["Orta saha", "Asist, kilit pas, ilerletici pas ve taşıma, pas yüzdesi, top kazanma"],
        ["Forvet", "Penaltısız gol ve xG, şut, asist, kilit pas ve ilerletici taşıma"],
    ], [3, 12])
    para("Defans modeline gol, asist ve şut girdileri verilmedi. Her metrikte iki önceki sezon ayrı tutuldu; gözlenmiş dönemlerin ortalaması ve uygun olduğunda değişim hesaplandı. Eksikler gözlenmiş sıfır sayılmadı. Stoper ve bek gibi alt roller için güvenilir tarihli etiket bulunmadığından dört kaba mevki kullanıldı.")
    para("Fiyatı olan oyuncuda öğrenilen hedef, logaritmik fiyat değişimidir. Fiyatı bulunmayanlar için aynı mevki ayrımıyla ayrı bir değer düzeyi modeli kuruldu. Ön işlem yalnız eğitim verisine uyduruldu; kalibrasyon ve son test, model uydurmaya katılmadı.")
    para("d = ln(1 + Vhedef) − ln(1 + Vkarar)")
    table(["Aşama", "Hedef tarih aralığı", "Gözlem"], [
        ["Eğitim", "Ekim 2018–Temmuz 2023", tr(model["phase_counts"]["training"]["rows"])],
        ["Aday seçimi", "Ekim 2023–Nisan 2024", tr(model["phase_counts"]["selection"]["rows"])],
        ["Aralık kalibrasyonu", "Temmuz 2024–Temmuz 2025", tr(model["phase_counts"]["calibration"]["rows"])],
        ["Yeni son değerlendirme", "Ekim 2025, Ocak ve Nisan 2026", tr(model["phase_counts"]["evaluation"]["rows"])],
    ], [4.2, 8.1, 2.7])
    newpage()
    heading("4 Deney sonuçları ve doğrulama")
    para(f"Yeni son değerlendirmede önceki fiyatı bulunan aynı {tr(score['model']['rows'])} gözlem karşılaştırıldı. Modelin MAE değeri {tr(score['model']['mae_eur']/1e6, 3)} milyon EUR, fiyatı sabit tutmanın MAE değeri {tr(score['persistence']['mae_eur']/1e6, 3)} milyon EUR oldu. Aynı görev ve örneklerde hata yaklaşık %{tr(gain, 1)} azaldı. Bu sonuç doğruluk yüzdesi değildir.")
    rows = []
    names = {"GK": "Kaleci", "DF": "Defans", "MF": "Orta saha", "FW": "Forvet"}
    methods = {"hgb_role": "HGB ve rol", "hgb_price": "HGB ve fiyat", "ridge_role": "Ridge ve rol", "ridge_price": "Ridge ve fiyat", "persistence": "Sabit fiyat"}
    for family in ("GK", "DF", "MF", "FW"):
        r = model["families"][family]["delta"]
        rows.append([names[family], methods[r["selected_candidate"]], tr(r["evaluation"]["rows"]), tr(r["evaluation"]["mae_eur"]/1e6, 3), tr(r["persistence_evaluation"]["mae_eur"]/1e6, 3), "%" + tr(100*r["evaluation"]["interval_coverage"], 1)])
    table(["Mevki", "Seçilen yapı", "n", "MAE\nmn EUR", "Referans\nmn EUR", "Aralık\nkapsamı"], rows, [2.1, 3.3, 1.3, 2.7, 2.8, 2.8])
    para("HGB histogram tabanlı gradyan artırma, Ridge düzenlileştirilmiş doğrusal regresyondur. Adaylar yalnız seçim döneminde karşılaştırıldı. Orta sahada fiyat geçmişi ağırlıklı aday seçildi; rol istatistiklerini eklemek bu dönemde daha düşük hata sağlamadı. Bu bulgu, her özelliği kullanmanın zorunlu olarak daha iyi sonuç vermediğini göstermektedir.")
    para(f"Aralıklar ayrı dönemdeki log hata dağılımından hesaplandı. Hedef %90 olsa da mevki bazında ölçülen kapsam yaklaşık %84,5–%90,1 arasında kaldı. Oyuncu kimliği bazında 200 bootstrap tekrarında model eksi referans MAE farkının yüzde 95 aralığı {tr(ci[0]/1e6, 3)} ile {tr(ci[1]/1e6, 3)} milyon EUR oldu. Bu aralık farklı piyasa dönemlerinin belirsizliğini kapsadığı iddiasını taşımaz.")
    para("Başlangıç fiyatı kapalı tutulan ayrı değerlendirmede mevki düzeyi modellerinin MAE değerleri 3,37–6,75 milyon EUR aralığındadır. Fiyat geçmişi bulunmayan oyuncularda başarı daha sınırlıdır; kaydı olmayan gerçek oyuncuların güncel hatası ölçülmüş değildir. İlk sürümün yıllık görevi ile ikinci sürümün 90 günlük görevinin MAE değerleri doğrudan karşılaştırılmamaktadır.")
    heading("5 Testler ve tekrar üretim")
    para(f"{tests['python_tests_passed']} Python testi ve {tests['web_tests_passed']} web testi geçti. Defans tahmininin gol, asist ve şut değişiminden etkilenmemesi; gelecekteki fiyat ve sezonların dışlanması; eksik değerler; parasal değerlerin 90 dakika ölçeğine dönüştürülmemesi; dosya hash ve kaynak türleri denetlendi.")
    para(f"Toplam {tr(verification['temporal_rows_checked'])} deney satırında bilgi zamanı ve hedef tekilliği kontrol edildi. Güncel {tr(verification['current_checkpoint_to_web_profiles'])} profilin hesaplaması kaydedilmiş modellerden yeniden üretildi ve web çıktılarıyla eşleşti. Tekrar çalıştırmada model ve veri hash değerleri aynı kaldı. Önceki model ağırlıkları ve tarihsel kadro havuzu korundu.")
    newpage()
    heading("6 Açık sınırlılıklar ve tamamlanma durumu")
    para("Bu aşamada veri hattı, çalışan yerel arayüz, ölçülmüş mevki bazlı değer deneyi ve tekrar üretim kontrolleri tamamlanmıştır. Ancak tüm sistemin güncel veriyle eksiksiz çalıştığı iddia edilmemektedir. Güncel kaynaktan kontrol edilmiş fiyat sayısı hâlâ sıfırdır. Transfermarkt arşivinin son fiyat tarihi 12 Haziran 2026'dır; bu kayıtlar tarihsiz biçimde bugünün fiyatı olarak sunulmamaktadır.")
    para(f"Güncel {tr(model['current_coverage']['players'])} geçici oyuncunun {tr(model['current_coverage']['no_baseline_price'])} tanesinde karar anına uygun başlangıç fiyatı, {tr(model['current_coverage']['no_completed_history'])} tanesinde erişilebilir önceki sezon istatistiği yoktur. Bu iki grup örtüşebilir. Düşük bilgi durumları ayrı bayraklanmıştır. Sözleşme geçmişi, hava mücadelesi, blok ve bazı güncel yaratıcı pas özellikleri mevcut kaynaklardan elde edilemedi; bu alanlar üretilmiş gerçek gözlem gibi doldurulmadı.")
    para("Sezon özetlerinin izleyen 1 Temmuz'da erişilebilir olduğu varsayılmıştır. Kaynakların eski yayın sürümleri bulunmadığı için deney retrospektif zaman simülasyonudur. Aynı oyuncular yıllar arasında tekrarlanabilir. Hedef örnekleri, ilgili 90 günlük dönemde yeni değer kaydı olan oyuncularla koşulludur; sonuçların bütün oyunculara aynı doğrulukla taşındığı söylenemez.")
    para("Keşifte tarihli kaynak kaydı varsa öncelikle o gösterilir; v2 öngörüsü ayrı ayrıntıda yer alır. Kaydı olmayanlarda deneysel öngörü açıkça etiketlenir. Kadro ekranı halen 2024/25 tarihsel senaryosudur. Güncel tarz ve benzerlik modeli ile güncel bütçeli kadro bağlantısı tamamlanmış sayılmamaktadır.")
    heading("7 Sonraki çalışma ve kontrol noktaları")
    for text in ("Güncel fiyat kaynağı ve tarihli ayrıntılı mevki, sözleşme ve eksik savunma ve yaratıcılık ölçümleri için erişim araştırmasının sürdürülmesi.",
                 "Fiyatı veya önceki sezonu bulunmayan oyuncularda ayrı doğrulama; dönem, dakika, lig ve yaş gruplarına göre duyarlılık incelemesi.",
                 "Güncel ortak özellikli tarz ve benzerlik modellerinin bağlanması; mevcut tarihsel optimizasyon korunarak güncel kadro senaryosunun ayrıca kurulması.",
                 "Kaynak fiyatı ve model öngörüsüyle kurulan bütçe senaryolarının ayrı raporlanması; belirsizlik altında kadro duyarlılığının incelenmesi."):
        para(text, "List Bullet")
    heading("8 Kanıt dosyaları ve kaynaklar")
    evidence = para("Deney protokolü: docs/15_mevkiye_gore_deger_modeli_v2.md. Sonuçlar: reports/14_role_value_experiment.md. Sayısal kontroller: reports/role_value_validation.json. Model dosyaları: artifacts/role_values_v2. Yerel arayüz: http://127.0.0.1:4173/.")
    evidence.alignment = WD_ALIGN_PARAGRAPH.LEFT
    for text in ("[1] Hubert Sidorowicz, Football Players Stats, Kaggle: 2024/25 v43, 2025/26 v36 ve 2026/27 v8.",
                 "[2] akshankrithick, FBref 2017–2024 for Europe’s Top 5 Leagues, Kaggle v2.",
                 "[3] dcaribou, Transfermarkt datasets v679 ve güncellemelerin durdurulmasına ilişkin açıklama: github.com/dcaribou/transfermarkt-datasets/discussions/383.",
                 "[4] scikit-learn, Common pitfalls and recommended practices ile HistGradientBoostingRegressor ve Ridge belgeleri: scikit-learn.org/stable/."):
        p = para(text)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        for run in p.runs:
            run.font.size = Pt(10)
    doc.core_properties.title = "Beşinci Hafta İlerleme Raporu"
    doc.core_properties.subject = "Futbol analitiği karar destek sistemi ve mevkiye göre değer modeli"
    doc.core_properties.author = ""
    doc.core_properties.keywords = "futbol analitiği, karar destek sistemi, mevki, fiyat geçmişi, zaman ayrımı"
    doc.save(OUT)
    (ROOT / "reports/5_hafta_ilerleme_raporu.md").write_text("\n".join(markdown) + "\n", encoding="utf-8")
    print(json.dumps({"docx": str(OUT), "model_id": model["model_id"], "relative_mae_reduction_percent": gain}, ensure_ascii=False))


if __name__ == "__main__":
    main()
