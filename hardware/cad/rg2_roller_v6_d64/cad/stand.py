"""D64 roller cradle. Support both lower fork shoes, leaving the tread clear."""
import logging
from build import (OUT, BRepOffsetAPI_ThruSections, BRepPrimAPI_MakeCylinder,
                   gp_Pnt, gp_Dir, gp_Ax2, gp_Trsf, gp_Vec, BRepBuilderAPI_Transform,
                   TopoDS, section, export, join, cut)


def loft(stations):
    """Rounded XY stations (z, width, depth, radius, x centre)."""
    job = BRepOffsetAPI_ThruSections(True, True, 1e-6)
    job.CheckCompatibility(False)
    for z, w, d, r, x in stations:
        wire = section(z,w,d,r)
        if x:
            t = gp_Trsf()
            t.SetTranslation(gp_Vec(x,0,0))
            wire = TopoDS.Wire(BRepBuilderAPI_Transform(wire,t,True).Shape())
        job.AddWire(wire)
    job.Build()
    if not job.IsDone():
        raise ValueError("stand loft failed")
    return job.Shape()


def mount(x,y,r,z,h):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,y,z),gp_Dir(0,0,1)),r,h).Shape()


def stand():
    base = loft([(0,73,55,5.5,0), (.5,74,56,6,0),
                 (4.2,74,56,6,0), (5,72.4,54.4,5.2,0)])
    for x in (-31,31):
        for y in (-22,22):
            base = cut(base,mount(x,y,2.25,-1,7))
            base = cut(base,mount(x,y,4.2,3.7,3))
    # Extend the D48 rail waist by 8 mm; keep the flanks and throat angles.
    # Both rails remain outside the continuous 67 x 27 vertical travel slot.
    for sign in (-1,1):
        rail = loft([(4.5,38,11,3.5,0), (7,36,11,3.3,0),
                     (22,30,11,2.6,0), (30,30,11,2.6,0), (36,31.6,11,2.6,0),
                     (41.5,31.6,11,2.6,0), (42,30.6,10,2.1,0)])
        t=gp_Trsf()
        t.SetTranslation(gp_Vec(0,19*sign,0))
        base=join(base,BRepBuilderAPI_Transform(rail,t,True).Shape())
    # Straight 5 mm guide on 17.9 x 37.6 mm shoe envelope. The last 3.5 mm
    # flare by 2.5 mm per side. A single pocket opens both shoes to the centre.
    pocket = loft([(33.5,18.7,38.4,1.05,0), (38.5,18.7,38.4,1.05,0),
                   (42,23.7,43.4,3.55,0), (44,23.7,43.4,3.55,0)])
    return cut(base,pocket)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO,format="%(asctime)s %(message)s")
    logging.info("74x56x5 stand; holes D4.5 X±31 Y±22, D8.4 recess depth 1.3")
    logging.info("D64x24 wheel. Shoe seat Z33.5, tool offset +8, side allowance 0.4, guide Z42, clear middle >=27")
    export(stand(),OUT/'stand')
