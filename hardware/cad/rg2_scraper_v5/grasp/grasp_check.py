"""Offline rigid V5 pad seating, sampled closing path and tolerance cases, mm."""
from pathlib import Path
import sys, csv, hashlib
import numpy as np
from shapely import affinity
from shapely.geometry import Point,Polygon,box
from scipy.spatial import ConvexHull
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from verify_geometry import project_floor,section_pocket,read_stl
from finger_fit import span_hull
print('Read print STL in original CAD axes; finger visual STL from project; no controller commands')
root=Path('../../ws_dsr/src/onrobot-ros2/onrobot_rg_description/meshes/rg2/visual')
stl=Path('print/rg2_scraper_v5.stl')
for f in (stl,root/'inner_finger.stl'):
    print(f,hashlib.sha256(f.read_bytes()).hexdigest())
part=(read_stl(stl)-[0,34.5,15]) @ np.array([[0,-1,0],[0,0,-1],[1,0,0]])
np.testing.assert_allclose(part,read_stl(Path('out/rg2_scraper_v5.stl')),atol=5e-6)
finger=read_stl(root/'inner_finger.stl')*1000
yf=finger[:,:,1].max()
zt=finger[:,:,2].max()
finger[:,:,1]=9.8+yf-finger[:,:,1]
finger[:,:,2]=35+zt-finger[:,:,2]
pad=project_floor(finger,9.8)
print('pad bounds',pad.bounds,'center',pad.centroid.coords[:],'area',pad.area)
mids=(pad.bounds[0]+pad.bounds[2])/2
print('gripping width 19.6; tip z above support base 42.5; top of stand 35; gap 7.5')
print('Centered initial w > 23.6; symmetric outer fit with ±0.60 y offset requires w >',23.6+2*.6)
print('y offset +0.60: first side contacts at w=20.80, opposite side still 1.20 from floor')
L=np.hypot(39.592,38.177)
def extension(w):
    return np.sqrt(L*L-(w/2+yf-17.178)**2)
body_top=35+zt+125.797+extension(19.6)
print('RG2 base to edge',body_top,'mm')
print('Closing with fixed wrist 26.0 (comparison only) through 19.6 by 0.02')
links=[('inner_knuckle',142.297,7.678),('outer_knuckle',125.797,17.178)]
for name,z0,y0 in links:
    pts=read_stl(root/(name+'.stl')).reshape(-1,3)*1000
    angles=np.arctan2(39.592,38.177)-np.arcsin((np.linspace(19.6,26,321)/2+yf-17.178)/L)
    assert angles.min()>-.558505 and angles.max()<.785398
    # Both knuckles turn by -q relative to the parent's local X. Opposite jaws rotate around Z by pi.
    clearance=min(body_top-z0-(-np.sin(q)*pts[:,1]+np.cos(q)*pts[:,2]).max()-69 for q in angles)
    print(name,'min vertical plane clearance to top of handle',clearance)
    # Z overlap alone is inconclusive. Bound the full part below Z=31 and the handle above it.
    low,high=box(-37.5,0,37.5,31),box(-11.8,31,11.8,69)
    hull=pts[ConvexHull(pts[:,1:]).vertices,1:]
    gaps=[]
    for q in angles:
        co,si=np.cos(q),np.sin(q)
        proj=Polygon(hull@np.array([[-co,si],[-si,-co]])+[y0,body_top-z0])
        gaps.append(min(proj.distance(high),proj.distance(low)))
    print(name,'YZ hull to handle/body box min gap',min(gaps),'mm')
    assert min(gaps)>0, 'Check knuckle triangles in 3D'
base_gap=body_top-69-read_stl(root/'base_link.stl')[:,:,2].max()*1000
print('base link min vertical plane clearance',base_gap)
assert base_gap>0
cases=[('nominal',0,0,0,49.9),('aligned_centers',0,0,0,49.9)]
for sign in [-1,1]:
    for x in [.15,.20,.25,.5,.65]:
        cases.append((f'x{sign*x:+.2f}',x*sign,0,0,49.9))
    for z in [.25,.35,.5,.65]:
        cases.append((f'z{sign*z:+.2f}',0,z*sign,0,49.9))
    for a in [.5,1,2,3]:
        cases.append((f'center{sign*a:+.1f}deg',0,0,a*sign,49.9))
    cases.append((f'edge{sign*.98:+.2f}deg',0,0,sign*.98,0))
    cases.append((f'combined{sign:+d}',sign*.15,.15,sign*.5,49.9))
cases.append(('saddle_example',0,.2*11/9.2,0,49.9))
from itertools import product
for sx,sz,sa in product((-1,1), repeat=3):
    cases.append((f'mix_{sx:+d}_{sz:+d}_{sa:+d}',sx*.25,sz*.25,sa,49.9))
by_case={name:[] for name,*_ in cases}
def transform(region,s,c,rise):
    name,x,z,ang,ref=c
    if s<0: region=affinity.scale(region,xfact=-1,yfact=1,origin=(0,0))
    if name=='aligned_centers': x-=s*mids
    if rise:region=affinity.translate(region,yoff=rise)
    if ang:region=affinity.rotate(region,ang,origin=(0,ref))
    return affinity.translate(region,xoff=x,yoff=z)
with open('grasp/logs/detail.csv','w',newline='') as f:
    wr=csv.writer(f)
    wr.writerow(['scenario','side','opening_mm','fits','margin_mm_if_fits','outside_face_mm2'])
    for s in [-1,1]:
        floor=project_floor(part,s*9.8)
        print('side',s,'floor area',floor.area,'mm2')
        for j in range(200,-1,-1):
            d=.01*j
            w=19.6+2*d
            rise=extension(19.6)-extension(w)
            bound=floor if not j else section_pocket(part,s*(9.8+d-(.00002 if j in [170,200] else 0)),Point(0,50))
            outline=span_hull(finger,11.8-d+.000001)
            for case in cases:
                name=case[0]
                poly=transform(outline,s,case,rise)
                fit=bound.contains(poly)
                gap=poly.distance(bound.boundary) if fit else 0
                outside=transform(pad,s,case,rise).difference(bound).area if (not fit or not j) else 0
                wr.writerow([name,s,w,int(fit),gap,outside])
                by_case[name].append([s,w,int(fit),gap,outside])
with open('grasp/logs/summary.csv','w',newline='') as f:
    wr=csv.writer(f)
    wr.writerow(['scenario','X_mm','Z_mm','XZ_deg','pivot_Z','pass_count_of_402','min_gap_if_pass_mm','max_outside_at_seat_mm2','first_failed_opening_mm'])
    for c in cases:
        arr=np.array(by_case[c[0]])
        fail=arr[:,2]==0
        n=int(sum(~fail))
        outside=arr[arr[:,1]==19.6,4].max()
        gap=arr[:,3].min() if n==402 else None
        strike=arr[fail,1].max() if n<402 else None
        wr.writerow([*c,n,gap,outside,strike])
        print(c[0],n,'of 402; gap',gap,'final pad area outside (worse side)',round(outside,5),'first failed width',strike)
        if c[0]=='nominal': assert n==402 and gap>.55 and outside<1e-6
        if c[0] in ["x+0.65","x-0.65","z-0.65","z+0.65"]: assert outside>0
print('PASS geometric test incl negative controls. No real grip force, material compliance, holding or physical alignment established.')
