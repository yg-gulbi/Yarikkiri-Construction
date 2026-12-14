"""Project RG2 visual meshes at the nominal V5 grasp, in world millimetres."""
from math import asin, atan2, cos, hypot, radians, sin
from pathlib import Path

import bpy
import numpy as np


_STL = (Path(__file__).resolve().parents[3] /
        "ws_dsr/src/onrobot-ros2/onrobot_rg_description/meshes/rg2/visual")


def _read(name):
    # Binary STL, metres. Merge only exact duplicates to preserve the pad outline.
    dtype = [("normal", "<f4", 3), ("points", "<f4", (3, 3)), ("attr", "<u2")]
    triangles = np.fromfile(_STL / (name + ".stl"), dtype=dtype, offset=84)
    points, ids = np.unique(triangles["points"].reshape(-1, 3), axis=0, return_inverse=True)
    return points.astype(float) * 1000, ids.reshape(-1, 3).tolist()


def build_gripper(collection, light, dark, metal) -> list[bpy.types.Object]:
    """Return seven static links. No imports via operators or scene changes."""
    objects = []

    def add(name, points, faces, material):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(points.tolist(), [], faces)
        mesh.update()
        mesh.shade_smooth()
        mesh.set_sharp_from_angle(angle=radians(35))
        mesh.materials.append(material)
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        objects.append(obj)

    finger, finger_faces = _read("inner_finger")
    # As in rg2_scraper_v5/grasp/grasp_check.py, retain the STL's X offsets.
    yc = 9.8 + finger[:, 1].max()
    zc = 75.0 + finger[:, 2].max()
    length = hypot(39.592, 38.177)
    q = atan2(39.592, 38.177) - asin((yc - 17.178) / length)
    base_z = zc + 125.797 + length * cos(atan2(39.592, 38.177) - q)
    base, faces = _read("base_link")
    add("RG2.base_link", base * [1, -1, -1] + [0, 0, base_z], faces, light)

    # onrobot_rg2_model_macro.xacro: both bars rotate by -q, finger by +q.
    # Rotate the assembly by pi about X into the tool frame, then mirror jaws
    # by a half-turn about Z. All transforms preserve triangle winding.
    rotation = np.array([[1, 0, 0], [0, cos(q), sin(q)], [0, -sin(q), cos(q)]])
    sides = ((1, "left"), (-1, "right"))
    for name, y0, z0, material in (("outer_knuckle", 17.178, 125.797, light),
                                    ("inner_knuckle", 7.678, 142.297, metal)):
        raw, faces = _read(name)
        pts = raw @ rotation.T + [0, -y0, z0]
        for s, side in sides:
            add(f"RG2.{side}_{name}", pts * [s, -s, -1] + [0, 0, base_z], faces, material)
    for s, side in sides:
        pts = finger * [s, -s, -1] + [0, s * yc, zc]
        add(f"RG2.{side}_inner_finger", pts, finger_faces, dark)
    return objects
