"""Check the seated nominal local RG2 jaw mesh against both CAD cheek pockets."""

import logging
from pathlib import Path

import numpy as np
from shapely import affinity
from shapely.geometry import MultiPoint

from verify_geometry import project_floor, read_stl


def span_hull(triangles, max_y):
    # Every triangle fragment in the potentially interfering halfspace has its
    # vertices either on the entering STL vertices or on the clipping plane.
    vertices = triangles.reshape(-1, 3)
    points = [vertices[vertices[:, 1] <= max_y][:, [0, 2]]]
    for i in range(3):
        start = triangles[:, i]
        end = triangles[:, (i+1) % 3]
        crossing = (start[:, 1] < max_y) != (end[:, 1] < max_y)
        start, end = start[crossing], end[crossing]
        t = (max_y - start[:, 1]) / (end[:, 1] - start[:, 1])
        points.append((start + (end-start)*t[:,None])[:, [0,2]])
    return MultiPoint(np.vstack(points)).convex_hull


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jaw", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    logging.basicConfig(filename=args.out/"finger_fit.log",level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    logging.info("START nominal seated inner_finger jaw only, mm. Jaw file: %s", args.jaw)
    try:
        body = read_stl(args.out / "rg2_scraper_v5.stl")
        jaw = read_stl(args.jaw) * 1000.0
        face_y = jaw[:, :, 1].max()
        pad_xy = jaw[np.isclose(jaw[:, :, 1],face_y,atol=0.0003)]
        center_x = (pad_xy[:,0].min()+pad_xy[:,0].max())/2
        tip_z = jaw[:,:,2].max()
        jaw[:,:,0] -= center_x
        jaw[:,:,1] = 9.8 + (face_y - jaw[:,:,1])
        jaw[:,:,2] = 35 + (tip_z - jaw[:,:,2])
        logging.info("Registration: pad center x %.4f, most distal z %.4f, pad face y %.4f. Positive seat at +9.8, mirror for negative jaw.", center_x,tip_z,face_y)
        assert jaw[:,:,2].min() >= 34.9999 and jaw[:,:,1].min() >= 9.7999
        # Above the jaws' lowest z, both cheek lands are part of the prismatic
        # handle. Check all scraper vertices and edge crossings that reach z=35.
        np.testing.assert_array_less(np.abs(body[body[:,:,2] >= 31][:,1]), 11.8001)
        jaw_region = span_hull(jaw,11.8)
        for sign in [-1,1]:
            floor = project_floor(body,sign*9.8)
            outline = affinity.scale(jaw_region,xfact=sign,yfact=1,origin=(0,0))
            assert floor.contains(outline)
            clearance = floor.boundary.distance(outline)
            logging.info("side=%+d; nominal all jaw material between seating face and outer cheek inside floor polygon. min outline separation=%.4f mm; distal z=35; stem starts at z=31",sign,clearance)
            for delta_x, delta_z, angle in [(0.15,0.15,0.0),(-0.15,-0.15,0.0),(0,0,1.0),(0,0,2.0)]:
                test = affinity.rotate(outline,angle,origin=(0,49.9))
                test = affinity.translate(test,xoff=delta_x,yoff=delta_z)
                fits = floor.contains(test)
                logging.info("side=%+d; projection perturbation x=%+.2f, z=%+.2f, in-plane yaw=%+.1f deg, fits=%s, separation=%.4f mm",sign,delta_x,delta_z,angle,fits,floor.boundary.distance(test))
        logging.info("PASS fixed seated jaw mesh; no modeled overlap except intended face contact. Does not cover rubber compression, finger closing trajectory, other robot links, or fixture.")
    except Exception:
        logging.exception("FAIL")
        raise
    finally:
        logging.info("END")


if __name__ == "__main__":
    main()
