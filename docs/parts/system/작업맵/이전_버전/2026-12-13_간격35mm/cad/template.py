"""C-1 거치대 실물 배치용 종이 형판. 단위 mm, 종이 좌상 기준이 아닌 좌하 기준."""
from pathlib import Path
import sys, json, logging
ROOT = Path(__file__).resolve().parents[1]
logging.basicConfig(filename=ROOT/'logs/template.log', format='%(asctime)s %(levelname)s %(message)s',level=logging.INFO)
log = logging.getLogger()
log.info('START A4 portrait, 100%, origin (25,28) mm, source=C1_docks.json')
sys.path.append(str(Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages'))
def run():
    from fontTools.pens.reportLabPen import ReportLabPen
    from fontTools.ttLib import TTFont
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.units import mm
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from pypdf import PdfReader
    data=json.loads((ROOT/'C1_docks.json').read_text())
    d=data['tool_docks']
    x0,y0=data['reference_points_xy_mm']['near_right']
    assert (x0,y0)==(330,-175)
    dest=ROOT/'tmp/pdfs/template.pdf'
    dest.parent.mkdir(exist_ok=True,parents=True)
    c=Canvas(str(dest),pagesize=A4)
    c.setTitle('C-1 거치대 실물 배치도')
    c.scale(mm,mm)
    ink,grey,light='#172d3c','#496273','#97a9b2'
    fonts={}
    for w in ('Regular','Bold'):
        f=TTFont('/usr/share/fonts/opentype/noto/NotoSansCJK-'+w+'.ttc',fontNumber=1)
        fonts[w]=f.getGlyphSet(),f.getBestCmap(),f['head'].unitsPerEm
    def text(x,y,s,pt=10,color=ink,b=False,center=False,angle=0):
        gs,cm,upm=fonts['Bold' if b else 'Regular']
        scale=pt/mm/upm
        glyphs=[gs[cm[ord(a)]] for a in s]
        width=sum(g.width for g in glyphs)
        left=x-(width*scale/2 if center else 0)
        if not angle: assert left>4 and left+width*scale<206, (s,left,width*scale)
        c.saveState()
        c.translate(x,y)
        c.rotate(angle)
        c.scale(scale,scale)
        if center: c.translate(-width/2,0)
        c.setFillColor(HexColor(color))
        for g in glyphs:
            p=c.beginPath()
            p.closePath=p.close
            g.draw(ReportLabPen(gs,p))
            c.drawPath(p,fill=1,stroke=0,fillMode=1)
            c.translate(g.width,0)
        c.restoreState()
    def line(x,y,a,b,col=grey,width=.23,dash=False):
        c.setStrokeColor(HexColor(col)); c.setLineWidth(width)
        c.setDash([2,1.3] if dash else [])
        c.line(x,y,a,b); c.setDash([])
    def cross(x,y,s,col):
        line(x-s,y,x+s,y,col,.22); line(x,y-s,x,y+s,col,.22)
    def pos(pair):
        return 25+y0-pair[1],28+pair[0]-x0
    text(25,281,'C–1  /  03',11,grey,True)
    text(25,267,'거치대 실물 배치도',21,ink,True)
    text(25,257,'A4 세로   /   실제 크기 100%   /   용지에 맞춤 해제',10,grey)
    text(167,278,'50 mm 검척선',10,ink,True,True)
    line(142,272,192,272,ink,.35)
    for i in range(11):
        line(142+5*i,272,142+5*i,272+(3 if i%5==0 else 1.5),ink,.27)
    text(167,265,'인쇄 후 자로 확인하세요.',9,grey,False,True)
    line(15,251,195,251,ink,.4)
    text(16,143,'레고판 오른쪽 변에 맞춰 재단   /   Y −175',10,grey,True,True,90)
    text(25,18,'하단 재단선   /   X 330',10,grey,True)
    text(92,18,'로봇에서 가까운 쪽',10,grey)
    for key,col,tint,name in [('scraper','#aa420f','#fdf4ec','스크래퍼'),('roller','#006e65','#eaf7f4','롤러')]:
        obj=d[key]; a,b=obj['center_xy_mm']; x,y=pos((a,b))
        h,w,_=obj['size_xyz_mm']; r=obj['corner_radius_mm']
        log.info('%s BASE=(%s,%s) paper=(%s,%s) size=%sx%s R%s holes=%s',key,a,b,x,y,w,h,r,obj['mount_holes'])
        assert x-w/2==25 and (x,y,w,h,r) in [(72,203,94,56,8),(53,103,56,74,6)]
        c.setFillColor(HexColor(tint)); c.setStrokeColor(HexColor(col)); c.setLineWidth(.42)
        c.roundRect(x-w/2,y-h/2,w,h,r,fill=1,stroke=1)
        for hole in obj['mount_holes']:
            u,v=pos(hole['center_xy_mm']); rad=hole['through_diameter_mm']/2
            assert (abs(u-x),abs(v-y),rad)==(22,31,2.25)
            c.setLineWidth(.28); c.setFillColor(HexColor('#ffffff')); c.circle(u,v,rad,fill=1)
            cross(u,v,1.2,col)
        line(25,y,125,y,col,.16,True)
        for start,end in ((-h/2,-16),(-8,8),(17,h/2+6)):
            line(x,y+start,x,y+end,col,.16,True)
        cross(x,y,6,col)
        c.setLineWidth(.28); c.circle(x,y,2)
        ty=y+h/2+6
        line(25,ty,x,ty,col,.24)
        for i in (25,x): line(i-.9,ty-1,i+.9,ty+1,col,.25)
        text((25+x)/2,ty+2.2,str(int(x-25))+' mm',9,col,True,True)
        text(x,y+10,name,13,col,True,True)
        text(x,y-13,f'X {h} × Y {w} mm',10,col,False,True)
        text(130,y+11,name+' 중심',13,col,True)
        text(130,y+2,f'X {a}    Y −{-b}',12,ink,True)
        text(130,y-7,f'아래에서 {int(y-28)} mm 위',10,grey)
        text(130,y-14,f'왼쪽에서 {int(x-25)} mm 오른쪽',10,grey)
        text(130,y-24,'체결 구멍  Ø4.5 mm  ×  4개' if key=='roller' else '모서리 반지름  8 mm',9,col,True)
    assert len(d['roller']['mount_holes'])==4 and d['gap_x_mm']==35
    line(72,140,106,140,light,.2)
    line(104,140,104,175,grey,.23)
    for k in (140,175): line(103,k-1,105,k+1,grey,.27)
    text(108,156,'35 mm',9,grey,True)
    line(25,23,25,246,ink,.3,True); line(19,28,195,28,ink,.3,True)
    cross(25,28,3,ink)
    text(30,51,'배치 기준',11,ink,True)
    text(30,42,'왼쪽과 아래 점선을 자르고 두 선이 만나는 점을 레고판의 오른쪽 아래 모서리에 맞추세요.',10,grey)
    text(30,35,'각 받침의 바깥선을 그림에 맞추고 두 받침 사이의 간격이 35 mm인지 확인하세요.',10,grey)
    text(158,18,'축척 1 : 1    /    mm',9,grey)
    c.showPage(); c.save()
    reader=PdfReader(str(dest)); page=reader.pages[0]
    assert len(reader.pages)==1 and all(abs(float(v)-t)<.001 for v,t in zip((page.mediabox.width,page.mediabox.height),A4))
    assert not page.get('/Resources').get('/XObject')
    assert b'2.834646 0 0 2.834646' in page.get_contents().get_data()
    log.info('PASS A4, 1 page, vector artwork, 1:1, 4 holes, two docks, origin and bounds; %s bytes',dest.stat().st_size)
try:
    run()
except Exception:
    log.exception('END FAIL')
    raise
log.info('END OK')
