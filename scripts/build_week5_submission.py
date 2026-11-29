"""Prepare the first interim report using DD-050 typography and measured results."""
from datetime import datetime, timezone
import json
import re
from pathlib import Path
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.section import WD_SECTION_START
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports/BT_5_Hafta_Raporu_Guncel.docx'
MODEL = json.loads((ROOT/'reports/role_value_experiment.json').read_text(encoding='utf-8'))
CHECK = json.loads((ROOT/'reports/role_value_validation.json').read_text(encoding='utf-8'))
TESTS = json.loads((ROOT/'reports/week5_verification.json').read_text(encoding='utf-8'))
WEB = json.loads((ROOT/'apps/web/saha-analitik/dist/data/manifest.json').read_text(encoding='utf-8'))
assert MODEL['model_id'] == CHECK['model_id'] == WEB['market_values']['model_id']
assert CHECK['rebuild_identical']
doc = Document()
transcript = []
captions = []
figure_captions = []
bookmark_counter = 100

def num(v, d=0):
    return f'{v:,.{d}f}'.replace(',', 'X').replace('.', ',').replace('X', '.')

def field(p, instruction):
    r = p.add_run()
    for tag, value in [('begin', None), ('instruction', instruction), ('separate', None), ('end', None)]:
        el = OxmlElement('w:instrText' if tag == 'instruction' else 'w:fldChar')
        if tag == 'instruction':
            el.set(qn('xml:space'), 'preserve'); el.text = value
        else:
            el.set(qn('w:fldCharType'), tag)
        r._r.append(el)

def bookmark(p, name):
    global bookmark_counter
    bookmark_counter += 1
    i = str(bookmark_counter)
    a = OxmlElement('w:bookmarkStart'); a.set(qn('w:id'), i); a.set(qn('w:name'), name)
    b = OxmlElement('w:bookmarkEnd'); b.set(qn('w:id'), i)
    p._p.insert(0, a); p._p.append(b)

def setup_section(s, number=None):
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin, s.right_margin = Cm(3.5), Cm(2.5)
    s.top_margin = s.bottom_margin = Cm(3)
    s.footer_distance = Cm(1.5)
    s.header.is_linked_to_previous = False
    s.footer.is_linked_to_previous = False
    for p in s.header.paragraphs + s.footer.paragraphs:
        p.clear()
    if number:
        f = s.footer.paragraphs[0]; f.alignment = WD_ALIGN_PARAGRAPH.CENTER
        field(f, ' PAGE ')
        n = OxmlElement('w:pgNumType')
        n.set(qn('w:fmt'), number); n.set(qn('w:start'), '2' if number == 'lowerRoman' else '1')
        s._sectPr.append(n)

setup_section(doc.sections[0])
for style in doc.styles:
    if style.type == 1:
        style.font.name = 'Times New Roman'; style.font.size = Pt(12)
        style.font.color.rgb = RGBColor(0, 0, 0)
        rf = style.element.get_or_add_rPr()
        fonts = rf.find(qn('w:rFonts'))
        if fonts is None: fonts = OxmlElement('w:rFonts'); rf.insert(0, fonts)
        for a in list(fonts.attrib):
            if 'theme' in a.lower(): del fonts.attrib[a]
        for key in ('ascii', 'hAnsi', 'eastAsia', 'cs'): fonts.set(qn('w:'+key), 'Times New Roman')
        pf = style.paragraph_format
        pf.line_spacing = 1; pf.space_before = Pt(0); pf.space_after = Pt(18)
        pf.first_line_indent = Cm(0)
        if style.element.pPr is not None:
            for x in list(style.element.pPr.findall(qn('w:pBdr'))): style.element.pPr.remove(x)
doc.styles['Normal'].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
for name in ('Heading 1', 'Heading 2'):
    doc.styles[name].font.bold = True
    doc.styles[name].paragraph_format.keep_with_next = True
    doc.styles[name].paragraph_format.space_after = Pt(18)
doc.styles['Heading 2'].paragraph_format.space_before = Pt(6)
doc.styles['Title'].font.bold = True
doc.styles['Title'].font.size = Pt(12)
for name in ('TOC 1', 'TOC 2'):
    if name not in doc.styles: doc.styles.add_style(name, 1)
    s = doc.styles[name]; s.font.name = 'Times New Roman'; s.font.size = Pt(12)
    s.paragraph_format.space_after = Pt(3); s.paragraph_format.line_spacing = 1
    s.paragraph_format.left_indent = Cm(0 if name == 'TOC 1' else .6)
update = OxmlElement('w:updateFields'); update.set(qn('w:val'), 'true'); doc.settings.element.append(update)

def p(text, space=None):
    text=text.strip()
    x = doc.add_paragraph(text); x.paragraph_format.widow_control = True
    if space is not None: x.paragraph_format.space_after = Pt(space)
    transcript.append(text)
    return x

def h(text, level=1, new=False):
    x = doc.add_heading(text, level); transcript.append('\n' + text)
    if new: x.paragraph_format.page_break_before=True
    return x

def table(title, headers, rows, widths):
    caption = p(title, 12); caption.paragraph_format.keep_with_next = True
    key = 'table_' + str(len(captions)+1)
    bookmark(caption, key); captions.append((title, key))
    t = doc.add_table(rows=1, cols=len(headers)); t.autofit = False
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for col, width in zip(t.columns, widths): col.width = Cm(width)
    for cell, text, width in zip(t.rows[0].cells, headers, widths): cell.text = text; cell.width = Cm(width)
    for row in rows:
        for c, text, width in zip(t.add_row().cells, row, widths): c.text = str(text); c.width = Cm(width)
    borders = OxmlElement('w:tblBorders')
    for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        el = OxmlElement('w:'+edge); el.set(qn('w:val'), 'single'); el.set(qn('w:sz'), '4'); el.set(qn('w:color'), 'D9D9D9'); borders.append(el)
    t._tbl.tblPr.append(borders)
    for i, row in enumerate(t.rows):
        row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        if i == 0: row._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
        for c in row.cells:
            c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if i == 0:
                sh = OxmlElement('w:shd'); sh.set(qn('w:fill'), 'EFEFEF'); c._tc.get_or_add_tcPr().append(sh)
            margins = OxmlElement('w:tcMar')
            for edge in ('top','bottom','left','right'):
                el=OxmlElement('w:'+edge); el.set(qn('w:w'),'75'); el.set(qn('w:type'),'dxa'); margins.append(el)
            c._tc.get_or_add_tcPr().append(margins)
            for par in c.paragraphs:
                par.paragraph_format.space_after = Pt(3); par.paragraph_format.space_before = Pt(3)
                # These six short tables should remain whole across pagination.
                par.paragraph_format.keep_with_next = i < len(t.rows)-1
                par.alignment = WD_ALIGN_PARAGRAPH.LEFT
                for run in par.runs: run.font.size = Pt(12); run.bold = i == 0
    doc.add_paragraph().paragraph_format.space_after = Pt(6)
    transcript.append('\n'.join(' | '.join(map(str,row)) for row in [headers]+rows))

def equation(text, label):
    x = p(text + '\t(' + label + ')')
    x.paragraph_format.tab_stops.add_tab_stop(Cm(15), WD_ALIGN_PARAGRAPH.RIGHT)
    x.alignment = WD_ALIGN_PARAGRAPH.LEFT

