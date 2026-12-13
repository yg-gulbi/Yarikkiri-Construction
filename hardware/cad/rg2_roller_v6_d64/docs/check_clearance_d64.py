"""V6 Ø64 static side and end wall checks in mm, using the assembled STL."""
from datetime import datetime
from pathlib import Path
import json
import sys
import traceback

base = Path(__file__).resolve().parents[1]


def check():
    import numpy as np
    wall_map = base.parents[1]/'작업맵_CAD/AI_절대좌표.json'
    walls = {w['id']: w['bounds_mm'] for w in json.loads(wall_map.read_text())['wall_regions']}
    y0,y1 = walls['W09']['y_max'],walls['W08']['y_min']
    half,centre = (y1-y0)/2,(y1+y0)/2
    print(wall_map, 'W09 / W08:',y0,y1,'centre',centre,'half width',half)
    x0,x1 = walls['W07']['x_max'],walls['W10']['x_min']
    print('W07 / W10:',x0,x1,'upright tool. Height h = wall top Z minus roller bottom Z.')
    for w in ('W07','W10'):
        assert walls[w]['y_min'] <= centre-24 and walls[w]['y_max'] >= centre+24
    dtype = [('n','<f4',3),('p','<f4',(3,3)),('a','<u2')]
    parts = {}
    for k in ('fork','roller63','pin','clip'):
        tri = np.fromfile(base/'cad'/(k+'.stl'),dtype=dtype,offset=84)['p'].astype(float)
        print(k,'bounds',tri.min(axis=(0,1)),tri.max(axis=(0,1)))
        parts[k] = tri
    full = np.concatenate(list(parts.values()))
    roller = parts['roller63']
    fork_z = min(parts[k][:,:,2].min() for k in ('fork','pin','clip'))
    width = np.ptp(roller[:,:,1])
    assert abs(fork_z-25.5)<.001 and abs(width-24)<.001
    assert abs(np.ptp(roller[:,:,2])-64)<.01 and abs(roller[:,:,2].min())<.001
    assert abs(full[:,:,2].max()-109)<.001

    # Linear clipping at each crossing makes the extrema include edge hits.
    def low(tri,dim,limit,target):
        p = tri.reshape(-1,3)
        q = np.roll(tri,-1,axis=1).reshape(-1,3)
        inside = p[:,dim]<=limit
        cut = inside != (q[:,dim]<=limit)
        a,b = p[cut],q[cut]
        z = a[:,target]+(b[:,target]-a[:,target])*(limit-a[:,dim])/(b[:,dim]-a[:,dim])
        return np.min(np.r_[p[inside,target],z],initial=np.inf)

    print('Minimum nonrolling Z',fork_z,'mm. Signed gap negative = lateral overlap.')
    print('2.6 mm is a separate worst-side error assumption, not a measured V6 pose error.')
    heights = (7.71,12.,18.2,21.05,24.,25.49,25.5,26.15,27.,32.,109.)
    gaps = {}
    for side in (-1,1):
        model = full.copy()
        model[:,:,1] *= -side
        assert abs(model[:,:,1].min()+18.8)<.001
        for lane in (24,17):
            hit = low(model,1,lane-half,2)
            print('Y=%+d BASE Y=%.4f, first wall contact at h=%.4f' % (side*lane,centre+side*lane,hit))
            assert (abs(hit-fork_z)<.001 if lane==24 else np.isinf(hit))
        for h in heights:
            reach = -low(model,2,h,1)
            # 0.65 mm fillet on outer bottom corner of both fork arms.
            nominal = 12 if h<25.5 else 18.15+np.sqrt(.65**2-max(26.15-h,0)**2)
            assert abs(reach-nominal)<.001
            for lane in (24,17):
                gap = half-lane-reach
                gaps[side*lane,h] = gap
                print('h=%5.2f Y=%+d reach=%.4f gap=%+.4f ideal=%+.4f with 2.6 toward wall=%+.4f' %
                      (h,side*lane,reach,gap,half-lane-nominal,gap-2.6))
                if h<fork_z:
                    assert gap>2.6 and abs(reach-width/2)<.001
                else:
                    assert (gap<0 if lane==24 else gap>2.6)
    # On a flat plate the rounded edges do not reach the lowest tread plane.
    tread = -low(roller,2,roller[:,:,2].min()+1.e-6,1)
    for d in (17,24):
        print('Y ±%d and centre: outer envelope ±%.4f, side band %.4f, flat tread ±%.4f, flat side band %.4f, flat gap between tracks %.4f.' %
              (d,d+width/2,half-d-width/2,d+tread,half-d-tread,max(0,d-2*tread)))
        assert all(abs(gaps[d,h]-gaps[-d,h])<.001 for h in heights)
    print('X: axis-to-wall distance at first touch. Values below are geometric contact, NOT trajectory limits.')
    # At each nominal lane the cylindrical tread straddles both end walls.
    # Confirm the wheel governs the tool envelope and compare with an ideal arc.
    distances = {}
    for h in heights:
        ideal = np.sqrt(32**2-max(32-h,0)**2)
        d = []
        for side in (-1,1):
            flip = np.array([-side,1,1])
            reach = -low(full*flip,2,h,0)
            assert abs(reach + low(roller*flip,2,h,0))<.001
            assert abs(reach-ideal)<.02
            d.append(reach)
        distances[h] = max(d)
        print('h=%5.2f X- %.4f X+ %.4f ideal %.4f | BASE X at contact W07 %.4f W10 %.4f' %
              (h,*d,ideal,x0+d[0],x1-d[1]))
    print('No within-width height resolution. Tilt, gravel, actual wall pose, gripper and tool error unverified.')
    draw(parts,half,gaps,tread,distances)


