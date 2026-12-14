"""C-1 worktop. Drawing coordinates are (-BASE Y, BASE X), in mm."""
from pathlib import Path
import json, sys
import numpy as np
from shapely.geometry import box, MultiPoint

out = Path(__file__).resolve().parent
cad = out.parent
root = cad.parent
sys.path.insert(0, str(cad/'rg2_scraper_v5'))
from verify_geometry import read_stl

source = root/'작업맵_CAD/AI_절대좌표.json'
data = json.loads(source.read_text())
team = json.loads((root/'C_1_project/ws_cobot_pjt/docs/parts/system/작업맵'/source.name).read_text())
if 'tool_docks' in team:
    assert team.pop('tool_docks') == json.loads((out/'C1_docks.json').read_text())['tool_docks']
assert team == data
print('BASE X forward, Y left. Nominal mm. CAD footprints only. No physical calibration.')
roller = cad/'rg2_roller_v6_d64/cad'
scraper = cad/'rg2_scraper_v5/out/rg2_scraper_v5.stl'
def mesh(file):
    return read_stl(file).reshape(-1,3)

def bounds(shape):
    b = shape['bounds_mm']
    return b['x_min'], b['y_min'], b['x_max'], b['y_max']
board = box(*bounds(data['board']))
rack = box(*bounds(data['storage_rack']))
edge = board.bounds[1]
assert edge == -175
center, footprint = [], []
for x, file, expected in [(405,roller/'stand.stl',[74,56,42]),(505,cad/'rg2_scraper_stand_v1/cad/rg2_scraper_stand_v1.stl',[56,94,35])]:
    v = mesh(file)
    assert np.allclose(np.ptp(v,axis=0), expected) and np.isclose(v[:,2].min(),0)
    y = edge - expected[1]/2
    center.append((x,y))
    p = MultiPoint(np.unique(v[:,:2],axis=0)+[x,y]).convex_hull
    footprint.append(p)
    print(file.name, 'center', (x,y), 'bounds', p.bounds, 'board intersection area', p.intersection(board).area,'straight contact length',p.intersection(board).length)
    assert p.touches(board) and p.disjoint(rack)
R,S = center
sep = footprint[0].distance(footprint[1])
assert abs(sep-35) < .001
print('Edge-to-edge X gap',sep,'table strip required',edge-min(p.bounds[1] for p in footprint))
print('New scraper layout vs previously logged blade TCP ΔXY',np.array(S)-[504.96,-226.99])
tools = [np.vstack([mesh(roller/(n+'.stl')) for n in ['fork','roller64','pin','clip']]),mesh(scraper)]
for (x,y),obj,dz in zip(center,tools,[8,7.5]):
    print('Docked tool global min/max',obj.min(axis=0)+[x,y,dz],obj.max(axis=0)+[x,y,dz])
    assert y+obj[:,1].max() < edge

# Joints turn about local X, with zero X translation. Reflection does not change the X bound.
rg2 = root/'ws_dsr/src/onrobot-ros2/onrobot_rg_description/meshes/rg2/visual'
meshes = {name: mesh(rg2/(name+'.stl'))*1000 for name in ['inner_finger','outer_knuckle','inner_knuckle','base_link']}
hx = max(abs(m[:,0]).max() for m in meshes.values())
print('RG2 max abs X',hx,'with both tool axes parallel to BASE Y and vertical grip')
for i, (x,y) in enumerate(center):
    half = max(hx,abs(tools[i][:,0]).max())
    gap = abs(x-center[1-i][0])-half-np.ptp(footprint[1-i].bounds[::2])/2
    print('Vertical pick, X gap to other occupied dock incl foot >=',gap)
    assert gap > 0
fy = 16+np.ptp(meshes['inner_finger'][:,1])
for (x,y), tip in zip(center,[83,42.5]):
    print('32 opening, upright fingers at',x,'half span',fy,'projected overlap past board edge',max(0,y+fy-edge),'min vertical clearance vs assumed wall top 31.2',tip-31.2)
    assert tip > 31.2
