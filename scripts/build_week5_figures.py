"""Draw report diagrams and charts from saved experiment results, without synthetic data."""
from pathlib import Path
import json
from math import atan2, cos, sin, pi
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor, Color
import pypdfium2 as pdfium
from PIL import ImageChops, Image

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports/assets'
OUT.mkdir(exist_ok=True)
M=json.loads((ROOT/'reports/role_value_experiment.json').read_text(encoding='utf-8'))
pdfmetrics.registerFont(TTFont('TimesTR','C:/Windows/Fonts/times.ttf'))
pdfmetrics.registerFont(TTFont('TimesTRBold','C:/Windows/Fonts/timesbd.ttf'))
INK=HexColor('#20242A'); BLUE=HexColor('#294A69'); GRAY=HexColor('#9AA3AB'); PALE=HexColor('#F1F4F6')
W=600

def start(name,h):
    c=canvas.Canvas(str(OUT/(name+'.pdf')),pagesize=(W,h))
    c.setTitle(name); c.setAuthor('Alper Güner')
    return c

def text(c,x,y,t,size=14,bold=False,align='center'):
    c.setFillColor(INK); c.setFont('TimesTRBold' if bold else 'TimesTR',size)
    getattr(c,{'center':'drawCentredString','left':'drawString','right':'drawRightString'}[align])(x,y,t)

def box(c,x,y,w,h,lines):
    c.setStrokeColor(GRAY); c.setFillColor(PALE); c.roundRect(x,y,w,h,5,stroke=1,fill=1)
    for i,t in enumerate(lines): text(c,x+w/2,y+h/2+(len(lines)-1)*8-i*16,t,13,i==0)

def arrow(c,x1,y1,x2,y2):
    c.setStrokeColor(BLUE); c.setLineWidth(1.3); c.line(x1,y1,x2,y2)
    a=atan2(y2-y1,x2-x1)
    for d in (-.5,.5): c.line(x2,y2,x2-7*cos(a+d),y2-7*sin(a+d))

def finish(c,name):
    c.save(); d=pdfium.PdfDocument(str(OUT/(name+'.pdf')))
    d[0].render(scale=2.5).to_pil().save(OUT/(name+'.png'))

c=start('veri_akisi',340)
box(c,15,255,270,60,['Oyuncu istatistikleri','2017/18–2026/27 sezon arşivleri'])
box(c,315,255,270,60,['Tarihli piyasa değerleri','Kaynak kimliği ve fiyat tarihi'])
arrow(c,150,255,260,225); arrow(c,450,255,340,225)
box(c,130,165,340,60,['Temizleme ve kimlik bağlantısı','Sayım, oran, eksik veri ve zaman denetimi'])
arrow(c,300,165,300,135)
box(c,130,75,340,60,['Sürümlenmiş oyuncu profilleri','25.558 lig bazlı oyuncu-sezon profili'])
arrow(c,130,105,85,65); arrow(c,470,105,515,65)
text(c,85,40,'Model deneyleri',14,True); text(c,515,40,'Yerel web arayüzü',14,True)
finish(c,'veri_akisi')

c=start('model_mimarisi',370)
box(c,145,300,310,55,['Karar destek sistemi','Veri, öğrenme ve kısıtlı seçim'])
for x in (100,300,500): arrow(c,300,300,x,260)
box(c,10,160,180,100,['Denetimli öğrenme','Ridge ve HGB','90 günlük değer öngörüsü'])
box(c,210,160,180,100,['Denetimsiz öğrenme','K-means ve GMM','İstatistiksel profil keşfi'])
box(c,410,160,180,100,['Matematiksel optimizasyon','İkili kadro seçimi','Bütçe ve mevki kısıtları'])
for x in (100,300,500): arrow(c,x,160,x,120)
box(c,10,50,180,70,['Tarih ve belirsizlik','Kaynak fiyatından ayrı'])
box(c,210,50,180,70,['Benzer oyuncular','Kalite puanı değildir'])
box(c,410,50,180,70,['Tarihsel ilk 11','2024/25 senaryosu'])
finish(c,'model_mimarisi')

c=start('zaman_ayrimi',305)
items=[('Eğitim','Eki 2018–Tem 2023','32.945'),('Aday seçimi','Eki 2023–Nis 2024','4.319'),('Kalibrasyon','Tem 2024–Tem 2025','8.379'),('Son test','Eki 2025–Nis 2026','4.343')]
for i,(a,b,n) in enumerate(items):
    x=10+150*i; box(c,x,145,130,110,[a,b,n+' gözlem'])
    if i<3: arrow(c,x+130,200,x+148,200)
