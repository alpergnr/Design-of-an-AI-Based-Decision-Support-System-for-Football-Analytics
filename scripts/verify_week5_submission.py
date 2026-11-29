"""Verify the finalized first interim report, including saved Word field results."""
from pathlib import Path
import hashlib
import json
import re
from docx import Document
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
base=ROOT/'reports/BT_5_Hafta_Raporu_Guncel'
doc=Document(base.with_suffix('.docx'))
reader=PdfReader(base.with_suffix('.pdf'))
texts=[page.extract_text() for page in reader.pages]
assert len(texts)>18 and not reader.is_encrypted
assert all(len(t.strip())>100 for t in texts), 'Blank or almost empty page'
for term in ('Alper Güner','21052020','Prof. Dr. Nazmiye Yahnioğlu','İstanbul, 2026'):
    assert term in texts[0], term
for index, roman in enumerate(('ii','iii','iv','v','vi','vii','viii'),1):
    assert re.search(r'^\s*'+roman+r'\s*$',texts[index],re.M)
body_start=next(i for i,t in enumerate(texts) if re.search(r'^1\. GİRİŞ\s*$',t,re.M))
refs_start=next(i for i,t in enumerate(texts) if re.search(r'^KAYNAKLAR\s*$',t,re.M))
for i in range(body_start,len(texts)):
    assert re.search(r'^\s*'+str(i-body_start+1)+r'\s*$',texts[i],re.M)
titles=[p.text for p in doc.paragraphs if p.style.name in ('Heading 1','Heading 2') and (re.match(r'^\d+\.',p.text) or p.text=='KAYNAKLAR')]
def normal(s):return re.sub(r'\s+',' ',s).strip()
for title in titles:
    actual=next(i for i,t in enumerate(texts[body_start:],body_start) if normal(title) in normal(t))
    page=actual-body_start+1
    line=next(x for x in texts[1].splitlines() if x.startswith(title))
    assert line.strip().endswith(str(page)),line
for prefix,index in [('Şekil',2),('Tablo',3)]:
    entries=[p.text for p in doc.paragraphs if re.match('^'+prefix+r' \d+\.\d+ ',p.text) and '\t' not in p.text]
    assert len(entries)==6
    for title in entries:
        actual=next(i for i,t in enumerate(texts[body_start:],body_start) if normal(title) in normal(t))
        page=actual-body_start+1
        line=next(x for x in texts[index].splitlines() if x.startswith(title))
        assert line.strip().endswith(str(page)),line
body='\n'.join(texts[body_start:refs_start])
citations=[]
for match in re.finditer(r'\[\s*(\d+)\s*(?:[–-]\s*(\d+)\s*)?\]',body):
    first=int(match[1]); last=int(match[2] or first)
    for n in range(first,last+1):
        if n not in citations: citations.append(n)
assert citations==list(range(1,17)),citations
refs='\n'.join(texts[refs_start:])
assert list(map(int,re.findall(r'\[(\d+)\]',refs)))==list(range(1,17))
assert 'Erişim tarihi' not in '\n'.join(texts)
assert '¹' not in '\n'.join(texts)
assert len(doc.tables)==6
assert len(doc.inline_shapes)==7, 'Official logo plus six report figures'
for term in ('Denetimli Ve Denetimsiz Öğrenme','Ridge Regresyonu','Histogram Tabanlı Gradyan Artırma','K-means İle İstatistiksel Profil Çıkarımı','Gauss Karışım Modeli'):
    assert term in texts[1]
for section in doc.sections:
    for attr,expected in [('page_width',21),('page_height',29.7),('left_margin',3.5),('right_margin',2.5),('top_margin',3),('bottom_margin',3)]:
        assert abs(getattr(section,attr).cm-expected)<.01,(attr,getattr(section,attr).cm)
assert doc.styles['Normal'].font.size.pt==12
assert doc.styles['Normal'].font.name=='Times New Roman'
assert doc.styles['Normal'].paragraph_format.line_spacing==1
assert doc.styles['Normal'].paragraph_format.space_after.pt==18
for error in ('Error!','Hata!','Reference source not found','Bookmark not defined','İçindekiler tablosu girdisi bulunamadı'):
    assert error not in '\n'.join(texts),error
for term in ('25.558','26.160','4.335','1,983','1,794','49.986','65 Python','23 web'):
    assert term in '\n'.join(texts),term
evidence={
    'report_date':'2026-10-27','experiment_evidence_date':'2026-10-24',
    'author':'Alper Güner','student_number':'21052020','advisor':'Prof. Dr. Nazmiye Yahnioğlu',
    'pages':len(texts),'references':16,'tables':6,'figures':6,
    'guide_sha256':hashlib.sha256(Path('C:/Users/Lenovo/Desktop/DD-050-Matematik Mühendisliği bitirme Çalışması ve Matematik Mühendisliğinde Tasarım Uygulaması Hazırlama Esasları.doc').read_bytes()).hexdigest(),
    'toc_figure_and_table_page_numbers_verified':True,'citations_in_first_appearance_order':True,
    'all_final_page_images_visually_reviewed':'--visual-reviewed' in __import__('sys').argv,
    'reference_access_dates_removed':True,'superscript_footnote_ones_removed':True,
    'logo':'Official YTU Turkish emblem; source in reports/assets/figure_provenance.json',
    'format':'A4; Times New Roman 12; single spacing; paragraph gap 18pt; margins L3.5 R2.5 T3 B3 cm',
    'roman_front_matter_start':'ii','main_text_start':1,
    'field_update_and_pdf_renderer':'Microsoft Word native API; packaged LibreOffice renderer unavailable',
    'scope':'First interim report adapted from DD-050; not final bound thesis. No inner cover, copyright leaf or biography is claimed.',
    'previous_advisor_format_email':'Not supplied; shared announcement and DD-050 used.',
    'submission':'Local PDF prepared; not uploaded to university portal.',
    'deadline_discrepancy':'Email specifies 26–31 October 2026 but 30.10.2016 in deadline line; no binding deadline inferred in report.',
    'files':{str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in (base.with_suffix('.docx'),base.with_suffix('.pdf'))},
}
(ROOT/'reports/week5_submission_validation.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'verified':True,'pages':len(texts),'references':16,'tables':6,'figures':6},ensure_ascii=False))
