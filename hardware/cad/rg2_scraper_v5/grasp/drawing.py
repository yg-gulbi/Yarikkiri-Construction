"""Plot the exported handle slice and project RG2 contact pads in true scale."""
from pathlib import Path
import sys,csv
import numpy as np
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as p, font_manager as fm, lines
from shapely import affinity
from shapely.geometry import box
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from prepare_print import section
from verify_geometry import project_floor,read_stl
with open('grasp/logs/summary.csv') as f:
    results={r['scenario']:r for r in csv.DictReader(f)}
assert results['nominal']['pass_count_of_402']=='402' and float(results['x-0.25']['max_outside_at_seat_mm2'])==0
m=read_stl(Path('out/rg2_scraper_v5.stl'))
jaw=read_stl(Path('../../ws_dsr/src/onrobot-ros2/onrobot_rg_description/meshes/rg2/visual/inner_finger.stl'))*1000
pad=project_floor(jaw,jaw[:,:,1].max())
part=section(m,50.28)
lo,_,hi,_=pad.bounds
rubber=box(lo,9.8,hi,11.3)
fig=p.figure(figsize=(14.4,7.6),dpi=122,facecolor='white')
navy='#102E43';gray='#476476';teal='#00796F';aqua='#B9DDDA';orange='#BF4018';slate='#375366';grid='#CCDDE2'
def label(x,y,s,sz=13,c=navy,b=True,ha='left',ax=None):
    font=fm.FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-'+('Bold' if b else 'Regular')+'.ttc')
    (ax or fig).text(x,y,s,va='center',ha=ha,color=c,fontsize=sz,fontproperties=font,zorder=9)
def line(x,y,x2,y2):
    fig.add_artist(lines.Line2D([x,x2],[y,y2],lw=1.1,color=grid))
def axes(rect,x1,x2,y1,y2):
    a=fig.add_axes(rect); a.axis('off'); a.set_aspect('equal')
    a.set_xlim(x1,x2); a.set_ylim(y1,y2)
    return a
def fill(a,g,col,ec=None):
    a.fill(*g.exterior.xy,color=col,ec=ec or col,lw=1.2)
label(.037,.927,'RG2가 V5 손잡이를 잡을 때',24)
label(.963,.926,'출력 STL 단면   /   날끝 위 50.28 mm',13,gray,False,'right')
line(.037,.865,.963,.865)
label(.037,.8,'01   V5의 파지 위치',15)
label(.385,.8,'02   V4.1   0.25 mm 이동',15,orange)
label(.704,.8,'03   V5   0.25 mm 이동',15,teal)
a=axes([.024,.30,.331,.448],-17,17,-13.2,13.2)
fill(a,part,aqua,teal)
for side in [1,-1]:
    fill(a,affinity.scale(rubber,xfact=side,yfact=side,origin=(0,0)),slate)
    label(0,side*10.55,'RG2',9,'white',True,'center',a)
label(0,3.4,'손잡이',13,navy,True,'center',a)
a.annotate('',xy=(0,9.8),xytext=(0,-9.8),arrowprops=dict(arrowstyle='<->',lw=1.3,color=teal))
for t in a.texts[:3]: t.set_bbox(dict(facecolor=aqua if t==a.texts[2] else slate,edgecolor='none',pad=.5))
label(4.1,-.3,'19.6 mm',12,teal,True,'center',a)
a.add_patch(p.Rectangle((-12.35,9.1),2.3,3.05,edgecolor=orange,facecolor='none',lw=1.8,zorder=10))
for l,old in [(.376,True),(.686,False)]:
    dx=-.25
    part=section(read_stl(Path('../rg2_scraper_v4_1/out/rg2_scraper_v4_1.stl')) if old else m,50.28)
    a=axes([l,.33,.283,.382],-12.05,-9.45,9.38,11.58)
    fill(a,part,aqua,teal)
    g=affinity.translate(rubber,xoff=dx)
    fill(a,g,slate)
    label(-11.61,10.28,'걸림턱',12,teal,True,'center',a)
    label(-10.02,10.24,'패드',12,'white',True,'center',a)
    label(-10.64,9.57,'홈 바닥',11,teal,True,'center',a)
    if old:
        fill(a,part.intersection(g).buffer(0),orange)
        a.annotate('',xy=(-10.72,10.70),xytext=(-11.21,11.39),arrowprops=dict(arrowstyle='->',lw=1.65,color=orange))
    else:
        a.annotate('',xy=(-10.92,10.78),xytext=(-11.21,11.39),arrowprops=dict(arrowstyle='->',lw=1.65,color=teal))
    print('X shift',dx,'clearance at the straight side',lo+dx+(10.7 if old else 11.1))
for x,t,d,c in [(.037,'양쪽 패드 면 전체가 홈 안에 위치','한쪽 면적 약 556 mm²',navy),(.385,'걸림턱과 0.046 mm 겹침','홈 폭 21.4 mm   ·   턱 뿌리 3.3 mm',orange),(.704,'측면 간격 0.354 mm 확보','홈 폭 22.2 mm   ·   턱 뿌리 3.9 mm',teal)]:
    label(x,.243,t,13,c)
    label(x,.186,d,11.5,gray,False)
line(.037,.126,.963,.126)
label(.037,.067,'위에서 본 단면   ·   짙은 남색은 고무 패드   ·   오른쪽 두 그림은 왼쪽 표시 구간의 확대도   ·   실제 파지력과 출력 오차는 미반영',11,gray,False)
fig.savefig('grasp/rg2-contact.png')
print('grasp/rg2-contact.png saved')
