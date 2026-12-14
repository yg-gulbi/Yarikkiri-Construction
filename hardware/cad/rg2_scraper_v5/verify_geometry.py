"""Independent STL checks for the RG2 scraper prototype. Units are millimetres."""

import argparse
import json
import re
import struct
import sys
import traceback
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union


def timestamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_stl(path):
    data = path.read_bytes()
    if len(data) >= 84:
        count = struct.unpack_from("<I", data, 80)[0]
        if 84 + count * 50 == len(data):
            dtype = np.dtype([("normal", "<f4", 3), ("vertices", "<f4", (3, 3)), ("attr", "<u2")])
            return np.frombuffer(data, dtype=dtype, offset=84)["vertices"].astype(float)
    vertices = re.findall(rb"\bvertex\s+(\S+)\s+(\S+)\s+(\S+)", data)
    require(vertices and len(vertices) % 3 == 0, f"Cannot read STL triangles from {path}")
    return np.array(vertices, dtype=float).reshape(-1, 3, 3)


def connected(graph):
    first = next(iter(graph))
    visited = {first}
    queue = [first]
    while queue:
        for adjacent in graph[queue.pop()]:
            if adjacent not in visited:
                visited.add(adjacent)
                queue.append(adjacent)
    return len(visited) == len(graph)


def topology(triangles):
    require(np.isfinite(triangles).all(), "Non-finite coordinates")
    vertices, faces = np.unique(np.round(triangles.reshape(-1, 3), 5), axis=0, return_inverse=True)
    faces = faces.reshape(-1, 3)
    cross = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    require(np.min(np.linalg.norm(cross, axis=1)) > 1e-10, "Degenerate triangle")
    require(len(set(map(tuple, np.sort(faces, axis=1)))) == len(faces), "Duplicate face")
    edges = defaultdict(list)
    links = defaultdict(lambda: defaultdict(set))
    for face_id, (a, b, c) in enumerate(faces):
        for v, w, other in [(a, b, c), (b, c, a), (c, a, b)]:
            edges[(min(v, w), max(v, w))].append((face_id, v < w))
            links[v][w].add(other)
            links[v][other].add(w)
    faces_graph = defaultdict(set)
    for pair, uses in edges.items():
        require(len(uses) == 2, f"Nonmanifold or open edge: {pair}")
        (f, direction1), (g, direction2) = uses
        require(direction1 != direction2, f"Inconsistent orientation at edge {pair}")
        faces_graph[f].add(g)
        faces_graph[g].add(f)
    require(connected(faces_graph), "Multiple shells or disconnected faces")
    for vertex, link in links.items():
        require(all(len(adjacent) == 2 for adjacent in link.values()) and connected(link),
                f"Vertex {vertex} does not have a single closed fan")
    volume = np.einsum("ij,ij->", triangles[:, 0], np.cross(triangles[:, 1], triangles[:, 2])) / 6
    require(volume > 0, "Nonpositive oriented volume")
    return {"triangles": len(faces), "edges": len(edges), "vertices": len(vertices),
            "shells": 1, "volume_mm3": round(float(volume), 3),
            "min_mm": vertices.min(axis=0).tolist(), "max_mm": vertices.max(axis=0).tolist()}


def project_floor(triangles, position, tolerance=0.0003):
    coplanar = np.max(np.abs(triangles[:, :, 1] - position), axis=1) < tolerance
    require(coplanar.any(), f"No floor triangles at y={position}")
    mesh_faces = [Polygon(np.round(t[:, (0, 2)], 5)) for t in triangles[coplanar]]
    geom = unary_union(mesh_faces)
    require(geom.geom_type == "Polygon" and geom.is_valid and not geom.interiors,
            f"Expected a single unbroken pocket floor at y={position}")
    return geom