def figure(filename, title, width=15):
    image_par = doc.add_paragraph()
    image_par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    image_par.paragraph_format.space_after = Pt(12)
    image_par.paragraph_format.keep_with_next = True
    image_par.add_run().add_picture(str(ROOT/'reports/assets'/filename), width=Cm(width))
    caption = p(title, 12)
    caption.alignment = WD_ALIGN_PARAGRAPH.LEFT
    for run in caption.runs: run.bold = True
    key='figure_'+str(len(figure_captions)+1)
    bookmark(caption,key); figure_captions.append((title,key))

# Cover uses the supplied guide's institution and cover order; no sample identities.
x=doc.add_paragraph()
x.alignment=WD_ALIGN_PARAGRAPH.CENTER
x.paragraph_format.space_after=Pt(25)
x.add_run().add_picture(str(ROOT/'reports/assets/ytu_turkce_logo.png'),width=Cm(1.8))
for text in ('YILDIZ TEKNİK ÜNİVERSİTESİ','KİMYA-METALÜRJİ FAKÜLTESİ','MATEMATİK MÜHENDİSLİĞİ BÖLÜMÜ'):
    x = p(text, 0); x.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for r in x.runs: r.bold = True
x=p('BİTİRME ÇALIŞMASI', 0); x.paragraph_format.space_before=Pt(32); x.alignment=WD_ALIGN_PARAGRAPH.CENTER
for r in x.runs:r.bold=True
x=p('FUTBOL ANALİTİĞİ İÇİN YAPAY ZEKÂ TABANLI\nKARAR DESTEK SİSTEMİ TASARIMI', 18)
x.style='Title'; x.alignment=WD_ALIGN_PARAGRAPH.CENTER; x.paragraph_format.space_before=Pt(34)
x=p('5. Hafta Raporu', 0); x.alignment=WD_ALIGN_PARAGRAPH.CENTER
x=p('Tez Yöneticisi: Prof. Dr. Nazmiye Yahnioğlu', 0); x.paragraph_format.space_before=Pt(34); x.alignment=WD_ALIGN_PARAGRAPH.CENTER
x=p('21052020\nAlper Güner', 0); x.paragraph_format.space_before=Pt(26); x.alignment=WD_ALIGN_PARAGRAPH.CENTER
x=p('İstanbul, 2026', 0); x.paragraph_format.space_before=Pt(55); x.alignment=WD_ALIGN_PARAGRAPH.CENTER

setup_section(doc.add_section(WD_SECTION_START.NEW_PAGE), 'lowerRoman')
x=doc.add_paragraph('İÇİNDEKİLER', style='Title'); x.paragraph_format.space_after=Pt(18)
field(doc.add_paragraph(), ' TOC \\o "1-2" \\h \\z \\u ')
h('ŞEKİL LİSTESİ', new=True)
figure_list_position=doc.paragraphs[-1]._p
h('TABLO LİSTESİ', new=True)
list_anchor = doc.paragraphs[-1]
# Entries are inserted after the body exists, with Word-updated PAGEREF fields.
table_list_position = list_anchor._p
h('SEMBOL VE KISALTMA LİSTESİ', new=True)
for text in (
    'B: Kadro için tanımlanan bütçe (EUR).',
    'cᵢ: i oyuncusu için kullanılan tarihli maliyet göstergesi (EUR).',
    'dᵢ: i oyuncusunun 90 günlük logaritmik değer değişimi.',
    'qᵢᵣ: i oyuncusunun r mevkisindeki referans tercih puanı.',
    'Vᵢ(t): i oyuncusunun t tarihindeki kaynak piyasa değeri (EUR).',
    'xᵢᵣ: i oyuncusu r mevkisine seçildiğinde 1, aksi durumda 0 olan değişken.',
    'DF: Defans; FW: Forvet; GK: Kaleci; MF: Orta saha.',
    'EUR: Avro; CSV: Virgülle ayrılmış veri dosyası; JSON: JavaScript Object Notation.',
    'GMM: Gauss karışım modeli; HGB: Histogram tabanlı gradyan artırma.',
    'MAE: Ortalama mutlak hata; MILP: Karma tamsayılı doğrusal programlama.',
    'Ridge: L2 cezası içeren doğrusal regresyon; xG: Beklenen gol.',
    'SHA-256: Dosya bütünlüğünün denetlenmesinde kullanılan özet algoritması.',
    'β: Ridge regresyon katsayıları; λ: Ridge düzenlileştirme katsayısı.',
    'η: Gradyan artırma öğrenme oranı; μ: Küme merkezi.',
): p(text, 12)
h('ÖNSÖZ', new=True)
p('Bu ara rapor, Matematik Mühendisliği Bitirme Çalışması kapsamında geliştirilen futbol analitiği karar destek sisteminin beşinci hafta sonundaki durumunu sunmak amacıyla hazırlanmıştır. Çalışmanın odağı, çok sezonlu oyuncu verilerinin matematiksel modellerle değerlendirilmesi ve sonuçların yerel bir web arayüzünde incelenebilmesidir.')
p('Rapor kapsamında veri hazırlama, istatistiksel profil çıkarımı, mevkiye göre değer öngörüsü ve tarihsel kadro optimizasyonuna ilişkin tamamlanan uygulamalar ele alınmıştır. İçindekiler ve kaynaklar bu raporda kullanılan içerik için tamamlanmış; deney bulguları ile sonraki aşamalara ait hedefler ayrı açıklanmıştır. Rapor, tamamlanmış nihai tezin yerine geçmemektedir.')
p('Sayısal bulgular 24 Ekim 2026 tarihinde doğrulanmış deney kayıtlarına dayanmaktadır. Raporun düzenleme tarihi 27 Ekim 2026 olup, bu tarih değişikliği modellerin yeniden eğitildiği veya piyasa değerlerinin bu tarihte yeniden doğrulandığı anlamına gelmemektedir.')
x=p('Alper Güner\nİstanbul, Ekim 2026'); x.alignment=WD_ALIGN_PARAGRAPH.RIGHT
h('ÖZET', new=True)
p('Bu çalışmada futbolcu istatistiklerinden oyuncu inceleme ve bütçeli kadro planlama süreçlerine destek sağlayan bir sistem geliştirilmiştir. Beş Avrupa ligine ait 2017/18–2026/27 dönemindeki 10 sezon bir araya getirilmiş; 26.160 kaynak kulüp-sezon kaydından 25.558 lig bazlı oyuncu-sezon profili üretilmiştir. Kimlik eşleştirme, eksik veri ve bilgi zamanı denetimleri uygulanmıştır.')
p('Piyasa değeri bileşeninde kaleci, defans, orta saha ve forvet için ayrı aday modeller değerlendirilmiştir. Geçmiş fiyat bilgisi bulunan oyuncular için 90 günlük logaritmik değer değişimi; fiyatı bulunmayanlar için ayrı değer düzeyi modelleri kurulmuştur. Eğitim, model seçimi, aralık kalibrasyonu ve son değerlendirme dönemleri ayrılmıştır. Aynı 4.335 son test gözleminde ortalama mutlak hata, fiyatı sabit tutma referansında 1,983 milyon EUR iken modelde 1,794 milyon EUR bulunmuş; yaklaşık %9,5 azalma elde edilmiştir.')
p('Oyuncu keşfi, karşılaştırma ve sezon geçmişi yerel web arayüzüne bağlanmıştır. Tarihsel ilk 11 seçimi, bütçe ve mevki kısıtları altında tamsayılı programlama ile çözülmüştür. Kaynak fiyatları ile deneysel model öngörüleri ayrı gösterilmiştir. Güncel fiyatların toplu doğrulanması, ayrıntılı alt mevkiler ve güncel kadro modeli bu aşamada tamamlanmamıştır.')
p('Anahtar kelimeler: Futbol analitiği, karar destek sistemi, makine öğrenmesi, piyasa değeri, tamsayılı programlama.')
h('ABSTRACT', new=True)
p('This study develops a decision support system for football player analysis and budget-constrained squad planning. Ten seasons from 2017/18 to 2026/27 across five European leagues were combined. A total of 26,160 source club-season records were transformed into 25,558 league-level player-season profiles. Player linkage, missing data and temporal availability were checked.')
p('Separate candidate valuation models were evaluated for goalkeepers, defenders, midfielders and forwards. A 90-day logarithmic value-change model was used when an eligible prior valuation was available; separate level models were used otherwise. Training, model selection, interval calibration and final evaluation were separated in time. On the same 4,335 final test observations, mean absolute error decreased from EUR 1.983 million for the unchanged-price baseline to EUR 1.794 million, a reduction of approximately 9.5 percent.')
p('Player discovery, comparisons and season histories were integrated into a local web application. A historical starting-eleven selection problem was solved using integer programming under budget and position constraints. Dated source valuations and experimental forecasts were displayed separately. Comprehensive verification of current valuations, detailed positional roles and a current-season squad model remain unfinished.')
p('Keywords: Football analytics, decision support system, machine learning, market value, integer programming.')

