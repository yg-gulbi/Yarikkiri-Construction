"""Model the RG2 survey wheel in its working position. All dimensions in mm."""
from pathlib import Path
import math
import sys
import logging
import numpy as np

from OCP.gp import gp_Pnt, gp_Ax1, gp_Ax2, gp_Dir, gp_Trsf, gp_Vec
from OCP.BRep import BRep_Builder
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_Transform
from OCP.BRepPrimAPI import (BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder,
                            BRepPrimAPI_MakePrism, BRepPrimAPI_MakeRevol)
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse, BRepAlgoAPI_Common
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Compound
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
from OCP.IFSelect import IFSelect_RetDone

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parents[1] / 'rg2_scraper_v5'))
from build_scraper import Profile, Dimensions, section, build, check_solid
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.STEPControl import STEPControl_Reader
from OCP.StlAPI import StlAPI_Writer

AXLE = 32.
ROOT = 2*AXLE + 2
AXIS = gp_Ax1(gp_Pnt(0, 0, AXLE), gp_Dir(0, 1, 0))


def export(shape, stem):
    # Long fillets are sensitive to fixed-order volume quadrature.
    def accurate_volume(s):
        check_solid(s)
        props = GProp_GProps()
        BRepGProp.VolumeProperties_s(s,props,1e-9)
        return props.Mass()
    path = stem.with_suffix('.step')
    w = STEPControl_Writer()
    assert w.Transfer(shape, STEPControl_AsIs)==IFSelect_RetDone
    assert w.Write(str(path))==IFSelect_RetDone
    reader=STEPControl_Reader()
    assert reader.ReadFile(str(path))==IFSelect_RetDone and reader.TransferRoots()==1
    before, after = accurate_volume(shape), accurate_volume(reader.OneShape())
    logging.info('%s adaptive V before/after %.9f %.9f mm3',stem.name,before,after)
    assert math.isclose(before,after,rel_tol=1e-6)
    assert BRepMesh_IncrementalMesh(shape,.025,False,.09,False).IsDone()
    stl=StlAPI_Writer()
    stl.ASCIIMode=False
    assert stl.Write(shape,str(stem.with_suffix('.stl')))
    # At tangent fillets, distinct STEP vertices can quantize to one float32 STL
    # point. Drop only triangles of exactly zero area, without moving any vertex.
    path = stem.with_suffix('.stl')
    dtype = [('normal','<f4',3),('points','<f4',(3,3)),('attribute','<u2')]
    rows = np.fromfile(path,dtype=dtype,offset=84)
    a,b,c = rows['points'].astype(float).transpose(1,0,2)
    keep = np.any(np.cross(b-a,c-a) != 0, axis=1)
    if not np.all(keep):
        logging.info('%s: omitted %d zero-area STL triangles',stem.name,np.sum(~keep))
        path.write_bytes(path.read_bytes()[:80]+int(keep.sum()).to_bytes(4,'little')+rows[keep].tobytes())


def shift(body, x=0, y=0, z=0):
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(x, y, z))
    return BRepBuilderAPI_Transform(body, t, True).Shape()


def combine(op, a, b):
    job = op(a, b)
    if not job.IsDone():
        raise RuntimeError(str(op))
    return job.Shape()


def cut(a, b):
    return combine(BRepAlgoAPI_Cut, a, b)


def join(a, b):
    return combine(BRepAlgoAPI_Fuse, a, b)


def cylinder(r, y1, y2):
    axis = gp_Ax2(gp_Pnt(0, y1, AXLE), gp_Dir(0, 1, 0))
    return BRepPrimAPI_MakeCylinder(axis, r, y2-y1).Shape()


def revolve(profile):
    face = BRepBuilderAPI_MakeFace(profile.wire.Wire()).Face()
    return BRepPrimAPI_MakeRevol(face, AXIS, math.tau).Shape()


def extrude(profile, width):
    face = BRepBuilderAPI_MakeFace(profile.wire.Wire()).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(0, width, 0)).Shape()


