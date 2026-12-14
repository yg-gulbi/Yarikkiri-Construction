"""Offline D64 dock and upright RG2 check. Coordinates relative to roller bottom, mm."""
from datetime import datetime
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parents[1]
V5 = ROOT.parent / 'rg2_scraper_v5'
sys.path.insert(0, str(V5))
STEM_Z, TIP_Z, TOP_Z, DOCK_DZ = 71., 75., 109., 8.


def check():
    import numpy as np
    from shapely import affinity
    from shapely.geometry import Polygon, box
    from scipy.spatial import ConvexHull
    from verify_geometry import read_stl, project_floor
    from finger_fit import span_hull

    meshes = ROOT.parents[1] / 'ws_dsr/src/onrobot-ros2/onrobot_rg_description/meshes/rg2/visual'
    print('D64 upright, mm; dock offset', DOCK_DZ, 'stem/tip/top', STEM_Z,TIP_Z,TOP_Z,
          'closing axis Y, pad gap 32 to 19.6; project meshes', meshes)
    def mesh(name):
        return 1000 * read_stl(meshes / (name + '.stl'))

    stand = read_stl(ROOT/'cad/stand.stl')
    top = stand[:, :, 2].max()
    assert abs(top-42) < .001
    ref = read_stl(V5/'out/rg2_scraper_v5.stl') + [0,0,STEM_Z-31]
    path = ROOT/'cad/fork.stl'
    part = read_stl(path)
    print('Handle geometry:',path)
    fork_width = np.ptp(part[:,:,1])
    roller = read_stl(ROOT/'cad/roller63.stl')
    assert abs(np.ptp(roller[:,:,0])-64)<.001
    print('Fork and roller Y spans, mm:',fork_width,np.ptp(roller[:,:,1]))
    assert abs(fork_width-37.6)<.001 and abs(np.ptp(roller[:,:,1])-24)<.001
    # The enlarged fork can be wider than the open pad gap below the hand.
    # Bound whole triangles, including the transition to the V5 handle.
    wide_faces = part[np.abs(part[:,:,1]).max(axis=1)>11.801]
    wide_z = wide_faces[:,:,2].max()
    print('Wide fork Z upper bound',wide_z,'mm, nominal gap below fingertip',TIP_Z-wide_z)
    assert wide_z < TIP_Z
    assert abs(part[:,:,2].max()-TOP_Z)<.001
    part = part[part[:,:,2].max(axis=1)>STEM_Z]
    assert np.max(abs(part[part[:,:,2] >= STEM_Z][:,1])) < 11.801
    finger = mesh('inner_finger')
    yf = finger[:,:,1].max()
    zf = finger[:,:,2].max()
    finger[:,:,1] = 9.8 + yf - finger[:,:,1]
    finger[:,:,2] = TIP_Z + zf - finger[:,:,2]
    length = np.hypot(39.592,38.177)
    def ext(w):
        return np.sqrt(length**2-(w/2+yf-17.178)**2)

    widths = np.linspace(19.6,32,621)
    rise = ext(19.6)-ext(widths)
    print('Fixed base referenced to final closure; open tip rise %.5f, rise at gap 23.6 %.5f' %
          (rise[-1], rise[200]))
    seated_gap = finger[:,:,2].min()+DOCK_DZ-top
    print('Z clearance to stand top, closed %.5f, open %.5f, minimum %.5f; open side margin %.5f' %
          (seated_gap,seated_gap+rise[-1],seated_gap+min(rise),16-11.8))
    assert min(rise)+seated_gap > 0
    # Conservatively bound all the jaw material potentially entering the pocket
    # by the convex hull of both extremes of the vertical travel over that range.
    hull = span_hull(finger,11.80001)
    for side in (-1,1):
        pocket = project_floor(part,side*9.8)
        assert pocket.hausdorff_distance(project_floor(ref,side*9.8)) < .01
        jaw = affinity.scale(hull,xfact=side,yfact=1,origin=(0,0))
        for mode,offsets in [('fixed_base',rise[:201]),('ideal_tip_compensation',[0.])]:
            low = affinity.translate(jaw,yoff=min(offsets))
            high = affinity.translate(jaw,yoff=max(offsets))
            envelope = low.union(high).convex_hull
            print(mode,'side',side,'pocket outline clearance lower bound',envelope.distance(pocket.boundary))
            assert pocket.contains(envelope)
        pad = affinity.scale(project_floor(finger,9.8),xfact=side,yfact=1,origin=(0,0))
        assert pocket.contains(pad)
        print('Side',side,'seated contact area',pad.area,'mm2, pocket',pocket.area,
              'mm2; if tip aligned at open then fixed base, pad area outside pocket on closing',
              affinity.translate(pad,yoff=-rise[-1]).difference(pocket).area,'mm2')
    # Both symmetric links checked by projection onto YZ. Lifting from this
    # position can only increase separation from the downward-extended box.
    q = np.arctan2(39.592,38.177)-np.arcsin((widths/2+yf-17.178)/length)
    assert q.min() > -.558505 and q.max() < .785398
    base = TIP_Z + zf + 125.797 + ext(19.6)
    print('Angles in rad',q.min(),q.max(),'step 0.02 mm')
    base_gap = base-max(rise)-mesh('base_link')[:,:,2].max()-TOP_Z
    print('Base vertical clearance minimum',base_gap)
    assert base_gap > 0
    gripper_z = min(base_gap + TOP_Z, finger[:,:,2].min())
    for name,y0,z0 in [('outer_knuckle',17.178,125.797),('inner_knuckle',7.678,142.297)]:
        yz = mesh(name).reshape(-1,3)[:,1:]
        outline = yz[ConvexHull(yz).vertices]
        gap, vertical = np.inf,np.inf
        for angle,dz in zip(q,rise):
            c,s = np.cos(angle),np.sin(angle)
            p = outline @ np.array([[-c,s],[-s,-c]])+[y0,base-z0-dz]
            gap = min(gap,Polygon(p).distance(box(-11.801,-DOCK_DZ,11.801,TOP_Z)))
            vertical = min(vertical,p[:,1].min()+DOCK_DZ-top)
            gripper_z = min(gripper_z,p[:,1].min())
        print(name,'both modes, sampled YZ clearance to upper stem and vertical cradle clearance',gap,vertical)
        assert min(gap,vertical) > 0
    # The seven RG2 pieces are symmetric in Z. With vertical orientation, a
    # lateral translation does not reduce any link's clearance to a wall top.
    print('Seven RG2 pieces: minimum height above roller bottom %.4f mm' % gripper_z)
    assert gripper_z >= TIP_Z-.001
    print('Y offsets -17, 0, 17 mm. Upright RG2 only; excludes fork/shaft, robot arm and tilt.')
    print('E19 modeling cases, wall tops not surveyed. ASSUME roller bottom at or above BASE Z6.2.')
    for wall_z in (21.9,25.4,31.2):
        margin = 6.2+gripper_z-wall_z
        print('Wall top BASE Z%.1f, minimum RG2 vertical clearance %.3f mm' % (wall_z,margin))
        assert margin > 0
    print('A stationary 0.4 mm Y offset gives first touch at 20.4 mm opening, opposite gap 0.8 mm.')
    print('PASS D64 fork.',
          'No self-centering, actuation, compliance, retention or calibration verified.')


if __name__ == '__main__':
    with (ROOT/'logs/check_pick.log').open('a',encoding='utf-8') as output:
        sys.stdout = sys.stderr = output
        print('START',datetime.now().astimezone().isoformat(),sys.argv,flush=True)
        try:
            check()
        except Exception:
            traceback.print_exc()
            print('FAIL')
            raise SystemExit(1)
        finally:
            print('END',datetime.now().astimezone().isoformat())