setup_section(doc.add_section(WD_SECTION_START.NEW_PAGE), 'decimal')
h('1. GİRİŞ')
p('Futbolda oyuncu seçimi, bir oyuncunun tek bir istatistik üzerinden sıralanmasından daha kapsamlı bir karar problemidir. Oyuncuların görevleri, oynama süreleri ve ekonomik göstergeleri farklıdır. Bu çalışmada bu farklılıkları görünür kılan, veri kaynağını ve matematiksel yöntemi açıklayabilen bir karar destek sistemi ele alınmıştır.')
h('1.1. Amaç Ve Araştırma Soruları', 2)
p('Amaç, gözlemci ve kulüp yöneticilerinin oyuncu havuzunu incelemesini, benzer profilleri karşılaştırmasını ve bütçe kısıtı altında alternatif kadroları değerlendirmesini sağlayan bir prototip oluşturmaktır. Temel araştırma soruları; mevkiye özgü özelliklerin değer öngörüsüne katkısı, geçmiş fiyat bilgisinin etkisi ve belirli bir tercih puanı altında bütçeli kadro seçiminin nasıl modellenebileceğidir.')
h('1.2. Literatürle İlişki Ve Çalışmanın Kapsamı', 2)
p('PlayeRank, futbol performansını çok boyutlu ve rolü gözeten bir çerçevede ele almaktadır [1]. Bu yaklaşım, farklı mevkileri aynı gol ölçütüyle değerlendirmeme gerekçesini desteklemektedir. Bu projede PlayeRank algoritması yeniden uygulanmış değildir; sezon özetlerinden ayrı mevki modelleri kurulmuştur.')
p('Decroos ve diğerleri, oyuncu aksiyonlarını maç bağlamında değerleyen VAEP yaklaşımını önermiştir [2]. Buradaki veri sezon toplamları düzeyinde olduğundan VAEP için gereken olay sırası ve konum bilgisi bulunmamaktadır. Aksiyon değeri, piyasa değeri ve kadro tercih puanı bu raporda farklı kavramlar olarak kullanılmaktadır.')
p('Beşinci hafta sonunda hedeflenen çıktı, nihai transfer kararı veren bir araç değil; veri hattı, ölçülmüş modeller ve yerel arayüzden oluşan incelenebilir bir araştırma prototipidir. Piyasa değeri gerçek transfer bedeli veya maaş olarak yorumlanmamıştır.')

h('2. VERİ SETLERİ VE ÖN İŞLEME', new=True)
p('Bu bölümde kullanılan kaynakların kapsamı, oyuncu kayıtlarının birleştirilmesi ve veri eksiklerinin işlenmesi açıklanmıştır. Veriler belirli sürümler halinde saklanmış; tekrar üretimde dosya bütünlüğü özetleri denetlenmiştir.')
h('2.1. Kaynaklar Ve Veri Kapsamı', 2)
p('2017/18–2023/24 istatistikleri, FBref kökenli çok sezonlu Kaggle arşivinden alınmıştır [3]. 2024/25, 2025/26 ve 2026/27 istatistikleri sırasıyla Hubert Sidorowicz tarafından paylaşılan v43, v36 ve v8 sürümlerinden kullanılmıştır [4–6]. Bunlar aynı tarihte güncellenen tek bir veri tabanı olarak varsayılmamıştır.')
table('Tablo 2.1 Veri kapsamının özeti', ['Gösterge', 'Kapsam'], [
    ['Ligler', 'Premier League, La Liga, Serie A, Bundesliga, Ligue 1'],
    ['Dönem', '2017/18–2026/27, toplam 10 sezon'],
    ['Kaynak kulüp-sezon kaydı', num(WEB['source_records'])],
    ['Lig bazlı oyuncu-sezon profili', num(WEB['total_profiles'])],
    ['2026/27 profilleri', '2.210 profil, 2.190 geçici oyuncu kimliği'],
    ['2025/26 ek kaynağı', '2.839 kaynak kaydı, 2.773 profil'],
], [6,9])
p('Tablo 2.1’deki profil sayısı benzersiz futbolcu sayısı değildir. Bir oyuncu farklı sezonlarda veya aynı sezonda farklı liglerde ayrı profillere sahip olabilmektedir. 2026/27 istatistik kaynağının güncelleme tarihi 20 Ekim 2026’dır. 2025/26 arşivi 1 Haziran 2026 tarihlidir; her oyuncunun tüm sezon maçlarını kapsadığı varsayılmamıştır.')
h('2.2. Piyasa Değerleri Ve Kimlik Eşleştirme', 2)
p('Tarihli piyasa değerleri, David Caribou tarafından paylaşılan Transfermarkt kökenli veri setinin v679 sürümünden alınmıştır [7]. İncelenen dosyalarda 50.149 oyuncu ve 656.301 değer kaydı bulunmuştur. Bu kopyadaki en yeni değer tarihi 12 Haziran 2026’dır. Veri setinin sayfa güncellemesi ile içindeki en yeni fiyat tarihi ayrı denetlenmiştir. Veri sağlayıcısının güncellemelerin durdurulmasına ilişkin açıklaması da incelenmiştir [8].')
p('İstatistik kaynağında ortak kalıcı kimlik bulunmadığından adın Unicode normalleştirmesi ve doğum yılıyla geçici kimlik oluşturulmuştur. Piyasa değeri kaynağına yalnız tekil, kesin ad ve doğum yılı eşleşmesiyle bağlanılmıştır. Yaklaşık ad benzerliğiyle belirsiz eşleşmeler otomatik kabul edilmemiştir. Geçici kimlikler bağımsız kimlik doğrulaması yerine geçmemektedir.')
h('2.3. Temizleme Ve Özellik Üretimi', 2)
p('Aynı oyuncu, sezon ve lig içindeki kulüp kayıtlarında sayım değişkenleri toplanmıştır. Oranlar toplam pay ve paydadan yeniden hesaplanmıştır. Sayım istatistikleri için 90 dakika başına dönüşüm uygulanmış; pas isabeti gibi yüzdeler ve parasal değerler bu dönüşüme alınmamıştır. Eksik veri gerçek sıfırdan ayrı saklanmış; sorunlu kayıtlar kalite bayraklarıyla belirtilmiştir.')
p('Yeni sezon kaynaklarında xG, ilerletici pas, kilit pas ve bazı savunma ölçümleri bulunmamaktadır. Kazanılan müdahale ile toplam müdahale eşit kabul edilmemiştir. Eksik alanlar gözlenmiş istatistik gibi doldurulmamıştır. Bu nedenle tarihsel tarz modeli yeni sezonlara doğrudan uygulanmış sayılmamıştır.')
figure('veri_akisi.png','Şekil 2.1 Kaynak veriden oyuncu profiline işleme akışı')
p('Şekil 2.1’de istatistik ve fiyat kaynaklarının ortak bir işleme hattında birleştirilmesi gösterilmiştir. Akışın temel çıktısı, kaynağı ve zaman bilgisi izlenebilen oyuncu-sezon profilidir. Şekil, uygulanan işleme adımlarının şematik gösterimidir; bağımsız bir model başarısı sonucu değildir.')