def section_pocket(triangles, position, inside_point):
    # Sample strictly between floor and mouth at y values that miss extrusion vertices.
    min_y, max_y = triangles[:, :, 1].min(axis=1), triangles[:, :, 1].max(axis=1)
    section_faces = triangles[(min_y < position) & (max_y > position)]
    lines = []
    for triangle in section_faces:
        points = []
        for a, b in zip(triangle, np.roll(triangle, -1, axis=0)):
            if (a[1] < position) != (b[1] < position):
                ratio = (position - a[1]) / (b[1] - a[1])
                points.append(np.round((a + ratio * (b - a))[[0, 2]], 4))
        if len(points) == 2 and not np.array_equal(*points):
            lines.append(LineString(points))
    candidates = [p for p in polygonize(lines) if p.covers(inside_point)]
    require(len(candidates) == 1, f"Expected a closed pocket section at y={position}, found {len(candidates)}")
    return candidates[0]


def finger_outline():
    # Local x/z contour, with fingertip midpoint at x=0 and lowest z=35.
    radius, top_radius = 10.1, 2.0
    bottom, top = 35.0, 64.8
    def arc(cx, cz, r, angle1, angle2):
        angles = np.linspace(np.radians(angle1), np.radians(angle2), 121)
        return list(zip(cx + r * np.cos(angles), cz + r * np.sin(angles)))
    pts = (arc(0, bottom + radius, radius, 180, 360)
           + arc(radius - top_radius, top - top_radius, top_radius, 0, 90)
           + arc(-radius + top_radius, top - top_radius, top_radius, 90, 180))
    return Polygon(pts)


def imported_pad(path):
    # The project mesh uses metres and points along local +Z towards the nose.
    triangles = read_stl(path) * 1000
    face = project_floor(triangles, float(triangles[:, :, 1].max()))
    face = affinity.scale(face, xfact=1, yfact=-1, origin=(0, 0))
    left, bottom, right, _ = face.bounds
    return affinity.translate(face, xoff=-(left + right)/2, yoff=35 - bottom)


def same_outline(first, second, context, tolerance=0.035):
    distance = first.boundary.hausdorff_distance(second.boundary)
    require(distance <= tolerance, f"{context}: contour difference {distance:.4f} mm")
    return float(distance)


