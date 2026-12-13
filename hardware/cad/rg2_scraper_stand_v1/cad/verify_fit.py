"""Check the v1 stand and seated scraper directly from the two STL files (mm)."""
import argparse
import logging
from pathlib import Path
import sys

sys.dont_write_bytecode = True
CAD = Path(__file__).resolve().parent


def hits(mesh, axis, point):
    """Intersect a line parallel to axis with each triangle using barycentric coordinates."""
    import numpy as np

    i, j = (axis + 1) % 3, (axis + 2) % 3
    a, b, c = mesh.transpose(1, 0, 2)
    u, v, d = b - a, c - a, point - a
    det = u[:, i]*v[:, j] - u[:, j]*v[:, i]
    live = np.abs(det) > 1e-10
    a, u, v, d, det = a[live], u[live], v[live], d[live], det[live]
    t = (d[:, i]*v[:, j] - d[:, j]*v[:, i]) / det
    s = (u[:, i]*d[:, j] - u[:, j]*d[:, i]) / det
    inside = (t >= -1e-8) & (s >= -1e-8) & (s+t <= 1.00000001)
    return (a[:, axis] + t*u[:, axis] + s*v[:, axis])[inside]


def verify():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=CAD.parent/"reference/rg2_scraper_v1")
    parser.add_argument("--stand", type=Path, default=CAD/"rg2_scraper_stand_v1.stl")
    args = parser.parse_args()
    logging.info("Inputs %s, scraper z +7.5 mm, dimensional tolerance 0.001 mm", args)
    sys.path.insert(0, str(args.source))
    import numpy as np
    from verify_geometry import read_stl, topology, require

    stand = read_stl(args.stand)
    tool = read_stl(args.source/"out/rg2_scraper_v1.stl") + [0, 0, 7.5]
    for name, part, bounds in [
        ("stand", stand, [[-28, -47, 0], [28, 47, 35]]),
        ("seated scraper", tool, [[-14, -37.5, 7.5], [14, 37.5, 76.5]]),
    ]:
        report = topology(part)
        logging.info("%s, closed and consistently oriented: %s", name, report)
        np.testing.assert_allclose([report["min_mm"], report["max_mm"]], bounds, atol=0.001)

    def gaps(axis, point):
        dock, blade = (hits(part, axis, point) for part in (stand, tool))
        return [float(min(side*dock[side*dock > 0]) - max(side*blade)) for side in (-1, 1)]

    for y in (-35, -15, 0, 15, 35):
        gap = hits(tool, 2, [0, y, 0]).min() - hits(stand, 2, [0, y, 0]).max()
        logging.info("x=0 y=%g: vertical gap under edge %.5f mm", y, gap)
        np.testing.assert_allclose(gap, 2.5, atol=0.001)
    for z in (10, 12):
        ends = gaps(1, [0, 0, z])
        logging.info("x=0 z=%g: end gaps -Y / +Y %.5f / %.5f mm", z, *ends)
        np.testing.assert_allclose(ends, 0.6, atol=0.001)
    for y in (-12, 12):
        x = [gaps(0, [0, y, z]) for z in (10, 17, 24, 30, 32)]
        logging.info("y=%g z=10,17,24,30,32: gaps -X / +X mm: %s", y, np.round(x, 5).tolist())
        require(np.min(x[:3]) > 0, "Unexpected contact below the saddle")
        np.testing.assert_allclose(x[3:], 0, atol=0.001)
    logging.info("PASS sampled sections only. Nominal X seat contact; check printed fit and seating height.")


if __name__ == "__main__":
    log = CAD.parent/"logs/mesh.log"
    log.parent.mkdir(exist_ok=True)
    logging.basicConfig(filename=log, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.info("START v1 STL check")
    try:
        verify()
    except BaseException:
        logging.exception("Verification aborted")
        raise
    finally:
        logging.info("END v1 STL check")
