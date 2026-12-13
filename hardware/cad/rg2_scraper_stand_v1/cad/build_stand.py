"""Millimetre CAD for rg2_scraper_v1. Reuse its round-section and STEP/STL routines."""
import argparse
import logging
import sys
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeFace
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location

CAD = Path(__file__).resolve().parent
SOURCE = CAD.parent / "reference/rg2_scraper_v1"
BASE_X, BASE_Y, DECK = 56., 94., 5.
TIP, PLAY = 7.5, .6
HEIGHT, WIDTH = TIP + 27.5, 75.


def location(y=0, z=0):
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(0., y, z))
    return TopLoc_Location(t)


def loft(stations):
    # Each row gives z, X width, Y length, corner radius, Y centre.
    from build_scraper import section
    form = BRepOffsetAPI_ThruSections(True, True, 1e-7)
    form.CheckCompatibility(False)
    for z, x, y, r, cy in stations:
        wire = section(z, x, y, r)
        wire.Move(location(cy))
        form.AddWire(wire)
    form.Build()
    return form.Shape()


def prism(profile, along_y=True):
    poly = BRepBuilderAPI_MakePolygon()
    for u, z in profile:
        poly.Add(gp_Pnt(u, -60, z) if along_y else gp_Pnt(-60, u, z))
    poly.Close()
    direction = gp_Vec(0, 120, 0) if along_y else gp_Vec(120, 0, 0)
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(poly.Wire()).Face(), direction).Shape()


def stand():
    x, y = BASE_X, BASE_Y
    body = loft([(0, x-1.2, y-1.2, 7.4, 0), (.6, x, y, 8, 0),
                 (DECK-1, x, y, 8, 0), (DECK, x-2, y-2, 7, 0)])
    # XZ section. Only the band h=21.5..26 matches the scraper shoulders.
    def shoulder(h):
        return 4.8 + (h - 20) * 9.2 / 11
    half = [(3.2, DECK-1), (3.2, TIP+8), (4.5, TIP+13),
            (shoulder(21.5), TIP+21.5), (shoulder(26), TIP+26),
            (12.25, HEIGHT), (13.9, HEIGHT+1)]
    slot = prism(half + [(-x, z) for x, z in reversed(half)])
    for side in (-1, 1):
        # Two open saddles with a clear centre and bevelled lips.
        saddle = loft([(DECK-.5, 43, 25, 5.5, side*17.5),
                       (HEIGHT-.8, 35, 12.8, 3.5, side*12.5),
                       (HEIGHT, 33.4, 11.2, 2.7, side*12.5)])
        body = BRepAlgoAPI_Fuse(body, BRepAlgoAPI_Cut(saddle, slot).Shape()).Shape()
        # End fence with a flared entrance, maintained clear of the cutting edge.
        fence = loft([(DECK-.5, 22, 10, 3.5, side*40),
                      (17.8, 15, 9, 2.5, side*40),
                      (18.5, 13.6, 7.6, 1.8, side*40)])
        p = WIDTH / 2 + PLAY
        relief = prism([(side*u, z) for u,z in [(30,3),(p,3),(p,16),
                                                (p+4,20),(30,20)]], along_y=False)
        body = BRepAlgoAPI_Fuse(body, BRepAlgoAPI_Cut(fence, relief).Shape()).Shape()
    return body


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--out", type=Path, default=CAD)
    opt = parser.parse_args()
    opt.out.mkdir(parents=True, exist_ok=True)
    logs = opt.out.parent / 'logs'
    logs.mkdir(exist_ok=True)
    logging.basicConfig(filename=logs/'build.log', level=logging.INFO,
                        format='%(asctime)s %(levelname)s %(message)s')
    logging.info("START source=%s out=%s mm base=%s/%s deck=%s tip=%s end play=%s height=%s",
                 opt.source, opt.out, BASE_X, BASE_Y, DECK, TIP, PLAY, HEIGHT)
    try:
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(opt.source))
        from build_scraper import export
        export(stand(), opt.out / "rg2_scraper_stand_v1")
    except Exception:
        logging.exception("FAIL")
        raise
    finally:
        logging.info("END")