print('Scraper at Y -121.5 to parked roller body lateral gap',-121.5-37.5-(R[1]+18.8))
print('Near end-wall X gap using full radius at X405',405-32-bounds(data['wall_regions'][6])[2])
print('Layout PASS. Upright only. Table edge, actual mount, TCP, arm, cable and motion untested.')

from matplotlib import use, rcParams
use('Agg')
from matplotlib import pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon
from matplotlib.font_manager import FontProperties

ink, muted, light = '#172f42','#50697b','#cddee4'
teal, orange = '#006e65','#aa420f'
font = {k:FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-'+k+'.ttc') for k in ['Regular','Bold']}
def sheet():
    fig = plt.figure(figsize=(297/25.4,210/25.4))
    return fig,fig.add_axes([0,0,1,1],xlim=(0,1400),ylim=(990,0))
fig,ax=sheet()
ax.axis('off')
def txt(x,y,s,n=17,c=ink,b=False,a='left',r=0):
    ax.text(x,y,s,ha=a,va='center',fontsize=n*.60,color=c,fontproperties=font['Bold' if b else 'Regular'],rotation=r,zorder=6)
def line(x,y,u,v,c=muted,w=1.1,style='-'):
    ax.plot([x,u],[y,v],lw=w,c=c,ls=style,zorder=3,solid_capstyle='butt')
def rect(x,y,w,h,c,e='none',lw=.9):
    ax.add_patch(Rectangle((x,y),w,h,facecolor=c,edgecolor=e,lw=lw))
def cross(x,y,c):
    ax.add_patch(Circle((x,y),5.4,color='white',ec=c,lw=1.25,zorder=4))
    ax.plot(x,y,'+',color=c,ms=12,mew=1.25,zorder=5)
def pmap(x,y):
    return 299-y*1.04, 166+(715-x)*1.04
def zoom(x,y):
    return 921-(y+175)*2, 631-(x-330)*2
def poly(P,pts,fc,ec='none',lw=1):
    ax.add_patch(Polygon([P(*pt) for pt in pts],closed=True,fc=fc,ec=ec,lw=lw))
def one(P,shape,fc,ec='none'):
    poly(P,shape['closed_polygon_xy_mm'],fc,ec)
def dock(P,i):
    x,y=center[i]
    c,pale = [(teal,'#cbf3e9'),(orange,'#ffe2c7')][i]
    poly(P,footprint[i].exterior.coords,pale,c,1.4)
    def local(hx,hy,fill,stroke=c,off=0):
        poly(P,[(x+sx*hx,y+off+sy*hy) for sx,sy in [(-1,-1),(-1,1),(1,1),(1,-1)]],fill,stroke)
    if not i:
        for sign in [-1,1]:
            local(15.8,5.5,'#84ccba',off=19*sign)
            for side in [-1,1]:
                ax.add_patch(Circle(P(x+31*sign,y+22*side),4.5 if P==zoom else 2.34,fc='white',ec=c,lw=.8))
        local(32,12,'#6fbcae')
        local(9,18.8,'#b1e0d7')
    else:
        for sign in [-1,1]:
            local(9,4,'#eca071',off=40*sign)
            local(18,7,'#ffd4af',off=13*sign)
        local(4.8,37.5,'#e28f51')
    local(15,11.8,c)
    cross(*P(x,y),c)

txt(50,48,'작업판 오른쪽 공구 적재대 배치',32,ink,True)
txt(1350,48,'C–1     /     M0609  ·  RG2      /      BASE XY     mm',17,muted,True,'right')
line(50,90,1350,90,ink,1.5)
line(654,119,654,755,light)
txt(50,127,'01    로봇에서 바라본 배치',21,ink,True)
txt(698,127,'02    오른쪽 변 확대',21,ink,True)
txt(1350,127,'두 받침 모두 판과 간격 0 mm',17,muted,False,'right')
one(pmap,data['board'],'#f0f4f5',muted)
one(pmap,data['road'],'#dee6eb')
poly(pmap,box(362.083,-158.958,666.875,-78.75).exterior.coords,'#f4e7c9')
for wall in data['wall_regions']:
    one(pmap,wall,'#647b8b')
for x,y in data['stud_centers_xy_mm'].values():
    if not -62.71<y<97.71:
        ax.add_patch(Circle(pmap(x,y),1.42,fc='#172f4228'))
line(*pmap(715,17.5),*pmap(330,17.5),'white',2,(0,(7,6)))
txt(281,353,'도  로',18,muted,True,'center')
txt(422,350,'자갈 인도',17,'#79551d',True,'center',90)
one(pmap,data['storage_rack'],'#e3edf9','#4d7296')
for slot in data['storage_rack']['stl_jig']['slots']:
    poly(pmap,slot['block_outline_xy_mm'],'#fff','#7995b1')
    txt(*pmap(*slot['center_xy_mm']),slot['id'],14,'#345579',True,'center')
txt(194,733,'블록 적재대 유지',17,'#365e83',True,'center')
for i in [0,1]:
    dock(pmap,i)
    dock(zoom,i)
txt(529,321,'스크래퍼',18,orange,True,'center')
txt(534,552,'Ø64 롤러',18,teal,True,'center')
ax.annotate('',xy=(451,601),xytext=(451,712),arrowprops=dict(arrowstyle='-|>',color=ink,lw=1.8))
ax.annotate('',xy=(353,699),xytext=(451,699),arrowprops=dict(arrowstyle='-|>',color=ink,lw=1.8))
txt(467,615,'+X  전방',16,ink,True)
txt(350,677,'+Y  왼쪽',16,ink,True)
txt(451,733,'로봇 쪽',17,muted,True,'center')

# Detail has a common datum at the near-right corner.
rect(707,168,214,463,'#f9f2df')
rect(889,168,32,463,'#768b99')
rect(707,567,214,64,'#768b99')
line(921,157,921,658,ink,1.3)
txt(921,690,'Y −175',17,ink,True,'center')
txt(789,601,'끝벽',16,'white',True,'center')
for x0,z,n in [(743,281,'175'),(831,481,'75')]:
    line(x0,z,921,z,muted,1,(0,(3,3)))
    line(x0,z,x0,631,ink,1)
    for v in [z,631]:
        line(x0-7,v,x0+7,v,ink)
    txt(x0+12,(z+567)/2,n,18,ink,True)
line(706,631,1128,631,ink,1.1)
cross(921,631,ink)
txt(945,655,'기준 모서리  (330, −175)',17,ink,True)
for z,n,c,name,values,wh,contact in [(281,1109,orange,'스크래퍼 V5','(505, −222)','56 × 94','40'),(481,1033,teal,'롤러 Ø64','(405, −203)','74 × 56','62')]:
    line(n+4,z,1140,z,c,1.3)
    txt(1153,z-41,name,20,c,True)
    txt(1153,z-9,values,21,ink,True)
    txt(1153,z+24,'받침   X '+wh.replace(' × ',' × Y '),16,muted)
    txt(1153,z+50,'직선 접촉   '+contact+' mm',16,muted)
    line(921,z-int(contact),921,z+int(contact),c,3.5)
line(989,337,989,407,ink)
line(979,337,999,337,ink)
line(979,407,999,407,ink)
txt(1002,372,'35 mm',17,ink,True)
txt(698,736,'판 끝에서 오른쪽으로 94 mm 이상의 평평한 상판 필요',18,muted,True)

line(50,769,1350,769,ink)
rect(50,770,1300,36,'#edf3f6')
rows=[['공구','받침 상단','공구 최저점','패드 하단','패드 중심 Z','패드 상단','손잡이 꼭대기'],
      ['Ø64 롤러','42','바퀴  8','83','97.9','112.8','117'],
      ['스크래퍼 V5','35','날끝  7.5','42.5','57.4','72.3','76.5']]
for j,row in enumerate(rows):
    for k,(cx,s) in enumerate(zip([138,312,511,708,898,1085,1260],row)):
        txt(cx,788+37*j,s,17 if not j else 19,[ink,teal,orange][j] if k in [0,4] else ink,not j or k in [0,4],'center')
    line(50,806+37*j,1350,806+37*j,light)
txt(50,904,'높이 기준은 각 받침 밑면 Z 0입니다.  표시된 XY로 수직 접근한 뒤 Y축 양쪽 홈을 대칭으로 잡습니다.  패드 높이는 닫힌 상태 기준입니다.',17,ink,True)
txt(50,936,'스크래퍼 중심 Y는 기존 날끝 기록보다 약 5 mm 왼쪽입니다. 받침 위치, RG2 장착 방향과 공구별 TCP를 실측한 뒤 집기점을 다시 정하세요.',16,muted)
txt(1350,936,'C–1     /     01',16,muted,True,'right')
fig.savefig(out/'C1_docks.png',dpi=160,facecolor='white')
fig.savefig(out/'C1_docks.svg',facecolor='white')
tmp = out/'tmp'/'pdfs'
tmp.mkdir(parents=True,exist_ok=True)
fig.savefig(tmp/'plan.pdf')
print('Plan saved. Generating grip profiles from YZ projections.')
from shapely import polygons,union_all
from verify_geometry import project_floor
fig,ax=sheet()
txt(50,47,'거치 상태와 RG2 파지 기준',32,ink,True)
txt(1350,47,'로봇에서 +X 방향으로 본 모습     /     받침별 밑면 Z 0     mm',17,muted,True,'right')
line(50,88,1350,88,ink,1.5)
line(700,115,700,672,light)
f=meshes['inner_finger'].copy()
f[:,1]=9.8+f[:,1].max()-f[:,1]
f[:,2]=f[:,2].max()-f[:,2]
face=project_floor(f.reshape(-1,3,3),9.8)
print('Pad face XZ relative to tip',face.bounds)
assert abs(face.bounds[3]-29.8)<.01 and abs(face.bounds[1])<.01
def outline(m):
    ts=m.reshape(-1,3,3)[:,:,[1,2]].round(5)
    a,b=(ts[:,1]-ts[:,0]).T,(ts[:,2]-ts[:,0]).T
    u=union_all(polygons(ts[abs(a[0]*b[1]-a[1]*b[0])>1e-9])).simplify(.025)
    return np.array(max(getattr(u,'geoms',[u]),key=lambda g:g.area).exterior.coords)
finger=outline(f)
for i,(x,y) in enumerate(center):
    cx=350+i*700
    c,pale=[(teal,'#b7ebe1'),(orange,'#ffddbd')][i]
    top,seat,low,bottom,mid,high=[(117,42,8,83,97.9,112.8),(76.5,35,7.5,42.5,57.4,72.3)][i]
    label=['Ø64 롤러','스크래퍼 V5'][i]
    assert abs(tools[i][:,2].max()+low-top)<.001
    assert round(bottom+face.bounds[3]/2,1)==mid and round(bottom+face.bounds[3],1)==high
    print(label,'pad center line XY, nominal Z',x,y,mid,'Y planes',y-9.8,y+9.8,'closed Z',bottom,high)
    txt(cx,124,label+'     /     중심  ('+str(x)+',  '+str(int(y)).replace('-','−')+')',22,c,True,'center')
    def yz(y,z): return cx-3.1*y,620-3.1*z
    base=mesh(cad/'rg2_scraper_stand_v1/cad/rg2_scraper_stand_v1.stl' if i else roller/'stand.stl')
    poly(yz,outline(base),'#e3eaf0','#859bab')
    if i:
        poly(yz,outline(tools[1])+[0,low],pale,c)
        ax.add_patch(Polygon([yz(*pt) for pt in outline(base)],fc='none',ec='#688498',lw=.85,ls=(0,(4,3))))
    else:
        for n in ['roller64','fork','pin']:
            poly(yz,outline(mesh(roller/(n+'.stl')))+[0,low],pale if n!='pin' else teal,c)
    for sign in [-1,1]:
        poly(yz,finger*[sign,1]+[0,bottom],'#455f76',ink)
        line(*yz(sign*9.8,bottom),*yz(sign*9.8,high),'#0085d1',2.8)
        ax.annotate('',xy=yz(sign*23,mid),xytext=yz(sign*39,mid),arrowprops=dict(arrowstyle='-|>',color='#0076bb',lw=1.7))
    cross(*yz(0,mid),c)
    def call(z,side,s,offset,start,col=ink):
        end=yz(0,z)[1]
        stem=cx+side*153
        line(cx+side*start,end,stem-19*side,end,col,.8)
        line(stem-19*side,end,stem,end+offset,col,.8)
        txt(stem+side*6,end+offset,s,16.5,col,True,'left' if side>0 else 'right')
    call(top,-1,f'손잡이 상단  {top}',-18,0)
    call(high,1,f'패드 상단  {high}',-8,30)
    call(mid,1,f'패드 중심  {mid}',0,126,c)
    call(bottom,1,f'패드 하단  {bottom}',6,30)
    call(seat,-1,f'받침 상단  {seat}',-12,54 if i else 63)
    call(low,-1,('날끝  ' if i else '바퀴 바닥  ')+str(low),-8,0)
    if not i: call(40,1,'축 중심  40',3,51)
    line(cx-272,620,cx+272,620,ink,1.25)
    txt(cx,648,f'손끝에서 공구 최저점까지  {bottom-low:g} mm',17,c,True,'center')
    txt(cx,158,('접촉면 Y   −212.8  /  −193.2' if not i else '접촉면 Y   −231.8  /  −212.2'),15,muted,False,'center')
    print('Pad check PASS')
line(50,684,1350,684,ink)
for yy,h,t in [
    (721,'1    수직 접근','축과 날을 Y축에 맞춥니다. 표시된 XY 바로 위에서 RG2를 열고 손잡이 양옆으로 내립니다. 개구 32 mm는 검토 예시입니다.'),
    (765,'2    대칭 파지','중심 양쪽 9.8 mm에 있는 홈에 맞춰 Y축으로 닫습니다. 19.6 mm는 공칭 접촉 폭입니다. 손목 고정 시 손끝은 약 1.72 mm 내려옵니다.'),
    (809,'3    인출과 반납','잡힘을 확인한 뒤 수직으로 듭니다. 바퀴 바닥이 Z 42, 날끝이 Z 35를 각각 넘고 경로의 장애물을 벗어난 뒤 옆으로 이동합니다. 반납은 역순입니다.')]:
    txt(50,yy,h,18,ink,True)
    txt(216,yy,t,15.6,ink)
rect(50,842,1300,74,'#edf3f6')
txt(68,864,'개구 32 mm에서 롤러 쪽 손가락이 판 안쪽으로 약 12 mm 들어옵니다. 벽 윗면 Z 31.2를 가정하면 손끝과의 높이 차는 51.8 mm입니다.',16,ink,True)
txt(68,894,'패드 높이는 닫힌 뒤 기준입니다. 로봇 BASE 높이는 각 받침 밑면의 실측 Z를 더해 구합니다. 실제 거치 자세와 TCP를 확인한 후 티칭하세요.',16,ink)
txt(50,941,'높이 변화는 개구 32 → 19.6 mm 조건의 모델값입니다.  반납 시 안착을 확인한 뒤 패드를 열고 다른 공구 위로 지나지 않습니다.',15,muted)
txt(1350,941,'C–1     /     02',16,muted,True,'right')
fig.savefig(out/'C1_grip.png',dpi=160)
fig.savefig(tmp/'grip.pdf')
print('Saved grip sheet.')