def validate_pockets(triangles, z_offset, finger):
    floors, details = [], []
    for sign in [-1, 1]:
        floor = project_floor(triangles, sign * 9.8)
        normalized = affinity.translate(floor, yoff=z_offset)
        require(np.allclose(normalized.bounds, (-11.1, 34.4, 11.1, 65.4), atol=0.035),
                f"Unexpected pocket x/z envelope {normalized.bounds}")
        expected = unary_union([affinity.translate(finger,xoff=side*.4) for side in (-1,1)]).convex_hull.buffer(0.6,quad_segs=64)
        def lifted(extra):
            top = np.asarray(expected.exterior.coords).copy()
            top[top[:,1] > 55,1] += extra
            return Polygon(top)
        same_outline(normalized, expected, "Designed D profile")
        require(normalized.contains(finger), "Nominal standard fingertip protrudes outside pocket")
        clearance = normalized.boundary.distance(finger.boundary)
        require(abs(clearance - 0.6) < 0.035, f"Unexpected fit allowance {clearance:.4f}")
        sections = []
        for y in (9.83, 10.173, 10.50, 10.687, 11.10, 11.487, 11.527, 11.627, 11.773):
            section = section_pocket(triangles, sign*y, Point(0, 50-z_offset))
            offset = max(0.0, y - 11.5)
            desired = lifted((y-9.8)*.25).buffer(offset,quad_segs=64)
            same_outline(desired, affinity.translate(section, yoff=z_offset), f"Sidewall or lead-in at y={sign*y}")
            radial = (section.bounds[2] - section.bounds[0])/2 - 11.1
            sections.append({"y_mm": round(sign*y, 3), "radial_opening_mm": round(radial, 4)})
        band = triangles[np.all(np.abs(triangles[:, :, 1] - sign*11.8) < 0.0003, axis=1)]
        require(len(band) > 0, "Missing outer grip land")
        # Check grip cheek exists immediately beside this pocket at its working center.
        cheek = unary_union([Polygon(np.round(t[:, (0,2)], 5)) for t in band])
        require(cheek.covers(Point(11.6, 50-z_offset)), "No supporting land adjacent to the pocket")
        cheek_parts = cheek.geoms if cheek.geom_type == "MultiPolygon" else [cheek]
        openings = [Polygon(r) for part in cheek_parts for r in part.interiors
                    if Polygon(r).covers(Point(0, 50-z_offset))]
        require(len(openings) == 1, "Expected a single closed pocket mouth in the grip face")
        mouth = affinity.translate(openings[0], yoff=z_offset)
        same_outline(lifted(.5).buffer(0.3, quad_segs=64), mouth, "Mouth with 0.30 mm lead-in")
        details.append({"side_y": sign, "floor_y_mm": sign * 9.8, "depth_mm": 2.0,
                        "outline_xz_mm": [round(v, 3) for v in normalized.bounds],
                        "mouth_size_xz_mm": [round(mouth.bounds[i+2]-mouth.bounds[i], 3) for i in (0,1)],
                        "lead_in_cross_sections": sections,
                        "min_nominal_clearance_mm": round(float(clearance), 4)})
        floors.append(normalized)
    same_outline(*floors, "Opposing jaws")
    return floors, details


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path, default=Path(__file__).parent / "out")
    parser.add_argument("--log", type=Path, default=None)
    parser.add_argument("--reference-pad", type=Path, help="Optional original RG2 visual/inner_finger.stl (metres)")
    args = parser.parse_args()
    log = args.log or args.directory / "geometry_check.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as out:
        def record(message):
            print(message, flush=True)
            print(message, file=out, flush=True)
        record(f"START {timestamp()} | directory={args.directory} | units=mm | nominal pad 20.2 x 29.8")
        try:
            checked = []
            finger = finger_outline()
            reference = imported_pad(args.reference_pad) if args.reference_pad else None
            if reference is not None:
                deviation = same_outline(reference, finger, "Project pad vs analytic profile")
                record(f"Reference: {args.reference_pad} | profile deviation {deviation:.4f} mm")
            for name, shift in [("rg2_scraper_v5.stl", 0), ("rg2_grip_coupon_v5.stl", 31)]:
                path = args.directory / name
                triangles = read_stl(path)
                result = topology(triangles)
                low, high = result["min_mm"], result["max_mm"]
                require(abs(low[2]) < 0.001, f"{name} base z is {low[2]}")
                require(np.allclose([low[0],high[0]], [-15,15], atol=0.001), f"Grip width X in {name}")
                if shift == 0:
                    require(np.allclose([low[1],high[1]], [-37.5,37.5], atol=0.001), "Blade width")
                    tip_y = triangles.reshape(-1,3)
                    tip_y = tip_y[np.abs(tip_y[:,2]) < .001,1]
                    require(abs(np.ptp(tip_y)-75) < .001, "Blade working edge width")
                else:
                    require(np.allclose([low[1],high[1]], [-11.8,11.8], atol=0.001), "Coupon width")
                checked.append(validate_pockets(triangles, shift, finger))
                if reference is not None:
                    for floor, details in zip(*checked[-1]):
                        require(floor.contains(reference), "Reference pad exceeds mesh pocket")
                        gap = floor.boundary.distance(reference.boundary)
                        require(abs(gap - 0.6) < 0.035, f"Unexpected project-pad clearance {gap}")
                        details["min_reference_pad_clearance_mm"] = round(float(gap), 4)
                record(json.dumps({"file": name, **result, "pockets":checked[-1][1]}, ensure_ascii=False))
            for full, coupon in zip(checked[0][0], checked[1][0]):
                same_outline(full, coupon, "Full tool vs fit coupon", tolerance=0.005)
            record(f"END {timestamp()} | PASS | solid topology, nominal fingertip fit, identical pocket floors, 0.3 mm lateral bevel with 0.5 mm top ramp")
            return 0
        except Exception:
            record(traceback.format_exc())
            record(f"END {timestamp()} | FAIL")
            return 1


if __name__ == "__main__":
    sys.exit(main())
