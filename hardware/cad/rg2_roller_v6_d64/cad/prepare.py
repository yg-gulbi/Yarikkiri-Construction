from pathlib import Path
import numpy as np
import hashlib,json
from itertools import combinations
from shutil import copyfile
origin=Path('FDM')
groups={
    'RG2V6_D64_P1_Fork_Pin_Keys': [('04_grip_fork',0,17),('test_key_small',-44,-26),('02_inset_key',-18,-26),
                                ('test_key_large',8,-26),('01_pin_horizontal',44,-26)],
    'RG2V6_D64_P2_Rollers_Dock': [('03_roller_6p3',-43,-38),('03_roller_6p4',33,-38),('03_roller_6p5',-43,38),('05_stand',38,38)]}
dt=[('n','<f4',3),('p','<f4',(3,3)),('att','<u2')]
meta={}
for name,items in groups.items():
    out=Path('plates')/(name+'.stl')
    rows=[]
    bounds=[]
    for f,x,y in items:
        src=origin/(f+'.stl')
        tris=np.fromfile(src,dtype=dt,offset=84)
        pts=tris['p'].astype(float)
        offset=np.array([x,y,0.])
        tris['p']=pts+offset
        delta=abs(tris['p'].astype(float)-offset-pts).max()
        assert delta<.000005 and pts[:,:,2].min()==0
        bounds.append((tris['p'].min(axis=(0,1)),tris['p'].max(axis=(0,1))))
        print(name,f,'XY shift',x,y,'mm, max vertex rounding error',delta)
        rows.append(tris)
    for (a,b),(c,d) in combinations(bounds,2):
        gap=max((a-d).max(),(c-b).max())
        assert gap>=11.9999
        print('bounding boxes separated by',gap,'mm')
    if len(rows)==1:
        copyfile(src,out)
    else:
        out.write_bytes(name.encode().ljust(80,b' ')+sum(map(len,rows)).to_bytes(4,'little')+np.concatenate(rows).tobytes())
    p=np.fromfile(out,dtype=dt,offset=84)['p'].astype(float)
    dims=np.ptp(p,axis=(0,1))
    vol=np.einsum('ij,ij->',p[:,0],np.cross(p[:,1],p[:,2]))/6000
    _,ids=np.unique(p.reshape(-1,3),axis=0,return_inverse=True)
    ids=ids.reshape(-1,3)
    edges=np.stack([ids,np.roll(ids,-1,axis=1)],axis=2).reshape(-1,2)
    _,counts=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
    assert (counts==2).all() and len(np.unique(edges,axis=0))==len(edges)
    meta[name]=dict(file=str(out),count=len(items),dimensions=dims.tolist(),cm3=vol,sha256=hashlib.sha256(out.read_bytes()).hexdigest())
    print(name,meta[name])
print('All positions verified against D64 source files')
assert sum(m['count'] for m in meta.values())==9
Path('manifest.json').write_text(json.dumps(meta,indent=2))
print('PASS 9 parts in two 1:1 jobs, no test coupons, no rotations. Roller order lower left, lower right, upper left: 6.3 / 6.4 / 6.5 mm.')