h('3. YAPAY ZEKÂ VE MAKİNE ÖĞRENMESİ MODELLERİ', new=True)
p('Bu çalışmada yapay zekâ, oyuncu verilerindeki ilişkilerin öğrenilmesi ve karar vericiye düzenli biçimde sunulması çerçevesinde ele alınmıştır. Sistem; istatistiksel öğrenme, benzerlik hesabı ve matematiksel optimizasyon bileşenlerini birlikte kullanmaktadır. Her bileşenin amacı farklıdır: değer modeli parasal bir büyüklüğü öngörürken kümeleme benzer istatistiksel profilleri gruplamakta, optimizasyon ise tanımlanmış kısıtlar altında seçim yapmaktadır.')
p('Veriden öğrenilen sonuçların geçerliliği yalnız kullanılan algoritmaya bağlı değildir. Eğitim verisinin hazırlanması, bilgi zamanının doğru ayrılması ve güçlü bir referansla karşılaştırma da gereklidir. Bu nedenle ön işlem parametrelerinin yalnız eğitim verisinden öğrenilmesi ve son testin seçim sürecinden ayrı tutulması esas alınmıştır [9].')
figure('model_mimarisi.png','Şekil 3.1 Sistemde öğrenme ve optimizasyon bileşenlerinin görevleri')
p('Şekil 3.1, makine öğrenmesi ile kadro seçiminin ilişkisini özetlemektedir. Bütçe kısıtını çözmek, tek başına oyuncunun gelecekteki başarısını öğrenmek anlamına gelmemektedir. Mevcut sistemde doğal dil üreten bir büyük dil modeli karar motoruna bağlanmamış; açıklamalar kaynak türleri, model bilgileri ve hesaplanmış sonuçlar üzerinden hazırlanmıştır.')
h('3.1. Denetimli Ve Denetimsiz Öğrenme',2,new=True)
p('Denetimli öğrenmede her eğitim örneği, bir özellik vektörü ve öğrenilecek hedef değerle temsil edilir. Bu projede özellik vektörü yaş, lig, kullanım düzeyi, geçmiş fiyat ve mevkiye uygun geçmiş istatistikleri içermektedir. Hedef, uygun başlangıç fiyatı bulunan oyuncularda 90 günlük logaritmik değer değişimidir. Başlangıç fiyatı olmayan durumlar için değer düzeyi ayrı modellenmiştir.')
p('Denetimsiz öğrenmede doğru küme etiketi önceden verilmez. Benzer gözlemler özellik uzayındaki yapıya göre gruplanır. Burada defans, orta saha ve forvet gruplarında istatistiksel tarz profilleri araştırılmıştır. Ortaya çıkan kümeler, bir antrenör tarafından doğrulanmış taktik rol veya oyuncu kalite sınıfı olarak adlandırılmamıştır.')
p('Denetimli modelde başarı tahmin hatasıyla, kümelemede ise ayrışma ve kararlılıkla değerlendirilmiştir. Bu iki görev tek bir “yapay zekâ doğruluğu” yüzdesine indirgenmemiştir. Bir oyuncunun yakın komşularının bulunması, o oyuncuların eşit ekonomik değerde veya aynı taktik görevde olduğunu da göstermez.')
h('3.2. Ridge Regresyonu',2)
p('Ridge regresyonu, doğrusal regresyonun katsayılarına L2 cezası ekleyen bir yöntemdir [10]. Futbol istatistikleri birbiriyle ilişkili olabildiğinden katsayıların büyümesini sınırlayan bir referans model olarak değerlendirilmiştir. Model, dönüştürülmüş özelliklerin ağırlıklı toplamıyla hedefi tahmin etmektedir. Kayıp ve düzenlileştirme dengesi Eşitlik (3.1)’de verilmiştir.')
equation('En küçükle  Σᵢ (yᵢ − β₀ − xᵢᵀβ)² + λ Σⱼ βⱼ²','3.1')
p('Burada yᵢ öğrenilecek hedefi, xᵢ özellik vektörünü, β katsayıları, β₀ sabit terimi ve λ düzenlileştirme katsayısını göstermektedir. Ceza, katsayıların aşırı büyümesini sınırlar; modelin doğrusal ilişki varsayımını ortadan kaldırmaz. Özellikler farklı ölçeklerde olduğunda cezanın etkisi de değişebileceğinden ön işlem eğitim döneminden hesaplanmıştır.')
p('Değer deneyinde λ = 100 kullanılmıştır. Fiyat geçmişi bulunan örneklerde hedef doğrudan EUR değeri yerine logaritmik değişimdir. Tahmin başlangıç fiyatıyla birleştirilerek EUR ölçeğine dönüştürülmüştür. Forvet grubunda rol özellikli Ridge adayı seçim döneminde en düşük hatayı verdiği için son değerlendirmede kullanılmıştır. Bir oyuncu örneğine bakılarak katsayı ayarı yapılmamıştır.')
h('3.3. Histogram Tabanlı Gradyan Artırma',2)
p('Histogram tabanlı gradyan artırma, karar ağaçlarını ardışık biçimde birleştiren bir regresyon yöntemidir [11]. Her yeni ağaç, mevcut birleşik modelin kaybını azaltacak bir düzeltme öğrenir. Sayısal özellikler bölmelere ayrıldığı için olası eşiklerin değerlendirilmesi bu bölmeler üzerinden yürütülür. Modelin eklemeli yapısı Eşitlik (3.2) ile özetlenmiştir.')
equation('Fₘ(x) = Fₘ₋₁(x) + η hₘ(x)','3.2')
p('Fₘ mevcut birleşik tahmini, hₘ yeni ağacın katkısını ve η öğrenme oranını göstermektedir. Kare hata kaybında düzeltmeler tahmin artıklarıyla ilişkilidir. Bu yapı, yaş ile fiyat veya kullanım ile geçmiş performans arasındaki doğrusal olmayan ilişkileri temsil edebilir. Ağaç sayısı, yaprak sayısı ve öğrenme oranı modelin esnekliğini etkiler.')
p('Deneyde 120 iterasyon, en çok 7 yaprak, yaprak başına en az 40 gözlem, 0,05 öğrenme oranı ve 10 L2 düzenlileştirmesi kullanılmıştır. Kaleci ve defansta rol özellikli HGB, orta sahada fiyat geçmişi ağırlıklı HGB seçilmiştir. Orta sahada rol özelliklerini ekleyen adayın seçim hatası daha düşük çıkmamıştır. Bu nedenle aynı algoritmanın her mevkide aynı özelliklerle kullanılması zorunlu tutulmamıştır.')
h('3.4. K-means İle İstatistiksel Profil Çıkarımı',2)
p('K-means, gözlemleri k adet merkez çevresinde gruplayan bir kümeleme yöntemidir [12]. Amaç, gözlemlerin atandıkları merkeze olan kareli uzaklıklarının toplamını azaltmaktır. Bu projede merkezler dokuz boyutlu dönüştürülmüş istatistik uzayında hesaplanmıştır. Kümeler bir başarı sıralaması değil, benzer istatistiksel örüntüleri temsil eden gruplardır.')
equation('En küçükle  Σᵢ ‖zᵢ − μc(i)‖²','3.3')
p('Eşitlik (3.3)’te zᵢ ölçeklenmiş oyuncu profilini, μc(i) oyuncunun atandığı kümenin merkezini göstermektedir. Şut, kilit pas, ilerletici pas ve taşıma, pas denemesi, pas isabeti, müdahale, top kesme ve uzaklaştırma kullanılmıştır. Ölçekleme yapılmazsa sayısal büyüklüğü yüksek bir değişken uzaklık hesabını baskılayabilir.')
p('Her saha oyuncusu mevkisi için k = 2, 3 ve 4 adayları denenmiştir. En az 600 dakika koşulu uygulanmış; çok küçük kümelere izin verilmemiştir. K-means için 10 farklı başlangıç kullanılmıştır. Doğrulama dönemindeki ayrışma ölçütüyle seçim yapılmış ve tarihsel deneyde her mevki için iki küme seçilmiştir. Güncel kaynakta gerekli dokuz özellik tamamlanmadığından bu modelin yeni sezonlara uygulanması tamamlanmış sayılmamıştır.')
h('3.5. Gauss Karışım Modeli',2)
p('Gauss karışım modeli, verinin birden fazla normal dağılım bileşeninden geldiği varsayımıyla çalışan olasılıksal bir kümeleme yöntemidir [13]. K-means’te her gözlem tek bir merkeze atanırken GMM her bileşen için üyelik ağırlığı hesaplayabilir. Bu ağırlık, model varsayımları altındaki istatistiksel üyelik ölçüsüdür; taktik rolün doğru olduğuna ilişkin uzman onayı değildir.')
p('Projede diyagonal kovaryanslı GMM, K-means ile aynı mevki ve özellik kapsamı üzerinde karşılaştırılmıştır. Diyagonal kovaryans, her bileşenin özellikler arasındaki tüm kovaryansları ayrı ayrı öğrenmesini engelleyen bir model kısıtıdır; özelliklerin gerçek dünyada bağımsız olduğunu kanıtlamaz. Her bileşen sayısı için üç başlangıç denenmiştir.')
p('GMM ve K-means adaylarında k = 2, 3 ve 4 ele alınarak üç mevki için toplam 18 aday yapı karşılaştırılmıştır. Adayların yakınsaması ve asgari küme büyüklüğü kontrol edilmiştir. Son seçimde K-means’in daha yüksek doğrulama silhouette değeri vermesi, GMM’nin bütün futbol verilerinde daha zayıf olduğu anlamına gelmez; sonuç kullanılan özellikler ve dönemle sınırlıdır.')
h('3.6. Başarı Ölçütleri Ve Referans Modeller',2)
p('Regresyon hatası için ortalama mutlak hata kullanılmıştır. MAE, gerçek değer ile tahmin arasındaki mutlak farkların ortalamasıdır [14]. EUR ölçeğinde hesaplandığında ekonomik hatanın büyüklüğünü doğrudan ifade eder; yüksek değerli oyuncuların büyük tutarlı hatalarına duyarlıdır. Eşitlik (3.4)’te n karşılaştırılan örnek sayısıdır.')
equation('MAE = (1/n) Σᵢ |Vᵢ − V̂ᵢ|','3.4')
p('Ana referans, karar tarihinde bilinen fiyatın 90 gün sonra da aynı kalacağını varsayan sabit fiyat yaklaşımıdır. Bu referans da aynı örnekler ve aynı hedef tarihlerinde değerlendirilmiştir. Dolayısıyla yeni modelin katkısı, zayıf bir rastgele tahmine göre değil, geçmiş fiyat bilgisini kullanan uygulanabilir bir başlangıç yaklaşımına göre ölçülmüştür.')
p('Kümeleme için silhouette değeri küme içi yakınlık ile diğer kümelere uzaklığı karşılaştırır. Kararlılık için oyuncu kimliği düzeyindeki yeniden örneklemelerde düzeltilmiş Rand indeksi incelenmiştir. Bu ölçütler gerçek taktik rol etiketlerine karşı sınıflandırma doğruluğu değildir [15]. Öngörü aralıkları için ayrıca gerçek hedefin aralık içinde kaldığı örnek oranı raporlanmıştır.')
h('3.7. Açıklanabilirlik Ve Karar Desteğinin Sınırı',2)
p('Açıklanabilirlik, bu aşamada hangi veri kaynağının, mevki grubunun, model adayının ve geçmiş dönemlerin kullanıldığının gösterilmesiyle sağlanmıştır. Model çıktısı kaynak fiyatı veya transfer tavsiyesiyle karıştırılmamıştır. Arayüzde tarih, eksik özellikler ve düşük bilgi uyarıları görünür tutulmuştur.')
p('SHAP veya LIME temelli bireysel katkı analizi bu sürümde uygulanmamıştır. Bir özelliğin modele girdi olarak verilmesi, belirli oyuncunun tahminini hangi yönde ve ne kadar değiştirdiğinin ölçüldüğü anlamına gelmemektedir. Bu nedenle mevcut açıklamalar yerel özellik katkısı veya nedensel etki olarak sunulmamıştır.')