def fillet(body, r):
    job = BRepFilletAPI_MakeFillet(body)
    it = TopExp_Explorer(body, TopAbs_EDGE)
    while it.More():
        job.Add(r, TopoDS.Edge(it.Current()))
        it.Next()
    job.Build()
    if not job.IsDone():
        raise ValueError("fillet failed")
    return job.Shape()


def block(x,y,z,w,d,h):
    return BRepPrimAPI_MakeBox(gp_Pnt(x,y,z),w,d,h).Shape()


# Coordinates in tool frame. X = rolling, Y = pin, Z = up. Shaft centre z32.
WHEEL_W = 24.
SLOT = WHEEL_W+1.
OD, EXTRA = SLOT+2*6.3, (WHEEL_W-10.)/2
def dovetail(rail,adjust=0):
    """Insert the recessed keeper from -X. Both ends are accessible to push it out."""
    job=BRepOffsetAPI_ThruSections(True,True,1.e-6)
    job.CheckCompatibility(False)
    for x in ((-14.,14.) if rail else (-6.25,6.25)):
        inside,outside=((-9.30,-13.) if rail else (-9.30,-11.56))
        def span(y):
            return 4.52+.46*(y+9.30)-.05*x+adjust
        pts=[(inside,AXLE-span(inside)),(outside,AXLE-span(outside)),
             (outside,AXLE+span(outside)),(inside,AXLE+span(inside))]
        p=Profile(lambda y,z:gp_Pnt(x,y,z),pts[0])
        for yz in pts[1:]+[pts[0]]:p.line(yz)
        job.AddWire(p.wire.Wire())
    job.Build()
    assert job.IsDone()
    return shift(job.Shape(),y=-EXTRA)


def fork():
    stem=shift(build(Dimensions(),coupon=True),z=ROOT+5)
    loft=BRepOffsetAPI_ThruSections(True, True, 1e-6)
    loft.CheckCompatibility(False)
    for st in [(34,46,23.2,2.),(36,46,23.2,2.),(39,28,22,2.5)]:
        loft.AddWire(section(st[0]+ROOT-34,*st[1:]))
    loft.Build()
    part=join(stem,loft.Shape())
    # Keep the V3 seating lands outside X +/-18. The crosshead bridges the wider arms.
    crosshead=BRepOffsetAPI_ThruSections(True,True,1e-6)
    crosshead.CheckCompatibility(False)
    for st in [(34,28,OD,2.),(36,28,OD,2.),(38.9,26,21.6,2.)]:
        crosshead.AddWire(section(st[0]+ROOT-34,*st[1:]))
    crosshead.Build()
    part=join(part,crosshead.Shape())
    # Identical cheeks, with a rounded skid at z25.5.
    arm_top=ROOT+1.25-(AXLE-16)
    top_half=12.4
    p=Profile(lambda x,z:gp_Pnt(x,SLOT/2,z+AXLE-16),(-top_half,arm_top))
    p.line((-8.95,20.2));p.line((-8.95,12.75))
    u=3.25/math.sqrt(2)
    p.arc((-5.7-u,12.75-u),(-5.7,9.5));p.line((5.7,9.5))
    p.arc((5.7+u,12.75-u),(8.95,12.75))
    p.line((8.95,20.2));p.line((top_half,arm_top));p.line((-top_half,arm_top))
    arm=fillet(extrude(p,(OD-SLOT)/2),.65)
    turn=gp_Trsf()
    turn.SetRotation(gp_Ax1(gp_Pnt(0,0,0),gp_Dir(0,0,1)),math.pi)
    def other(obj):
        return BRepBuilderAPI_Transform(obj,turn,True).Shape()
    part=join(join(part,arm),other(arm))
    rib=Profile(lambda y,z:gp_Pnt(-10,y,z),(3.9,34.))
    q=1.6/math.sqrt(2)
    rib.arc((3.9+q,32.4+q),(5.5,32.4))
    for pt in [(6.3,32.4),(6.3,34.6),(3.9,34.6),(3.9,34.)]:
        rib.line(pt)
    gusset=BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(rib.wire.Wire()).Face(),gp_Vec(20,0,0)).Shape()
    gusset=shift(gusset,y=EXTRA,z=ROOT-34)
    part=join(join(part,gusset),other(gusset))
    # Flat on the D shaft and mating bore inhibit spin. Far end has a solid
    # shoulder with a small drift port; keeper sits flush in the near arm.
    bore=cut(cylinder(3.2,-15-EXTRA,9.9+EXTRA),block(2.89,-25,AXLE-6,6,50,12))
    part=cut(cut(part,bore),cylinder(1.65,9.5+EXTRA,15+EXTRA))
    return cut(part,dovetail(True))


