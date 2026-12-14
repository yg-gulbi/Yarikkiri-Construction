"""Fit coupons and pre-oriented FDM meshes. No slicer profile is assumed."""
from pathlib import Path
import math
import numpy as np
from build import (OUT, Profile, gp_Pnt, gp_Vec, gp_Ax2, gp_Dir, block,
                   BRepBuilderAPI_MakeFace, BRepPrimAPI_MakePrism, BRepPrimAPI_MakeCylinder,
                   BRepAlgoAPI_Common, combine, export, cut, shift, join, cylinder, revolve)
from build import clip
from verify import read, check_mesh, check_solid, volume
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone

def coupons():
    # Same rail and D bore as on the -Y cheek.
    seat=combine(BRepAlgoAPI_Common,read(OUT/'fork.step'),block(-13,-23,16,26,12,24))
    export(seat,OUT/'gauge_gate')
    # Rounded end marks the tightest bore. Test two 2 mm lands with the actual shaft.
    body=block(-12,-6,0,30,12,6.8)
    body=join(body,BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(-12,0,0),gp_Dir(0,0,1)),6,6.8).Shape())
    for x,d in [(-12,6.3),(0,6.4),(12,6.5)]:
        r=d/2
        def at(z):
            return gp_Ax2(gp_Pnt(x,0,z),gp_Dir(0,0,1))
        body=cut(body,BRepPrimAPI_MakeCylinder(at(-1),r,9).Shape())
        body=cut(body,BRepPrimAPI_MakeCone(at(-.25),r+.5,r,.5).Shape())
        body=cut(body,BRepPrimAPI_MakeCone(at(6.55),r,r+.5,.5).Shape())
        body=cut(body,BRepPrimAPI_MakeCone(at(2.25),r,4.25,1.15).Shape())
        body=cut(body,BRepPrimAPI_MakeCone(at(3.4),4.25,r,1.15).Shape())
    export(body,OUT/'gauge_bores')
    for name in ['gauge_gate','gauge_bores']:
        check_mesh(name,check_solid(read(OUT/(name+'.step'))))

def bed(name,label,axis_order):
    src=OUT/(name+'.stl')
    target=OUT.parent/'FDM'/(label+'.stl')
    target.parent.mkdir(exist_ok=True)
    dtype=[('n','<f4',3),('p','<f4',(3,3)),('att','<u2')]
    rows=np.fromfile(src,dtype=dtype,offset=84)
    basis=np.array([np.sign(a)*np.eye(3)[abs(a)-1] for a in axis_order])
    assert abs(np.linalg.det(basis)-1)<1e-6
    rows['n']=rows['n'].astype(float)@basis.T
    pts=rows['p'].astype(float)@basis.T
    low,high=pts.min(axis=(0,1)),pts.max(axis=(0,1))
    offset=(low+high)/2
    offset[2]=low[2]
    rows['p']=pts-offset
    target.write_bytes(src.read_bytes()[:84]+rows.tobytes())
    tri=np.fromfile(target,dtype=dtype,offset=84)['p'].astype(float)
    assert len(tri)==len(pts) and tri[:,:,2].min()==0
    assert np.abs(tri+offset-pts).max()<5e-6
    n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    area=np.linalg.norm(n,axis=1)/2
    contact=area[np.max(tri[:,:,2],axis=1)<1e-5].sum()
    p,i=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
    i=i.reshape(-1,3)
    edges=np.stack([i,np.roll(i,-1,axis=1)],axis=2).reshape(-1,2)
    _,counts=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
    print(target.name,'xyz size',np.round(high-low,4),'flat base area',round(contact,3),'mm2, nonmanifold edges',sum(counts!=2))
    assert contact>5 and np.all(counts==2) and np.min(area)>0

def strength():
    # Thin horizontal cut of the round section at x=0.90R, represented by a chord.
    r=3.
    # x = r*sin(t), z in [-r*cos(t),+r*cos(t)]. Numerically integrate I about X.
    t=np.linspace(-math.pi/2,math.asin(2.7/r),20001)
    dt=t[1]-t[0]
    def integrate(f):
        return (np.sum(f)-.5*(f[0]+f[-1]))*dt
    area=integrate(2*r*r*np.cos(t)**2)
    ix=integrate(2/3*r**4*np.cos(t)**4)
    v1=math.pi*4**3/32
    v2=ix/r
    print('Geometric comparison for vertical load only; homogeneous, filled sections, no strength rating.')
    print('area 4mm / 6mm',math.pi*4,area,'Ixx',ix,'mm4; Wxx 4mm/6mm',v1,v2,'mm3')
    print('Section modulus ratio',v2/v1,'stress ratio at equal moment',v1/v2,'axial stress ratio at equal force',math.pi*4/area)
    print('Illustrative point load P, span 33.2 mm. stress/P =',33.2/4/v2,'MPa/N (not measured)')
    assert 3.3<v2/v1<3.375

if __name__=='__main__':
    strength()
    coupons()
    bed('gauge_bores','00a_bore_test_6p3_6p4_6p5',(1,2,3))
    bed('gauge_gate','00b_gate_test',(1,-2,-3))
    bed('pin','01_pin_horizontal',(2,-3,-1))
    bed('clip','02_inset_key',(1,3,-2))
    for k in [3,4,5]:
        bed('roller6'+str(k),'03_roller_6p'+str(k),(1,-3,2))
    bed('fork','04_grip_fork',(1,-2,-3))
    for name,fit in [('key_small',-.10),('key_large',.10)]:
        export(clip(fit),OUT/name)
        check_mesh(name,check_solid(read(OUT/(name+'.step'))))
        bed(name,'test_'+name,(1,3,-2))
    bed('stand','05_stand',(1,2,3))
    print('PASS coupons, transformations, bed contact, triangle area and closed edges. No slicer or physical test.')