h('4. MATEMATİKSEL MODEL VE YÖNTEM', new=True)
p('Yöntem üç bileşenden oluşmaktadır: istatistiksel profil ve benzerlik, mevkiye göre değer öngörüsü ve bütçeli kadro seçimi. Her bileşenin girdisi, hedefi ve değerlendirme ölçütü ayrı tanımlanmıştır.')
h('4.1. Özellik Dönüşümü Ve Profil Benzerliği', 2)
p('Sayım özellikleri dakika üzerinden normalize edilmiştir. Eğitim verisinde hesaplanan dönüşüm, eksik tamamlama ve ölçekleme parametreleri sonraki dönemlere uygulanmıştır. Bu ayrım veri sızıntısını azaltmak için kullanılmıştır [9]. İstatistiksel profil deneyinde dokuz özellik üzerinde, defans, orta saha ve forvet için K-means ve diyagonal GMM adayları karşılaştırılmıştır. Aynı mevkideki ölçeklenmiş özellikler arasında Öklid uzaklığıyla benzerlik hesaplanmıştır.')
equation('zᵢⱼ = 90 aᵢⱼ / mᵢ', '4.1')
p('Eşitlik (4.1)’de aᵢⱼ, i oyuncusunun j istatistiğindeki sayımı; mᵢ oynadığı dakikayı göstermektedir. Düşük dakika etkisini sınırlamak için profil deneyinde en az 600 dakika koşulu uygulanmıştır. Dokuz özellikli tarihsel tarz deneyi ile değer modelinin mevkiye göre özellik kümeleri aynı değildir.')
h('4.2. Mevkiye Göre Değer Öngörüsü', 2)
p('İlk değer modelinde geçmiş fiyat kullanılmadığı için güçlü bir sabit fiyat referansına karşı yetersizlik görülmüştür. İkinci sürümde karar tarihi s ve hedef tarihi t arasında 90 gün tanımlanmıştır. Başlangıç değeri, s tarihine kadar bilinen en son uygun kayıttır. t tarihindeki hedef, s sonrasında ve t tarihine kadar yeni değer kaydı bulunan örneklerden oluşturulmuştur.')
equation('dᵢ = ln(1 + Vᵢ(t)) − ln(1 + Vᵢ(s))', '4.2')
p('Eşitlik (4.2)’deki logaritmik değişim Ridge regresyonu [10], histogram tabanlı gradyan artırma [11] ve fiyatı sabit tutma referansıyla karşılaştırılmıştır. Ridge için düzenlileştirme katsayısı 100 alınmıştır. HGB adaylarında 120 iterasyon, 7 yaprak, 40 asgari yaprak gözlemi ve 0,05 öğrenme oranı kullanılmıştır. Adayların seçimi son test sonuçlarına göre yapılmamıştır.')
table('Tablo 4.1 Mevkilere göre denenen performans özellikleri', ['Mevki', 'Özellikler'], [
    ['Kaleci', 'Kurtarış, yenilen gol, maç başına gol yemeden bitirme'],
    ['Defans', 'Kazanılan müdahale, top kesme, uzaklaştırma, toplam müdahale, ilerletici pas, pas yüzdesi'],
    ['Orta saha', 'Asist, kilit pas, ilerletici pas ve taşıma, pas yüzdesi, kazanılan müdahale, top kesme'],
    ['Forvet', 'Penaltısız gol ve xG, şut, asist, kilit pas, ilerletici taşıma'],
], [3,12])
p('Tablo 4.1’deki özellikler mevkiye göre aday modellerde denenmiştir; her kaynak ve sezonda tamamı mevcut değildir. Defans adaylarına gol, asist ve şut verilmemiştir. Yaş, lig, oynama süresi, başlangıç fiyatının yaşı ve erişilebilir fiyat değişimi de değerlendirilmiştir. Önceki iki erişilebilir sezon ayrı tutulmuş; eksik gözlemler ayrıca işaretlenmiştir. Kısa güncel sezon verisi tamamlanmış sezon girdisi gibi kullanılmamıştır.')
p('Kaynak başlangıç fiyatı bulunmayan oyuncular için ayrı değer düzeyi modelleri kurulmuştur. Geçmişi yetersiz olan durumlarda düşük bilgi uyarısı verilmiştir. Kaynak kaydı, model öngörüsü ve doğrulanmış güncel fiyat birbirinden ayrılmıştır.')
h('4.3. Zaman Ayrımı Ve Belirsizlik', 2)
table('Tablo 4.2 Değer modeli için zaman ayrımı', ['Aşama', 'Hedef dönem', 'Gözlem'], [
    ['Eğitim', 'Ekim 2018–Temmuz 2023', '32.945'],
    ['Aday seçimi', 'Ekim 2023–Nisan 2024', '4.319'],
    ['Aralık kalibrasyonu', 'Temmuz 2024–Temmuz 2025', '8.379'],
    ['Son değerlendirme', 'Ekim 2025, Ocak ve Nisan 2026', '4.343'],
], [4.1,8.3,2.6])
p('Tablo 4.2’deki son 4.343 gözlemin 4.335’inde uygun başlangıç fiyatı vardır. Karşılaştırmalı ana sonuçlar bu aynı 4.335 örnekte hesaplanmıştır. Sezon özetlerinin izleyen 1 Temmuz’da erişilebilir olduğu varsayılmıştır. Eski yayın sürümleri bulunmadığından bu, gerçek zamanlı veri arşiviyle kanıtlanmış bir deney değildir. Aynı oyuncular farklı dönemlerde yer alabilmektedir.')
p('Öngörü aralıkları ayrı kalibrasyon döneminin logaritmik hata dağılımından türetilmiştir. Hedeflenen %90 kapsamın test döneminde gerçekleşip gerçekleşmediği ayrıca ölçülmüştür. Model ile referans arasındaki MAE farkı için oyuncu kimliği düzeyinde 200 bootstrap tekrarı kullanılmıştır; bu yaklaşım farklı piyasa dönemlerinden doğabilecek belirsizliğin tamamını kapsamaz.')
figure('zaman_ayrimi.png','Şekil 4.1 Değer deneyinde zaman ayrımı ve 90 günlük karar ufku')
p('Şekil 4.1’de eğitim, aday seçimi, kalibrasyon ve son test için ayrılan hedef tarih aralıkları gösterilmiştir. Seçim için kullanılan dönem son testten ayrıdır. Kalibrasyon, model adayını seçmek için değil, öngörü aralığının genişliğini belirlemek için kullanılmıştır. Kutuların eşit genişliği dönemlerin eşit uzunlukta olduğu anlamına gelmemektedir.')
h('4.4. Bütçeli Kadro Seçimi', 2,new=True)
p('Kadro seçimi için ikili oyuncu-mevki değişkenleriyle doğrusal bir model kurulmuş ve SciPy MILP çözücüsü kullanılmıştır [16]. Eşitlik (4.3) tercih puanını en yükseğe çıkarmaktadır. Eşitlik (4.4) bütçeyi, (4.5) mevki sayısını ve (4.6) aynı oyuncunun en çok bir kez seçilmesini tanımlamaktadır.')
equation('En büyükle  Σᵢ Σᵣ qᵢᵣ xᵢᵣ', '4.3')
equation('Σᵢ Σᵣ cᵢ xᵢᵣ ≤ B', '4.4')
equation('Σᵢ xᵢᵣ = nᵣ    her r mevkisi için', '4.5')
equation('Σᵣ xᵢᵣ ≤ 1,    xᵢᵣ ∈ {0, 1}', '4.6')
p('nᵣ gerekli oyuncu sayısıdır; 4-3-3 düzeninde kaleci, defans, orta saha ve forvet için sırasıyla 1, 4, 3 ve 3 alınmıştır. Uygun olmayan oyuncu-mevki atamalarına izin verilmemiş; yerel kimlik ve kaynak kimliği üzerinden tekrar seçim engellenmiştir. qᵢᵣ insan tarafından belirlenen ağırlıklarla oluşturulan referans yüzdelik puanıdır; öğrenilmiş gelecek maç başarısı değildir. cᵢ tarihli piyasa değerine dayanan maliyet göstergesidir.')

