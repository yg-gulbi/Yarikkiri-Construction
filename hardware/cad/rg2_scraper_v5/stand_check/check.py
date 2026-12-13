"""Compare stand v1 and scraper v5 in their nominal, upright fit. Units: mm."""
import hashlib
import logging
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
CAD = HERE.parents[1] / "rg2_scraper_stand_v1" / "cad"
DOCK = CAD / "rg2_scraper_stand_v1"
TOOL = HERE.parent / "out" / "rg2_scraper_v5"
PREV = HERE.parents[1] / "rg2_scraper_v3" / "out" / "rg2_scraper_v3"
sys.path[:0] = [str(CAD), str(CAD.parent / "reference/rg2_scraper_v1")]
sys.dont_write_bytecode = True


def verify():
    import numpy as np
    from assembly import BRepAlgoAPI_Common, check, properties, read, location, TIP, HEIGHT
    from verify_fit import hits
    from verify_geometry import read_stl, topology
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt

    logging.info("tip Z %.3f, stand height %.3f, no rotation, gap tolerance 0.001 mm, overlap tolerance 1e-5 mm^3", TIP, HEIGHT)
    for stem in (DOCK, TOOL, PREV):
        for suffix in (".step", ".stl"):
            path = stem.with_suffix(suffix)
            logging.info("%s SHA-256 %s", path, hashlib.sha256(path.read_bytes()).hexdigest())
    dock, tool = (read(stem.with_suffix(".step"), 1)[0] for stem in (DOCK, TOOL))
    previous, = read(PREV.with_suffix(".step"), 1)

    # Entire region reachable by the stand, at nominal seating or any positive lift.
    limit = HEIGHT - TIP
    box = BRepPrimAPI_MakeBox(gp_Pnt(-50, -50, -1), gp_Pnt(50, 50, limit)).Shape()
    def common(a, b):
        op = BRepAlgoAPI_Common(a,b)
        check(op.IsDone(), "STEP comparison failed")
        return op.Shape()
    old, new = [common(s,box) for s in (previous,tool)]
    v3, v5, shared = [properties(s)[0] for s in (old,new,common(old,new))]
    logging.info("STEP h <= %.3f mm, volumes v3=%.8f v5=%.8f shared=%.8f symmetric difference=%.9f mm^3",
                 limit,v3,v5,shared,abs(v3-shared)+abs(v5-shared))
    check(shared > 0 and abs(v3-shared)+abs(v5-shared) < 1e-5, "STEP stand region changed")

    def overlap(y, dz):
        op = BRepAlgoAPI_Common(dock, tool.Moved(location(y, TIP + dz)))
        check(op.IsDone(), "STEP common failed")
        volume = abs(properties(op.Shape())[0])
        logging.info("dy=%+.3f lift=%+.3f overlap=%.8f mm^3", y, dz, volume)
        return volume

    for dz in (0, .05, .25, .5, 1, 2, 4, 8, 12, 18, 24, HEIGHT-TIP, 30):
        check(overlap(0, dz) < 1e-5, "Nominal overlap")
    for sign in (-1, 1):
        check(overlap(sign*.59, 0) < 1e-5, "End clearance")
        check(overlap(sign*.7, 0) > .001, "Expected end stop")
    check(overlap(0, -.2) > .001, "Expected shoulder stop")

    stand = read_stl(DOCK.with_suffix(".stl"))
    seated = read_stl(TOOL.with_suffix(".stl")) + [0, 0, TIP]
    for mesh in (stand, seated):
        logging.info("STL %s", topology(mesh))
    prev_seated = read_stl(PREV.with_suffix(".stl")) + [0,0,TIP]
    for y in (-12,12):
        for h in (21,21.5,22,23,24,25,26,26.5,27.5):
            p = [0,y,TIP+h]
            a = hits(stand,0,p)
            def gap(mesh):
                b = hits(mesh,0,p)
                return np.array([min(s*a[s*a>0]) - max(s*b) for s in (-1,1)])
            old_gap, new_gap = gap(prev_seated), gap(seated)
            logging.info("Y=%+d h=%.1f gaps -X/+X v3=%.6f/%.6f v5=%.6f/%.6f mm", y,h,*old_gap,*new_gap)
            np.testing.assert_allclose(old_gap,new_gap,atol=.001)
            if 21.5 <= h <= 26:
                np.testing.assert_allclose(new_gap,0,atol=.001)
            else:
                check(min(new_gap) > .001, "Unexpected outer contact")

    def gaps(axis, point):
        a, b = (hits(part, axis, point) for part in (stand, seated))
        return [float(min(s*a[s*a > 0]) - max(s*b)) for s in (-1, 1)]

    for y in (-35, -15, 0, 15, 35):
        gap = hits(seated, 2, [0,y,0]).min() - hits(stand, 2, [0,y,0]).max()
        logging.info("Y=%d vertical clearance %.5f mm", y, gap)
        np.testing.assert_allclose(gap, 2.5, atol=.001)
    for z in (10, 12):
        ends = gaps(1, [0,0,z])
        logging.info("Z=%d end gaps -Y/+Y %.5f/%.5f mm", z, *ends)
        np.testing.assert_allclose(ends, .6, atol=.001)
    # The slot half-width stays 3.2 mm through h=8, then grows to 4.5 at h=13.
    for h, half_slot, thickness in [(7,3.2,4.5), (8,3.2,4.5+(6.8-4.5)/6), (13,4.5,6.8)]:
        for y in (-21,-18,-12,-8,8,12,18,21):
            section = [0,y,TIP+h]
            blade = hits(seated, 0, section)
            clearance = gaps(0, section)
            logging.info("h=%d Z=%.1f Y=%+d thickness %.5f gaps -X/+X %.5f/%.5f mm",
                         h, TIP+h, y, np.ptp(blade), *clearance)
            np.testing.assert_allclose(np.ptp(blade), thickness, atol=.001)
            np.testing.assert_allclose(clearance, half_slot-thickness/2, atol=.001)
    for y in (-12,12):
        x = [gaps(0, [0,y,z]) for z in (10,17,24,30,32)]
        logging.info("Y=%d Z=10,17,24,30,32, gaps -X/+X mm %s", y, np.round(x,5).tolist())
        check(np.min(x[:3]) > 0, "Unexpected contact below saddle")
        np.testing.assert_allclose(x[3:], 0, atol=.001)
    logging.info("PASS sampled CAD seating, 13 lift positions and offset checks. Physical fit and robot motions untested.")


if __name__ == "__main__":
    logging.basicConfig(filename=HERE/"fit.log", level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.info("START stand v1 and scraper v5 | %s", sys.executable)
    try:
        verify()
    except BaseException:
        logging.exception("FAIL")
        raise
    finally:
        logging.info("END stand v1 and scraper v5")
