"""V6 Ø64. Measure the assembled STL section, x close to zero, in mm."""
from datetime import datetime
from pathlib import Path
import sys
import traceback

base = Path(__file__).resolve().parents[1]


def draw():
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt
    from matplotlib.font_manager import FontProperties
    from shapely.geometry import LineString
    from shapely.ops import polygonize
    font = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    ink = '#122e44'
    fig,ax = plt.subplots(figsize=(8.4,11.8),dpi=145)
    fig.subplots_adjust(0,0,1,1)
    ax.set(xlim=(-38,60),ylim=(-10,127),aspect='equal')
    ax.axis('off')

    def label(x,z,s,sz=12,col=ink,ha='center',**kw):
        ax.text(x,z,s,ha=ha,va='center',color=col,fontproperties=FontProperties(fname=font,size=sz),**kw)

    def shape(k,c):
        dtype = [('n','<f4',3),('p','<f4',(3,3)),('a','<u2')]
        a = np.fromfile(base/'cad'/(k+'.stl'),dtype=dtype,offset=84)['p'].astype(float)
        lines = []
        x = .00001
        for t in a[(a[:,:,0].min(1)<x)&(a[:,:,0].max(1)>=x)]:
            pts = []
            for p,q in zip(t,np.roll(t,1,axis=0)):
                if (p[0]<x)!=(q[0]<x):
                    pts.append(tuple(np.round((p+(q-p)*((x-p[0])/(q[0]-p[0])))[1:],5)))
            if len(set(pts))==2:
                lines.append(LineString(pts))
        out = list(polygonize(lines))
        print(k,len(out),[p.bounds for p in out])
        assert len(out)
        for p in out:
            ax.fill(*p.exterior.xy,color=c,lw=.3)
        return out

    def dim(parts,w,z,name,highlight=False):
        cut = LineString([(-40,z),(40,z)])
        spans = [p.intersection(cut).bounds for p in parts if p.intersects(cut)]
        left,right = min(s[0] for s in spans),max(s[2] for s in spans)
        print(name,'z',z,'limits',left,right,'width',right-left)
        assert abs(right-w/2)<.001 and abs(left+w/2)<.001
        c = '#ab3b11' if highlight else ink
        ax.annotate('',xy=(right,z),xytext=(left,z),arrowprops=dict(arrowstyle='<->',color=c,shrinkA=0,shrinkB=0,lw=1.4))
        ax.plot([right+.25,25],[z,z],color=c,lw=.85)
        label(27,z+2,name,11,c,ha='left')
        label(27,z-2,'%g mm'%w,13,c,ha='left')

    label(-34,122,'C-1    /    RG2    ·    V6    /    Ø64 × 24 mm',12,'#17736b',ha='left')
    label(-34,116,'롤러 중심을 지나는 단면',19,ha='left')
    fork = shape('fork','#98c8c6')
    wheel = shape('roller63','#ffa45a')
    pin = shape('pin','#72869f')
    shape('clip','#f9d662')
    for parts,z0,z1 in [(fork,25.5,109),(wheel,0,64),(pin,29,35)]:
        assert abs(min(p.bounds[1] for p in parts)-z0)<.001
        assert abs(max(p.bounds[3] for p in parts)-z1)<.001
    dim(fork,19.6,92,'RG2 파지면 간격')
    dim(fork,37.6,51,'포크 외폭')
    dim(wheel,24,2,'롤러 폭',True)  # Rim. The recessed web measures 21.2 at Z5.
    ax.annotate('',xy=(-29,109),xytext=(-29,0),arrowprops=dict(arrowstyle='<->',color=ink,shrinkA=0,shrinkB=0,lw=1.35))
    for z in [0,109]:
        ax.plot([-31,-12],[z,z],color=ink,lw=.8)
    label(-33,54.5,'전체 높이 109 mm',12,rotation=90)
    ax.plot([-23,25],[32,32],color=ink,ls='-.',lw=.95)
    label(27,32,'축 높이 32 mm',11,ha='left')
    ax.plot([18.15,25],[25.5,25.5],color=ink,lw=.8)
    label(27,25.5,'포크 하단 25.5 mm',11,ha='left')
    label(-34,-5,'단위 mm     /     X축에 수직인 단면     ·     롤러 최하점 기준 높이',10,'#53717a',ha='left')
    fig.savefig(base/'images/10_width.png')
    plt.close(fig)


if __name__=='__main__':
    with (base/'logs/width.log').open('a',encoding='utf-8') as log:
        sys.stdout = sys.stderr = log
        print('START',datetime.now().astimezone().isoformat(),sys.orig_argv,flush=True)
        try:
            draw()
            print('PASS V6 Ø64 section and STL widths/heights.')
        except Exception:
            traceback.print_exc()
            print('FAIL')
            raise SystemExit(1)
        finally:
            print('END',datetime.now().astimezone().isoformat())