h('5. UYGULAMA VE DENEYSEL BULGULAR', new=True)
p('Bu bölümde beşinci haftaya kadar üretilen veri, model ve arayüz çıktıları sunulmuştur. Sonuçlar kaydedilmiş deney dosyalarından alınmış; yapılması planlanan çalışmalar tamamlanmış gibi değerlendirilmemiştir.')
h('5.1. Değer Modelinin Son Değerlendirmesi', 2)
score=MODEL['overall_paired_evaluation']
gain=100*(1-score['model']['mae_eur']/score['persistence']['mae_eur'])
p(f"Aynı {num(score['model']['rows'])} gözlemde MAE, fiyatı sabit tutma referansında {num(score['persistence']['mae_eur']/1e6,3)} milyon EUR; modelde {num(score['model']['mae_eur']/1e6,3)} milyon EUR bulunmuştur. Göreli azalma %{num(gain,1)}’dir. Bu değer doğruluk oranı olarak yorumlanmamıştır. Mevki bazlı sonuçlar Tablo 5.1’de verilmiştir.")
rows=[]
names={'GK':'Kaleci','DF':'Defans','MF':'Orta saha','FW':'Forvet'}
methods={'hgb_role':'HGB ve rol','hgb_price':'HGB ve fiyat','ridge_role':'Ridge ve rol','ridge_price':'Ridge ve fiyat','persistence':'Sabit fiyat'}
for family in ('GK','DF','MF','FW'):
    v=MODEL['families'][family]['delta']
    rows.append([names[family],methods[v['selected_candidate']],num(v['evaluation']['rows']),num(v['evaluation']['mae_eur']/1e6,3),num(v['persistence_evaluation']['mae_eur']/1e6,3)])