def roller(d):
    # 2 mm bearing lands, recessed core. Smooth rim, R1.4 at both edges.
    b=d/2
    # Move each face and its bearing land outwards. Extend the straight tread
    # and centre relief, keeping the edge radii and the two bearing lengths.
    p=Profile(lambda r,y:gp_Pnt(r,y+math.copysign(EXTRA,y),AXLE),(b,-4.75))
    for xy in [(b+.25,-5),(5.05,-5),(6.45,-3.60),(AXLE-4.2,-3.60),
               (AXLE-2.8,-5),(AXLE-1.4,-5)]:
        p.line(xy)
    a=1.4/math.sqrt(2)
    p.arc((AXLE-1.4+a,-3.6-a),(AXLE,-3.6))
    p.line((AXLE,3.6))
    p.arc((AXLE-1.4+a,3.6+a),(AXLE-1.4,5))
    for xy in [(AXLE-2.8,5),(AXLE-4.2,3.60),(6.45,3.60),(5.05,5),(b+.25,5),
               (b,4.75),(b,2.75),(4.25,1.6),(4.25,-1.6),(b,-2.75),(b,-4.75)]:
        p.line(xy)
    return revolve(p)


def pin():
    p=Profile(lambda r,y: gp_Pnt(r,y+math.copysign(EXTRA,y),AXLE),(0,-9.05))
    for pt in [(2.68,-9.05),(3.,-8.73),(3.,9.28),(2.58,9.7),(0,9.7),(0,-9.05)]:p.line(pt)
    return cut(revolve(p),block(2.7,-20,AXLE-7,5,40,14))


def clip(fit=0.):
    # Dovetail slide with a shallow recessed push-direction indicator.
    key=fillet(dovetail(False,fit),.18)
    pts=[(-2.,14.),(-.7,14.),(1.8,16.),(-.7,18.),(-2.,18.),(.5,16.)]
    p=Profile(lambda x,z:gp_Pnt(x,-12.-EXTRA,z+AXLE-16),pts[0])
    for pt in pts[1:]+[pts[0]]:p.line(pt)
    return cut(key,extrude(p,.84))


def main():
    logging.basicConfig(level=logging.INFO,format="%(asctime)s %(message)s")
    logging.info("mm, RG2 V5 stem, X=0 Z=32 axis Y, wheel D64 W24 bores 6.3 / 6.4 / 6.5")
    parts={}
    for key, fn in [('fork',fork),('pin',pin),('clip',clip),
                    ('roller63',lambda:roller(6.3)),('roller64',lambda:roller(6.4)),
                    ('roller65',lambda:roller(6.5))]:
        logging.info("Building %s", key)
        parts[key]=fn()
        export(parts[key], OUT/key)
    box = BRepPrimAPI_MakeBox(gp_Pnt(0,-30,-5),AXLE+5,60,2*AXLE+10).Shape()
    for name,key in [('cutroller','roller63'),('cutpin','pin')]:
        export(cut(parts[key],box), OUT/name)
    compound = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(compound)
    for key in ('fork','roller63','pin','clip'):
        builder.Add(compound,parts[key])
    w=STEPControl_Writer()
    assert w.Transfer(compound,STEPControl_AsIs)==IFSelect_RetDone
    assert w.Write(str(OUT/'assembly.step'))==IFSelect_RetDone
    logging.info("Exported assembly.step")


if __name__ == '__main__':
    main()
