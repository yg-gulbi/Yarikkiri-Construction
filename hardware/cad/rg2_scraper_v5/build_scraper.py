"""Build the RG2 grip coupon and scraper as millimetre STEP solids and binary STLs."""

import argparse
import logging
import math
from dataclasses import asdict, dataclass
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.GC import GC_MakeArcOfCircle
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader, STEPControl_Writer
from OCP.StlAPI import StlAPI_Writer
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.gp import gp_Pnt


@dataclass(frozen=True)
class Dimensions:
    blade_width: float = 75.0
    blade_thickness_at_7: float = 4.5
    seated_tip_to_edge: float = 35.0
    pad_width: float = 20.2
    pad_length: float = 29.8
    pad_back_radius: float = 2.0
    outline_clearance: float = 0.6
    pocket_depth: float = 2.0
    entry_chamfer: float = 0.3
    grip_radius: float = 1.5
    stem_base_x: float = 28.0
    stem_x: float = 30.0
    stem_base_y: float = 22.0
    seat_gap: float = 19.6
    margin_below_tip: float = 4.0
    margin_above_pocket: float = 3.6
    lateral_extra: float = 0.4
    top_lead_slope: float = 0.25

    @property
    def stem_y(self):
        return self.seat_gap + 2 * self.pocket_depth

    @property
    def stem_base(self):
        return self.seated_tip_to_edge - self.margin_below_tip

    @property
    def stem_top(self):
        return self.seated_tip_to_edge + self.pad_length + self.outline_clearance + self.margin_above_pocket


class Profile:
    """A closed profile made of explicit line segments and three-point circular arcs."""

    def __init__(self, point_at, start):
        self.point_at = point_at
        self.wire = BRepBuilderAPI_MakeWire()
        self.current = point_at(*start)

    def line(self, end):
        point = self.point_at(*end)
        self.wire.Add(BRepBuilderAPI_MakeEdge(self.current, point).Edge())
        self.current = point

    def arc(self, mid, end):
        point = self.point_at(*end)
        curve = GC_MakeArcOfCircle(self.current, self.point_at(*mid), point).Value()
        self.wire.Add(BRepBuilderAPI_MakeEdge(curve).Edge())
        self.current = point


def section(z, x_size, y_size, r):
    """Rounded XY section. All stations have the same eight edges in the same order."""
    x, y = x_size / 2, y_size / 2
    q = r / math.sqrt(2)
    path = Profile(lambda u, v: gp_Pnt(u, v, z), (x - r, y))
    path.line((-x + r, y))
    path.arc((-x+r-q, y-r+q), (-x, y-r))
    path.line((-x, -y+r))
    path.arc((-x+r-q, -y+r-q), (-x+r, -y))
    path.line((x-r, -y))
    path.arc((x-r+q, -y+r-q), (x, -y+r))
    path.line((x, y-r))
    path.arc((x-r+q, y-r+q), (x-r, y))
    return path.wire.Wire()


def pocket_wire(d, y, tip_z, extra):
    clearance = d.outline_clearance + extra
    nose_radius = d.pad_width / 2 + clearance
    rear_radius = d.pad_back_radius + clearance
    bottom = tip_z - clearance
    lift = min(d.pocket_depth, max(0., abs(y)-d.seat_gap/2)) * d.top_lead_slope
    top = tip_z + d.pad_length + clearance + lift
    center = bottom + nose_radius
    x = nose_radius + d.lateral_extra
    q = rear_radius / math.sqrt(2)
    path = Profile(lambda u, v: gp_Pnt(u, y, v), (-x, center))
    # Extend the nose laterally without moving its lowest point.
    half = d.lateral_extra
    r45 = nose_radius / math.sqrt(2)
    path.arc((-half-r45, center-r45), (-half,bottom))
    path.line((half,bottom))
    path.arc((half+r45, center-r45), (x,center))
    path.line((x, top-rear_radius))
    path.arc((x-rear_radius+q, top-rear_radius+q), (x-rear_radius, top))
    path.line((-x+rear_radius, top))
    path.arc((-x+rear_radius-q, top-rear_radius+q), (-x, top-rear_radius))
    path.line((-x, center))
    return path.wire.Wire()


def make_pocket(d, side, tip_z):
    """Keep a straight seating wall and flare the entry to guide the finger pad."""
    cheek = d.stem_y / 2
    cutter = BRepOffsetAPI_ThruSections(True, True, 1e-6)
    cutter.CheckCompatibility(False)
    for y, extra in [(cheek-d.pocket_depth, 0), (cheek-d.entry_chamfer, 0),
                     (cheek, d.entry_chamfer), (cheek+1, d.entry_chamfer)]:
        cutter.AddWire(pocket_wire(d, side*y, tip_z, extra))
    cutter.Build()
    if not cutter.IsDone():
        raise RuntimeError("Pocket cutter loft failed")
    return cutter.Shape()