table('Tablo 5.1 Mevkiye göre son test hataları', ['Mevki','Seçilen aday','n','Model MAE','Referans MAE'], rows, [2.4,3.6,1.5,3.75,3.75])
p(' MAE değerleri milyon EUR cinsindendir. Orta sahada rol istatistiklerini içermeyen fiyat geçmişi ağırlıklı HGB adayı seçilmiştir. Ortak yaş, lig ve kullanım bilgileri bu adayda korunmuştur. Diğer mevki modellerinde rol özellikleri bulunan adaylar seçilmiştir.',12)
p('Mevki bazında öngörü aralığı kapsamı yaklaşık %84,5–%90,1 arasında ölçülmüştür; nominal %90 kapsam her grupta sağlanmamıştır. Model eksi referans MAE farkı için oyuncu bazlı bootstrap %95 aralığı −0,242 ile −0,142 milyon EUR bulunmuştur. Sonuçlar değer güncellemesi gözlenen örneklere koşulludur.')
figure('mevki_mae.png','Şekil 5.1 Mevkiye göre model ve sabit fiyat referansının MAE karşılaştırması')
p('Şekil 5.1’de Tablo 5.1’in sonuçları grafikle gösterilmiştir. Her mevkide modelin toplam son test MAE değeri referanstan düşüktür. Grupların örnek sayıları ve fiyat dağılımları farklı olduğundan mevki hatalarının büyüklükleri tek başına oyuncu değerlendirme zorluğunun kesin sıralaması olarak yorumlanmamıştır. Şekil, kaydedilmiş deney sonuçlarından üretilmiştir.')
table('Tablo 5.2 Hedef tarihine göre son test hataları', ['Hedef tarihi','n','Model MAE','Referans MAE'], [
    [date,num(v['model']['rows']),num(v['model']['mae_eur']/1e6,3),num(v['persistence']['mae_eur']/1e6,3)] for date,v in MODEL['evaluation_by_date'].items()
], [4.2,2,4.4,4.4])
p(' Birim milyon EUR’dur. Tablo 5.2’de Ocak 2026 döneminde modelin MAE değeri sabit fiyat referansından biraz yüksektir. Dolayısıyla toplam iyileşmenin her tarihte tekrarlandığı ileri sürülmemektedir. Fiyat geçmişinin kapatıldığı ayrı değerlendirmede değer düzeyi modellerinin MAE değerleri 3,37–6,75 milyon EUR aralığındadır. Kaynak fiyatı olmayan gerçek güncel oyuncularda hata doğrudan ölçülmüş değildir.')
figure('donem_mae.png','Şekil 5.2 Hedef tarihlerine göre model ve referans hataları')
p('Şekil 5.2, model avantajının dönemler arasında değiştiğini göstermektedir. Ekim 2025 ve Nisan 2026’da hata azalırken Ocak 2026’da küçük bir artış vardır. Toplam MAE bu üç değerin basit ortalaması değildir; her dönemin gözlem sayısıyla ağırlıklandırılmış ortak örnek hatasıdır. İleri dönemlerde modelin izlenmesi ve gerekirse yeniden değerlendirilmesi bu nedenle önemlidir.')
h('5.2. Tarihsel Kadro Deneyi', 2)
p('2024/25 istatistikleri ve 1 Temmuz 2025 veya öncesindeki fiyatlar kullanılarak 4-3-3 ilk 11 senaryosu çözülmüştür. Aday havuzu 1.531 lig profili ve 1.517 kaynak oyuncudan oluşmuştur. Tablo 5.3’te her bütçe altında aynı matematiksel amaç için elde edilen sonuçlar verilmiştir.')
table('Tablo 5.3 Tarihsel kadro optimizasyonu sonuçları', ['Bütçe','Maliyet','Tercih puanı','Çözüm durumu'], [
    ['25','24,2','870,370','Optimal'],['50','49,7','903,247','Optimal'],['100','99,7','936,134','Optimal']
], [2.5,3,4.5,5])
p(' Bütçe ve maliyet milyon EUR cinsindendir. Sıfır bütçeli kontrol uygulanabilir bulunmamıştır. “Optimal” ifadesi tanımlanan amaç, kısıtlar ve çözücü toleransıyla sınırlıdır. Daha yüksek tercih puanı gerçek maç başarısının arttığını göstermez. Bu deney tarihsel bir senaryodur; 2026/27 kadro planlaması değildir.')
h('5.3. Yerel Web Arayüzü Ve Doğrulama', 2)
p('Oyuncu keşfi, sezon ve lig filtreleri, mevki ve dakika sınırı, karşılaştırma, sezon geçmişi ve CSV aktarımı uygulanmıştır. Arayüz 127.0.0.1:4173, kadro servisi 127.0.0.1:4174 adresinde yalnız yerel olarak çalışmaktadır.')
p('Tarihli kaynak kaydı, varsa tutarı ve tarihiyle gösterilmiştir. Modelin 90 günlük öngörüsü ayrı sunulmuştur. Kaynak fiyatı bulunmayanlarda deneysel tahmin ve belirsizlik aralığı kullanılmıştır. Tahminler doğrulanmış güncel kaynak fiyatı olarak etiketlenmemiştir.')
p(f"24 Ekim doğrulamasında {TESTS['python_tests_passed']} Python ve {TESTS['web_tests_passed']} web testi geçmiştir. {num(CHECK['temporal_rows_checked'])} satırda bilgi zamanı ve hedef tekilliği denetlenmiştir. {num(CHECK['current_checkpoint_to_web_profiles'])} güncel profilin modelden yeniden hesaplanması web çıktılarıyla eşleşmiş; tekrar üretimde dosya özetleri aynı kalmıştır.")
figure('deger_sunum_akisi.png','Şekil 5.3 Arayüzde kaynak kaydı ve model öngörüsünün ayrılması')
p('Şekil 5.3’te her oyuncu için bir değer karşılığı sunulurken kanıt türünün nasıl korunduğu gösterilmiştir. Kaynak kaydı eski olabilir; bu durumda güncelliği doğrulanmış gibi sunulmaz. Kaynak kaydı bulunmayanlarda tahminin belirsizliği ve düşük bilgi durumu belirtilir. Bu gösterim kuralı, tahminin kesin piyasa fiyatı sanılmasını önlemek için uygulanmıştır.')