def draw(parts,half,gaps,tread,distances):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection
    from matplotlib.font_manager import FontProperties
    from matplotlib.patches import Rectangle
    reg = FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
    bold = FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc')
    ink,gray,red,green = '#143547','#486178','#ab3424','#006554'
    fig,axes = plt.subplots(2,2,figsize=(13.2,10.15),dpi=128)
    fig.subplots_adjust(left=.05,right=.95,bottom=.274,top=.846,wspace=.085,hspace=.31)
    def label(x,y,s,size=11,c=ink,f=reg):
        fig.text(x,y,s,color=c,fontsize=size,fontproperties=f)
    label(.047,.945,'V6    |    Ø64 × 폭 24 mm 롤러와 벽 사이의 간격',18,ink,bold)
    label(.047,.903,'인도 안쪽 폭 %.3f mm    ·    Y는 인도 중심 기준    ·    벽 높이는 롤러 최하점 기준    ·    양쪽 벽의 계산 결과는 대칭입니다.' % (2*half),11,gray)
    colors = {'pin':'#35495b','clip':'#efbf5f','fork':'#176677','roller63':'#ec852f'}
    low,high = 18.2,27.
    for row,d in enumerate((24,17)):
        for col,(side,h) in enumerate(((-1,low),(1,high))):
            lane = side*d
            ax = axes[row,col]
            gap = gaps[lane,h]
            c = red if gap<0 else green
            ax.set_title('벽 높이 %g mm    |    Y ±%d    |    %.3f mm %s' % (h,d,abs(gap),'겹침' if gap<0 else '여유'),
                         color=c,loc='center',fontproperties=bold,fontsize=13,pad=8)
            ax.axhline(0,color='#809aac',lw=.8)
            wallx = -52 if side<0 else half
            wall = Rectangle((wallx,0),52-half,h,facecolor='#98acbd',edgecolor='none')
            ax.add_patch(wall)
            for key,color in colors.items():
                yz = parts[key][:,:,[1,2]].copy()
                yz[:,:,0] += lane
                ax.add_collection(PolyCollection(yz,facecolors=color,edgecolors='none',antialiased=False))
                if gap<0:
                    overlap = PolyCollection(yz,facecolors='#e53838',edgecolors='none',antialiased=False,zorder=3)
                    ax.add_collection(overlap)
                    overlap.set_clip_path(wall)
            ax.plot([side*half]*2,[0,h],color='#334963',lw=1.2,zorder=4)
            ax.text(side*46.3,8,'벽',fontproperties=bold,ha='center',va='center',color='white',fontsize=11)
            ax.text(lane,15,'Ø64',ha='center',color='white',fontproperties=bold,fontsize=11)
            start,end = side*half,side*(half-gap)
            ax.plot([start,start,end,end],[h,h+3,h+3,h],color=c,lw=1.2)
            ax.text((start+end)/2,h+4.7,'%.3f'%abs(gap),color=c,ha='center',fontproperties=bold,fontsize=11,
                    bbox=dict(boxstyle='round,pad=.18',facecolor='white',edgecolor='none'))
            ax.set(xlim=((-52,11) if side<0 else (-11,52)),ylim=(-.7,34.5),aspect='equal',
                   xticks=sorted([side*half,lane,0]),yticks=[0,18.2,25.5,32])
            ax.set_yticklabels(['0','18.2','25.5','32'])
            ax.set_xticks(sorted([side*half,lane,0]),[('%+.1f'%v if abs(v)>30 else '%d'%v) for v in sorted([side*half,lane,0])])
            ax.tick_params(axis='both',colors=gray,labelsize=9,length=0,pad=4)
            for spine in ax.spines.values(): spine.set_visible(False)
    label(.048,.207,'높이 18.2 mm인 벽',11,ink,bold)
    label(.235,.207,'포크 하단이 벽보다 7.3 mm 높습니다. 벽 쪽으로 2.6 mm 치우치면 ±24 줄에 %.3f mm, ±17 줄에 %.3f mm 남습니다.' %
          (gaps[24,low]-2.6,gaps[17,low]-2.6))
    label(.048,.165,'높이 25.5 mm 이상',11,ink,bold)
    label(.235,.165,'±24 줄에서는 포크가 벽에 닿습니다. 높이 26.15 mm부터 %.3f mm 겹치며, ±17 줄은 최소 %.3f mm 남습니다.' %
          (-gaps[24,high],gaps[17,high]))
    label(.048,.123,'가운데 포함 세 줄',11,ink,bold)
    label(.235,.123,'평면에서 ±17 줄은 벽 쪽에 약 %.1f mm 남습니다. ±24 줄은 벽 쪽에 약 %.1f mm, 줄 사이에 약 %.1f mm씩 남습니다.' %
          (half-17-tread,half-24-tread,24-2*tread))
    label(.048,.081,'진행 방향 양 끝 벽',11,ink,bold)
    label(.235,.081,'접촉 시 축과 벽의 X 거리 (STL)    |    높이 7.71 → %.2f mm     ·     18.2 → %.2f mm     ·     32 이상 → %.2f mm' %
          (distances[7.71],distances[low],distances[32]))
    label(.048,.028,'CAD 계산값    ·    벽 높이와 편심은 가정값    ·    실제 벽 위치, 측정 폭, 기울기, 자갈 침하, 그리퍼는 미검증',10,gray)
    fig.savefig(base/'images/09_clearance.png')
    plt.close(fig)


if __name__=='__main__':
    with (base/'logs/check_clearance_d64.log').open('a',encoding='utf-8') as log:
        sys.stdout = sys.stderr = log
        print('START',datetime.now().astimezone().isoformat(),sys.orig_argv,flush=True)
        try:
            check()
            print('PASS nominal side/end calculations and CAD figure. ±24 fails at h >= 25.5 mm.')
        except Exception:
            traceback.print_exc()
            print('FAIL')
            raise SystemExit(1)
        finally:
            print('END',datetime.now().astimezone().isoformat())
