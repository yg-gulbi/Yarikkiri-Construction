"""Inspect saved CAD and STL, not material strength or actual retention force."""
from itertools import combinations
import numpy as np
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_SOLID
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from build import (OUT, shift, BRepPrimAPI_MakeBox,
                   gp_Pnt, combine, BRepAlgoAPI_Common, IFSelect_RetDone, TopExp_Explorer)
from build_scraper import check_solid


def read(path):
    reader=STEPControl_Reader()
    assert reader.ReadFile(str(path)) == IFSelect_RetDone
    assert reader.TransferRoots() > 0
    return reader.OneShape()


def volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape,props,1e-9)
    return props.Mass()


def intersection(a,b):
    return volume(combine(BRepAlgoAPI_Common,a,b))


def distance(a,b):
    job=BRepExtrema_DistShapeShape(a,b)
    assert job.IsDone()
    return job.Value()


def check_mesh(name,vol):
    dtype=[("normal","<f4",3),("points","<f4",(3,3)),("attribute","<u2")]
    tri=np.fromfile(OUT/(name+'.stl'),dtype=dtype,offset=84)['points'].astype(float)
    points, ids=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
    ids=ids.reshape(-1,3)
    edges=np.stack([ids,np.roll(ids,-1,axis=1)],axis=2).reshape(-1,2)
    ed,counts=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
    meshvol=np.einsum('ij,ij->',tri[:,0],np.cross(tri[:,1],tri[:,2]))/6
    print(f'{name} STEP V={vol:.4f} mm3, STL V={meshvol:.4f}, {len(tri)} triangles, open/nonmanifold edges={np.sum(counts!=2)} bounds',points.min(0),points.max(0))
    if np.any(counts!=2): print(points[ed[counts!=2][:12]], counts[counts!=2][:12])
    assert np.all(counts==2) and len(np.unique(edges,axis=0))==len(edges)
    assert abs(meshvol-vol)<0.001*vol
    adjacency=[[] for _ in range(len(points))]
    for s,t in ed:
        adjacency[s].append(t)
        adjacency[t].append(s)
    todo=[0]
    visited={0}
    while todo:
        for t in adjacency[todo.pop()]:
            if t not in visited:
                visited.add(t)
                todo.append(t)
    assert len(visited)==len(points)
    radius=np.hypot(points[:,0],points[:,2]-32)
    if name.startswith('roller'):
        d=int(name[-2:])/10
        assert abs(radius.max()-32)<1e-5 and abs(np.ptp(points[:,1])-24)<1e-5
        for y in [-11.75,-9.75,-8.60,8.60,9.75,11.75]:
            assert abs(radius[np.abs(points[:,1]-y)<1e-5].min() - (4.25 if abs(y)<9 else d/2)) < 1e-5
    elif name=='fork':
        assert abs(np.ptp(points[:,1])-37.6)<1e-5 and abs(points[:,2].min()-25.5)<1e-5
    elif name=='pin':
        assert abs(np.ptp(points[:,1])-32.75)<1e-5
        assert abs(points[:,0].max()-2.70)<1e-5
        for y in (-15.73,16.28):
            assert abs(radius[np.abs(points[:,1]-y)<1e-5].max()-3.0)<1e-5
    elif name=='clip':
        assert abs(points[:,1].min()+18.56)<1e-5
    elif name.startswith('cut'):
        assert points[:,0].max()<1e-5


def main():
    print("World millimetres, spindle through (0,0,32), along Y, grip comparison with V5 STEP")
    parts={}
    for name in ('fork','pin','clip','roller63','roller64','roller65','cutroller','cutpin'):
        part=read(OUT/(name+'.step'))
        check_mesh(name,check_solid(part))
        parts[name]=part
    assy=read(OUT/'assembly.step')
    it=TopExp_Explorer(assy, TopAbs_SOLID)
    n=0
    while it.More():
        n+=1
        it.Next()
    print(f'assembly.step: {n} solids, V={volume(assy):.5f} mm3')
    print("Adaptive STEP volume delta mm3",volume(assy)-sum(volume(parts[k]) for k in ('fork','roller63','pin','clip')))
    assert n==4 and abs(volume(assy)-sum(volume(parts[k]) for k in ('fork','roller63','pin','clip')))<0.002
    for name,full in [('cutroller','roller63')]:
        assert abs(volume(parts[name])*2-volume(parts[full]))<0.001
    box=BRepPrimAPI_MakeBox(gp_Pnt(-40,-40,71),80,80,50).Shape()
    top=combine(BRepAlgoAPI_Common,parts['fork'],box)
    v5=shift(read(OUT.parents[1]/'rg2_scraper_v5/out/rg2_grip_coupon_v5.step'),z=71)
    dv=volume(top)+volume(v5)-2*intersection(top,v5)
    print(f'V5 upper stem symmetric difference {dv:.8f} mm3')
    assert abs(dv)<0.001
    assert abs(distance(parts['fork'],parts['roller63'])-.5)<1e-5
    for nm,dz in [('pin',8),('clip',8)]:
        prev=shift(read(OUT.parents[1]/'rg2_roller_v5_d48/cad'/(nm+'.step')),z=dz)
        delta=volume(prev)+volume(parts[nm])-2*intersection(prev,parts[nm])
        print(nm,'vs D48 +8 symmetric difference mm3',delta)
        assert abs(delta)<.001
    for key in ('roller63','roller64','roller65'):
        for a,b in combinations(['fork','pin','clip',key],2):
            if key!='roller63' and b!=key:
                continue
            overlap=intersection(parts[a],parts[b])
            gap=distance(parts[a],parts[b])
            print(f'{a}/{b}: intersection {overlap:.6f} mm3, minimum gap {gap:.6f} mm')
            assert abs(overlap)<1e-6
            if (a,b)!=('fork','clip'): assert gap>.08
    # Swept outside envelope of each wheel fits in 25 mm fork slot below Z=66.
    # Check assembled pin and roller insertion at intermediate positions.
    for z in range(-68,1,2):
        assert distance(parts['fork'],shift(parts['roller63'],z=z))>0.49
    print('35 roller insertion positions z=-68..0 clear; side gaps 0.5, ceiling gap 2.0')
    for y in range(-40,1,2):
        pin=shift(parts['pin'],y=y)
        assert distance(parts['fork'],pin)>0.09
        assert distance(parts['roller63'],pin)>0.09
    print('21 pin insertion positions y=-40..0 clear through fork + tightest roller')
    for dx in np.linspace(-18,0,19):
        key=shift(parts['clip'],x=float(dx))
        assert abs(intersection(key,parts['fork']))<1e-6 and distance(parts['pin'],key)>.18
    print('19 keeper insertion positions along +X; dovetail contacts at centred fit.')
    assert intersection(parts['fork'],shift(parts['clip'],x=.5))>.001
    assert intersection(parts['clip'],shift(parts['pin'],y=-.5))>.001
    assert intersection(parts['fork'],shift(parts['pin'],y=.5))>.001
    print('Overtravel +X of key, and both signs of pin overtravel geometrically blocked at 0.5 mm. Key withdrawal force untested.')
    print('PASS nominal CAD, STL and sampled insertion. Layer adhesion, strength, actual grip and retention NOT validated.')


if __name__=='__main__':
    main()