h('6. SONUÇLAR VE ÖNERİLER', new=True)
p('Beşinci hafta sonunda çok sezonlu veri hattı, yerel oyuncu inceleme arayüzü, ölçülmüş mevki bazlı değer deneyi ve tarihsel kadro optimizasyonu tamamlanmıştır. Değer modelinin güçlü bir sabit fiyat referansına karşı aynı örneklerde değerlendirilmesi sağlanmıştır. Kaynak kayıtları, model öngörüleri ve tarihsel senaryolar arayüzde ayrılmıştır.')
h('6.1. Mevcut Sınırlılıklar', 2)
p('27 Ekim tarihli bu rapor hazırlanırken kullanılan 24 Ekim model çıktılarında doğrulanmış güncel kaynak fiyatı sayısı sıfırdır. 2.190 geçici oyuncunun 582’sinde karar anına uygun başlangıç fiyatı, 463’ünde erişilebilir önceki sezon istatistiği bulunmamaktadır; bu gruplar örtüşebilir. Tarihli arşiv fiyatının mevcut olması güncel piyasa değerinin doğrulandığı anlamına gelmemektedir.')
p('Stoper, bek, ön libero ve hücumcu orta saha gibi ayrıntılı tarihli mevki etiketleri; sözleşme süresi, maaş, hava mücadelesi ve blok verileri tamamlanmamıştır. Güncel kaynaklardaki gelişmiş pas ve savunma eksikleri model kapsamını sınırlandırmaktadır. İstatistiksel kümelerin gerçek taktik roller olduğu uzman değerlendirmesiyle doğrulanmamıştır.')
p('Sezon bilgilerinin erişilebilirlik varsayımı, dönemler arasında tekrarlanan oyuncular ve hedef fiyat güncellemelerine koşullu örnekleme sonuçların genellenebilirliğini sınırlamaktadır. Güncel tarz modeli ile güncel bütçeli kadro bağlantısı tamamlanmış sayılmamıştır.')
h('6.2. Sonraki Aşama', 2)
p('İzleyen aşamada tarihli güncel fiyat ve ayrıntılı mevki kaynaklarının araştırılması; eksik geçmişi olan oyuncuların ayrı değerlendirilmesi; hata sonuçlarının lig, yaş, dakika ve hedef tarihine göre ayrıntılandırılması planlanmaktadır. Ortak özelliklerle güncel tarz ve benzerlik modeli kurulacak, ardından güncel kadro seçimi için kaynak fiyatı ve model öngörüsü senaryoları ayrı karşılaştırılacaktır.')
p('Nihai tezde belirsizlik altında kadro seçiminin duyarlılığı ve farklı bütçe senaryoları incelenecektir. Bu çalışmalar henüz yapılmış sonuç olarak sunulmamıştır. Bu raporun içindekiler ve kaynakları mevcut içerik için tamamlanmış olup nihai tezde yeni uygulamalar ve atıflarla güncellenecektir.')

h('KAYNAKLAR', new=True)
refs=[
    ('Pappalardo, L., Cintia, P., Ferragina, P., Massucco, E., Pedreschi, D. ve Giannotti, F. (2019), “PlayeRank: Data-driven Performance Evaluation and Player Ranking in Soccer via a Machine Learning Approach”, ACM Transactions on Intelligent Systems and Technology, 10(5), Makale 59, 1–27. DOI: 10.1145/3343172.', 'https://arxiv.org/abs/1802.04987'),
    ('Decroos, T., Bransen, L., Van Haaren, J. ve Davis, J. (2019), “Actions Speak Louder than Goals: Valuing Player Actions in Soccer”, Proceedings of the 25th ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, 1851–1861. DOI: 10.1145/3292500.3330758.', 'https://tomdecroos.github.io/reports/kdd19_tomd.pdf'),
    ('akshankrithick (t.y.), “FBref 2017–2024 for Europe’s Top 5 Leagues”, Kaggle veri seti, kullanılan sürüm 2.', 'https://www.kaggle.com/datasets/akshankrithick/fbref-2017-2024-for-europes-top-5-leagues'),
    ('Sidorowicz, H. (t.y.), “Football Players Stats (2024–2025)”, Kaggle veri seti, kullanılan sürüm 43.', 'https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2024-2025'),
    ('Sidorowicz, H. (t.y.), “Football Players Stats (2025–2026)”, Kaggle veri seti, kullanılan sürüm 36; arşiv güncellemesi 1 Haziran 2026.', 'https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2025-2026'),
    ('Sidorowicz, H. (t.y.), “Football Players Stats (2026–2027)”, Kaggle veri seti, kullanılan sürüm 8; arşiv güncellemesi 20 Ekim 2026.', 'https://www.kaggle.com/datasets/hubertsidorowicz/football-players-stats-2026-2027'),
    ('Caribou, D. (t.y.), “Football Data from Transfermarkt”, Kaggle veri seti, kullanılan sürüm 679; oyuncu ve tarihli piyasa değeri dosyaları.', 'https://www.kaggle.com/datasets/davidcariboo/player-scores'),
    ('dcaribou (2026), “Dataset updates are paused — data is current to 6 July 2026”, transfermarkt-datasets, GitHub Discussion 383. Sağlayıcı açıklamasıdır; kullanılan kopyadaki en yeni fiyat tarihi ayrıca denetlenmiştir.', 'https://github.com/dcaribou/transfermarkt-datasets/discussions/383'),
    ('scikit-learn geliştiricileri (t.y.), “Common pitfalls and recommended practices”, resmî dokümantasyon.', 'https://scikit-learn.org/stable/common_pitfalls.html'),
    ('scikit-learn geliştiricileri (t.y.), “Ridge”, resmî API dokümantasyonu.', 'https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.Ridge.html'),
    ('scikit-learn geliştiricileri (t.y.), “HistGradientBoostingRegressor”, resmî API dokümantasyonu.', 'https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingRegressor.html'),
    ('scikit-learn geliştiricileri (t.y.), “KMeans”, resmî API dokümantasyonu.', 'https://scikit-learn.org/stable/modules/generated/sklearn.cluster.KMeans.html'),
    ('scikit-learn geliştiricileri (t.y.), “Gaussian mixture models”, resmî kullanıcı rehberi.', 'https://scikit-learn.org/stable/modules/mixture.html'),
    ('scikit-learn geliştiricileri (t.y.), “Metrics and scoring: quantifying the quality of predictions”, resmî kullanıcı rehberi.', 'https://scikit-learn.org/stable/modules/model_evaluation.html'),
    ('scikit-learn geliştiricileri (t.y.), “Clustering performance evaluation”, resmî kullanıcı rehberi.', 'https://scikit-learn.org/stable/modules/clustering.html#clustering-performance-evaluation'),
    ('SciPy geliştiricileri (t.y.), “scipy.optimize.milp”, resmî API dokümantasyonu.', 'https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.milp.html'),
]
for i,(text,url) in enumerate(refs,1):
    x=p(f'[{i}] {text}\n{url}')
    x.alignment=WD_ALIGN_PARAGRAPH.LEFT
    x.paragraph_format.keep_together=True
    # Soft break opportunities in long URLs, retaining the exact address in the source record.
    for run in x.runs:
        run.text = run.text.replace(url, url.replace('/', '/\u200b').replace('-', '-\u200b').replace('.', '.\u200b'))

# Populate both front lists with live page reference fields.
for position,items in ((figure_list_position,figure_captions),(table_list_position,captions)):
    cursor=position
    for title,key in items:
        x=doc.add_paragraph()
        x.paragraph_format.space_after=Pt(12)
        x.paragraph_format.tab_stops.add_tab_stop(Cm(15), WD_ALIGN_PARAGRAPH.RIGHT)
        x.add_run(title+'\t'); field(x, f' PAGEREF {key} \\h ')
        cursor.addnext(x._p); cursor=x._p

doc.core_properties.title='Futbol Analitiği İçin Yapay Zekâ Tabanlı Karar Destek Sistemi Tasarımı 5. Hafta Raporu'
doc.core_properties.author='Alper Güner'
doc.core_properties.subject='Matematik Mühendisliği Bitirme Çalışması Birinci Ara Rapor'
doc.core_properties.last_modified_by='Alper Güner'
doc.core_properties.created=doc.core_properties.modified=datetime(2026,10,27,12,tzinfo=timezone.utc)
doc.save(OUT)
(ROOT/'reports/BT_5_Hafta_Raporu_Guncel.md').write_text('\n\n'.join(transcript)+'\n',encoding='utf-8')
(ROOT/'reports/week5_submission_sources.json').write_text(json.dumps([{'number':i,'reference':t,'url':u} for i,(t,u) in enumerate(refs,1)],ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'docx':str(OUT),'model_id':MODEL['model_id'],'references':len(refs),'tables':len(captions),'figures':len(figure_captions)},ensure_ascii=False))