def build(d, coupon=False):
    # The coupon is the identical stem translated so that its base is on Z=0.
    offset = d.stem_base if coupon else 0.0
    if d.stem_base <= 20 or d.stem_x <= d.pad_width + 2*d.outline_clearance:
        raise ValueError("The stem needs clearance above the blade and side walls around the pockets")
    stations = [] if coupon else [
        (0.0, 1.8, d.blade_width, 0.6),
        (1.4, 3.2, d.blade_width, 1.0),
        (7.0, d.blade_thickness_at_7, d.blade_width, 1.2),
        (13.0, 6.8, d.blade_width, 1.8),
        (20.0, 9.6, 0.79 * d.blade_width, 2.2),
    ]
    stations.extend([(d.stem_base, d.stem_base_x, d.stem_base_y, 2.5),
                     (d.stem_base + 3.0, d.stem_x, d.stem_y, d.grip_radius),
                     (d.stem_top, d.stem_x, d.stem_y, d.grip_radius)])
    loft = BRepOffsetAPI_ThruSections(True, True, 1e-6)
    loft.CheckCompatibility(False)
    for z, size_x, size_y, r in stations:
        loft.AddWire(section(z-offset, size_x, size_y, r))
    loft.Build()
    if not loft.IsDone():
        raise RuntimeError("Body loft failed")
    body = loft.Shape()
    for side in (-1, 1):
        cut = BRepAlgoAPI_Cut(body, make_pocket(d, side, d.seated_tip_to_edge-offset))
        if not cut.IsDone():
            raise RuntimeError("Pocket cut failed")
        body = cut.Shape()
    return body


def check_solid(shape):
    explorer = TopExp_Explorer(shape, TopAbs_SOLID)
    count = 0
    while explorer.More():
        count += 1
        explorer.Next()
    if count != 1 or not BRepCheck_Analyzer(shape).IsValid():
        raise ValueError(f"Expected one valid solid, found {count}")
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    if props.Mass() <= 0:
        raise ValueError("Nonpositive solid volume")
    return props.Mass()


def export(shape, stem):
    volume = check_solid(shape)
    step = str(stem.with_suffix(".step"))
    writer = STEPControl_Writer()
    if writer.Transfer(shape, STEPControl_AsIs) != IFSelect_RetDone or writer.Write(step) != IFSelect_RetDone:
        raise RuntimeError("STEP write failed")
    reader = STEPControl_Reader()
    if reader.ReadFile(step) != IFSelect_RetDone or reader.TransferRoots() != 1:
        raise RuntimeError("STEP readback failed")
    roundtrip = check_solid(reader.OneShape())
    if not math.isclose(volume, roundtrip, rel_tol=1e-6):
        raise RuntimeError(f"STEP volume changed from {volume} to {roundtrip}")
    mesh = BRepMesh_IncrementalMesh(shape, 0.025, False, 0.09, False)
    if not mesh.IsDone():
        raise RuntimeError("Shape tessellation failed")
    stl = StlAPI_Writer()
    stl.ASCIIMode = False
    if not stl.Write(shape, str(stem.with_suffix(".stl"))):
        raise RuntimeError("STL write failed")
    logging.info("%s STEP readback valid; volume %.3f mm3; STL written", stem.name, roundtrip)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).parent / "out")
    parser.add_argument("--tip-to-edge", type=float, default=Dimensions.seated_tip_to_edge)
    parser.add_argument("--pocket-depth", type=float, default=Dimensions.pocket_depth)
    parser.add_argument("--clearance", type=float, default=Dimensions.outline_clearance)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    logging.basicConfig(filename=args.output / "build.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    logging.info("Starting build")
    try:
        d = Dimensions(seated_tip_to_edge=args.tip_to_edge, pocket_depth=args.pocket_depth,
                       outline_clearance=args.clearance)
        logging.info("Dimensions (mm): %s", asdict(d))
        if not (0 < d.entry_chamfer < d.pocket_depth < d.stem_y/2) or d.outline_clearance < 0:
            raise ValueError("Invalid pocket depth or outline clearance")
        for tag, coupon in [("rg2_grip_coupon_v5", True), ("rg2_scraper_v5", False)]:
            export(build(d, coupon), args.output / tag)
    except Exception:
        logging.exception("Build failed")
        raise
    logging.info("Build complete")


if __name__ == "__main__":
    main()
