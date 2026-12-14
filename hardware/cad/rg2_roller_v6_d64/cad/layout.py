from pathlib import Path
import numpy as np
import json,hashlib
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.font_manager import FontProperties
from matplotlib.colors import to_rgb
def f(size):
    return FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',size=size)
d=json.loads(Path('manifest.json').read_text())
fig,axes=plt.subplots(2,1,figsize=(9,11),dpi=148,gridspec_kw={"height_ratios":[85,152]})
fig.subplots_adjust(top=.878,bottom=.06,left=.045,right=.955,hspace=.26)
ink='#102f47'
fig.text(.05,.953,'C-1    /    RG2    +    V6    ·    Ø64     /     2판 배치',fontproperties=f(18),color=ink)
fig.text(.05,.916,'위에서 본 출력용 STL  ·  부품 식별용 색상  ·  추천 소재 검정 PLA+',fontproperties=f(11),color='#446277')
for i,(ax,entry) in enumerate(zip(axes,d.values())):
    src=Path(entry['file'])
    assert hashlib.sha256(src.read_bytes()).hexdigest()==entry['sha256']
    print(src,entry['dimensions'])
    a=np.fromfile(src,dtype=[('n','<f4',3),('p','<f4',(3,3)),('a','<u2')],offset=84)['p'].astype(float)
    a=a[a[:,:,2].mean(1).argsort()]
    n=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0])
    good=n[:,2]>0
    a,n=a[good],n[good]
    n=n/np.linalg.norm(n,axis=1)[:,None]
    x,y,z=a.mean(1).T
    pal=np.array([to_rgb(v) for v in ['#7a9cb6','#12858a','#f58538','#e0ac36','#45617a']])
    color=pal[np.where((y>0)&(x>-6),0,2) if i else np.where(y>-8,1,np.where(x<20,3,4))]
    shade=.6+.21*(n@[-.3,.45,.8])+.29*z/z.max()
    ax.set(xlim=(-85,85),ylim=((-76,76) if i else (-40,45)),aspect='equal')
    ax.set_facecolor('#f2f6f8')
    ax.set_xticks([]);ax.set_yticks([])
    for spine in ax.spines.values():spine.set_visible(False)
    for x0 in range(-70,71,10):ax.axvline(x0,color='#e3ebef',lw=.6,zorder=-1)
    for y0 in range(-70,71,10):ax.axhline(y0,color='#e3ebef',lw=.6,zorder=-1)
    ax.add_collection(PolyCollection(a[:,:,:2],facecolors=np.clip(color*shade[:,None],0,1),edgecolors='none',antialiased=False))
    ax.set_title(['01     본체·쐐기 3개·핀     /     70%   벽 4줄','02     롤러 3개·적재대     /     15%   벽 3줄'][i],fontproperties=f(13),loc='left',color=ink,pad=10)
    ax.set_title(['110.63 × 66.62 mm','150 × 140 mm'][i],fontproperties=f(11),loc='right',color='#49677b',pad=10)
    if i:
        for x0,y0,d0 in [(-43,-38,'Ø6.3'),(33,-38,'Ø6.4'),(-43,38,'Ø6.5')]:
            ax.text(x0,y0,d0,ha='center',va='center',fontproperties=f(10),color=ink,bbox=dict(fc='white',ec='none',boxstyle='round,pad=.24'))
    else:
        for x0,s0 in [(-44,'S'),(-18,'M'),(8,'L'),(44,'D 핀')]:
            ax.text(x0,-14,s0,ha='center',va='center',fontproperties=f(10),color=ink)
fig.text(.05,.025,'롤러 외경 64 mm  ·  폭 24 mm  ·  원 안의 수치는 축 구멍 지름  ·  서포트와 브림 제외',fontproperties=f(10),color='#49677b')
fig.savefig('images/layout.png')
print('PASS 2 verified STL projections')