text(c,300,105,'Karar tarihi: hedef tarihinden 90 gün önce',16,True)
text(c,300,70,'Başlangıç fiyatı ve sezon bilgisi karar anından sonraya taşınmaz.',14)
text(c,300,37,'Kutu genişlikleri süreyi temsil etmez; tarihler hedef gözlem aralıklarıdır.',12)
finish(c,'zaman_ayrimi')

def bars(name,labels,model,reference,maxval,subtitle):
    c=start(name,350); left,right,bottom,top=75,575,65,290
    text(c,15,320,'MAE (milyon EUR)',14,True,'left')
    c.setFillColor(BLUE); c.rect(350,315,13,10,fill=1,stroke=0); text(c,370,315,'Model',13,False,'left')
    c.setFillColor(GRAY); c.rect(435,315,13,10,fill=1,stroke=0); text(c,455,315,'Sabit fiyat',13,False,'left')
    for tick in range(int(maxval*2)+1):
        v=tick/2; y=bottom+v/maxval*(top-bottom)
        c.setStrokeColor(HexColor('#DDE1E5')); c.setLineWidth(.5); c.line(left,y,right,y)
        text(c,left-10,y-4,str(v).replace('.',','),12,False,'right')
    group=(right-left)/len(labels); bw=30
    for i,(lab,a,b) in enumerate(zip(labels,model,reference)):
        center=left+group*(i+.5)
        for j,v in enumerate((a,b)):
            x=center+(-bw-3 if j==0 else 3); height=v/maxval*(top-bottom)
            c.setFillColor(BLUE if j==0 else GRAY); c.rect(x,bottom,bw,height,stroke=0,fill=1)
            text(c,x+bw/2,bottom+height+7,f'{v:.3f}'.replace('.',','),12)
        text(c,center,bottom-22,lab,13)
    text(c,300,16,subtitle,12)
    finish(c,name)

roles=['GK','DF','MF','FW']
bars('mevki_mae',['Kaleci','Defans','Orta saha','Forvet'],
    [M['families'][r]['delta']['evaluation']['mae_eur']/1e6 for r in roles],
    [M['families'][r]['delta']['persistence_evaluation']['mae_eur']/1e6 for r in roles],3,
    'Aynı 4.335 son test örneği; küçük değer daha düşük hatayı gösterir.')
dates=list(M['evaluation_by_date'])
bars('donem_mae',['Ekim 2025','Ocak 2026','Nisan 2026'],
    [M['evaluation_by_date'][r]['model']['mae_eur']/1e6 for r in dates],
    [M['evaluation_by_date'][r]['persistence']['mae_eur']/1e6 for r in dates],4,
    'Dönem örnek sayıları sırasıyla 922, 2.693 ve 720 gözlemdir.')

c=start('deger_sunum_akisi',310)
box(c,160,240,280,55,['Oyuncu değeri gösterimi','Kaydın türü ve tarihi korunur'])
arrow(c,230,240,140,195); arrow(c,370,240,460,195)
box(c,10,120,260,75,['Tarihli kaynak kaydı var','Tutar ve kaynak tarihi gösterilir','Güncellik ayrıca doğrulanmalıdır'])
box(c,330,120,260,75,['Kaynak kaydı yok','Deneysel model değeri gösterilir','Aralık ve düşük bilgi uyarısı eklenir'])
arrow(c,140,120,140,80)
box(c,10,15,260,65,['Model öngörüsü ayrı ayrıntıda','Karar tarihi ve 90 günlük ufuk'])
text(c,460,67,'Tahmin, doğrulanmış kaynak',14)
text(c,460,48,'fiyatı olarak etiketlenmez.',14)
finish(c,'deger_sunum_akisi')

# Rasterize the unchanged official emblem; do not redraw or synthesize the logo.
d=pdfium.PdfDocument(str(OUT/'ytu_turkce_logo.pdf'))
img=d[0].render(scale=4).to_pil().convert('RGB')
bg=Image.new('RGB',img.size,'white'); bbox=ImageChops.difference(img,bg).point(lambda v: 255 if v>25 else 0).getbbox()
if bbox: img=img.crop(bbox)
img.save(OUT/'ytu_turkce_logo.png')
(OUT/'figure_provenance.json').write_text(json.dumps({
    'logo_url':'https://www.yildiz.edu.tr/sites/default/files/2022-01/yildiz-teknik-universitesi-turkce-logo_0.pdf',
    'logo_source_page':'https://www.yildiz.edu.tr/universite/universitemiz/kurumsal-kimlik',
    'chart_data':'reports/role_value_experiment.json','model_id':M['model_id'],
    'diagrams':'Author-created schematics of the implemented system; not measured scatter plots.',
    'figures':['veri_akisi','model_mimarisi','zaman_ayrimi','mevki_mae','donem_mae','deger_sunum_akisi'],
},ensure_ascii=False,indent=2),encoding='utf-8')
print('6 figures and official logo prepared')
