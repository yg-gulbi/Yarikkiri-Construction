"""Build C1_docks.blend or independently check an opened file with -- --verify."""
import os, sys, math, traceback, json
from pathlib import Path
import bpy as b
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parents[1]
CAD, WORK = HERE.parent, HERE.parent.parent
FILE = HERE/'C1_docks.blend'
VERIFY = '--verify' in sys.argv
def xy(region):
    d = region['bounds_mm']
    return tuple(d[k] for k in ('x_min','y_min','x_max','y_max'))

def group(name):
    col = b.data.collections.new(name)
    scene.collection.children.link(col)
    return col

materials = {}
def mesh(group, name, verts, faces, color, position=(0,0,0), edge=0):
    data=b.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    data.update()
    obj=b.data.objects.new(name,data)
    group.objects.link(obj)
    obj.location=position
    if color not in materials:
        mat=b.data.materials.new(color)
        mat.diffuse_color=(*colors[color],1)
        materials[color]=mat
    obj.data.materials.append(materials[color])
    if edge:
        bevel=obj.modifiers.new('Round','BEVEL')
        bevel.width=edge
        bevel.segments=3
        bevel.harden_normals=True
    return obj

def prism(col,name,outline,z0,z1,mat,edge=0):
    n=len(outline)
    v=[(x,y,z) for z in (z0,z1) for x,y in outline]
    f=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    f += [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    return mesh(col,name,v,f,mat,edge=edge)

def box(col,name,rect,z0,z1,mat,edge=0):
    x,y,u,v=rect
    return prism(col,name,[(x,y),(u,y),(u,v),(x,v)],z0,z1,mat,edge)

def studs(col,name,centers,z,mat):
    pts, faces=[],[]
    n=24
    for x,y in centers:
        j=len(pts)
        pts.extend((x+4.6*math.cos(math.tau*i/n),y+4.6*math.sin(math.tau*i/n),h)
                   for h in (z-1.7,z) for i in range(n))
        faces.extend([tuple(reversed(range(j,j+n))),tuple(range(j+n,j+2*n))])
        faces.extend((j+i,j+(i+1)%n,j+n+(i+1)%n,j+n+i) for i in range(n))
    mesh(col,name,pts,faces,mat,edge=.16)

def build_map(m):
    plate=group('03   작업판 · 도로')
    walls=group('04   벽')
    rack=group('05   블록 적재대')
    ref=group('06   BASE · 위치 표시')
    box(plate,'작업판',xy(m['board']),0,4.5,'Sage',.65)
    road=xy(m['road'])
    box(plate,'도로',road,6.2,6.38,'Asphalt')
    for i in range(14):
        x=road[0]+17.5+26*i
        y=m['road']['centerline_xy_mm'][0][1]
        box(plate,'차선 %02d'%(i+1),(x,y-1.2,x+12,y+1.2),6.38,6.42,'White')
    for w in m['wall_regions']:
        obj=box(walls,w['id'],xy(w),6.2,29.5,'Mist',.52)
        obj['source']=w['wall_trace']
    centers=list(m['stud_centers_xy_mm'].values())
    studs(plate,'스터드 · 24 × 24',centers,6.2,'Sage')
    atop=[(x,y) for x,y in centers if any(a<x<c and d<y<f for a,d,c,f in map(xy,m['wall_regions']))]
    assert len(atop)==116
    studs(walls,'벽 상단',atop,31.2,'Mist')
    jig=m['storage_rack']['stl_jig']
    for slot in jig['slots']:
        prism(rack,slot['id']+' 블록 예시',slot['block_outline_xy_mm'],4,18,'Birch',.85)
    # Datum only, hidden from renders. No robot/table geometry is implied.
    for name,points,mat in [('BASE +X',[(0,-1.5),(42,-1.5),(42,-6),(55,0),(42,6),(42,1.5),(0,1.5)],'X'),
                            ('BASE +Y',[(1.5,2),(1.5,42),(6,42),(0,55),(-6,42),(-1.5,42),(-1.5,2)],'Y')]:
        obj=prism(ref,name,points,0,.3,mat)
        obj.hide_render=True
    return [group('01   롤러 Ø64 · V6'),group('02   스크래퍼 · V5'),rack]

def bounds(obj):
    v=np.asarray([obj.matrix_world@Vector(p) for p in obj.bound_box])
    return np.r_[v.min(0),v.max(0)]

def stl(index,name,source,location,mat):
    print('STL',name,source.name,location,flush=True)
    dt=[('n','<f4',3),('p','<f4',(3,3)),('attr','<u2')]
    raw=np.fromfile(source,dtype=dt,offset=84)['p'].reshape(-1,3)
    vertices,idx=np.unique(raw,axis=0,return_inverse=True)
    rot=-math.pi/2 if index==2 else 0
    if index==2:
        location=(*location,-float(vertices[:,2].min()))
    if VERIFY:
        obj=scene.objects[name]
        co=np.empty(len(obj.data.vertices)*3,dtype=np.float32)
        obj.data.vertices.foreach_get('co',co)
        assert np.array_equal(co.reshape(-1,3),vertices)
        assert len(obj.data.polygons)*3==len(raw)
        assert np.allclose(obj.location,location) and np.allclose(obj.rotation_euler,(0,0,rot))
        assert np.allclose(obj.scale,(1,1,1)) and not obj.parent
        print('REOPEN verified original vertices, placement, world XYZ min/max',bounds(obj))
    else:
        obj=mesh(groups[index],name,vertices.tolist(),idx.reshape(-1,3).tolist(),mat,location)
        obj.rotation_euler.z=rot
        obj['STL']=str(source.relative_to(WORK))
        obj.data.shade_smooth()
        obj.data.set_sharp_from_angle(angle=math.radians(32))

colors={'Sage':(.175,.385,.295),'Mist':(.59,.69,.75),'White':(.94,.92,.84),
        'Asphalt':(.09,.106,.12),'Birch':(.73,.45,.225),'Jig':(.18,.26,.335),
        'Dock':(.10,.21,.34),'Teal':(.014,.47,.52),'Amber':(.97,.31,.056),
        'Tire':(.044,.062,.08),'Brass':(.93,.57,.11),'X':(.82,.145,.084),'Y':(.19,.61,.255)}

PICKS = [('01 롤러 파지 · Z83',405,-203,83.0),('02 스크래퍼 파지 · Z42.5',505,-222,42.5)]

def add_picks():
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(CAD/'rg2_roller_v6_d64/blender'))
    from gripper import build_gripper
    colors=[(.68,.74,.81),(.058,.071,.093),(.27,.34,.42)]
    mats=[]
    for name,rgb in zip(['RG2 · 본체','RG2 · 손가락','RG2 · 링크'],colors):
        mat=b.data.materials.new(name)
        mat.diffuse_color=(*rgb,1)
        mats.append(mat)
    for name,x,y,tip in PICKS:
        sc=b.data.scenes.new(name)
        sc.unit_settings.system='METRIC'
        sc.unit_settings.scale_length=.001
        sc.unit_settings.length_unit='MILLIMETERS'
        for col in scene.collection.children:
            sc.collection.children.link(col)
        col=b.data.collections.new(name+' · RG2')
        sc.collection.children.link(col)
        sc['공칭 파지']=f'X{x} Y{y} mm · 패드 하단 Z{tip:g} mm · Y방향 닫힘 · 내측 19.6 mm'
        sc['기준']='작업대 표면 Z0 · 정적 설계 자세 · 실측 전'
        for link in build_gripper(col,*mats):
            link.location=(x,y,tip-75.)
            link.name=name[:2]+' '+link.name
        camera=b.data.cameras.new(name)
        camera.type='ORTHO'
        camera.ortho_scale=680
        camera.clip_end=2000
        obj=b.data.objects.new(name+' · 확대',camera)
        col.objects.link(obj)
        target=Vector((455,-212,tip+64))
        obj.location=target+Vector((-460,-690,268))
        obj.rotation_euler=(target-obj.location).to_track_quat('-Z','Y').to_euler()
        sc.camera=obj
        sc.view_layers[0].update()
    note=b.data.texts.new('C1 · 공칭 파지 기준')
    note.write("""C1    |    RG2    |    mm
첫 장면은 전체 배치다. 장면 목록에서 01 또는 02를 고른 뒤 숫자패드 0으로 확대한다.
각 장면은 같은 RG2 한 대가 공구 한 개를 잡았을 때의 정적 자세다.
BASE +X 전방, +Y 왼쪽. 높이는 거치대가 놓인 작업대 표면을 0으로 잡는다.

01 롤러        X405   Y−203    롤러 하단 8    손잡이 상단 117    패드 하단 83
02 스크래퍼    X505   Y−222    날 하단 7.5    손잡이 상단 76.5   패드 하단 42.5

위에서 수직으로 접근하여 손잡이의 양쪽 홈을 Y축 방향으로 잡는다.
양쪽 패드 안쪽 면은 공구 중심 Y±9.8에 위치한다. 공칭 닫힘 간격은 19.6이다.
표시한 Z는 닫힌 손가락 최하단이다. 로봇 TCP와 실제 설치 높이는 별도 교정이 필요하다.
""")

def check_picks():
    assert len(b.data.scenes)==3 and b.context.scene==scene and scene.name=='C1 · 공구 배치'
    assert not any('RG2.' in obj.name for obj in scene.objects)
    assert b.data.texts.get('C1 · 공칭 파지 기준')
    for name,x,y,tip in PICKS:
        sc=b.data.scenes[name]
        # In background mode, reopened inactive scenes need a depsgraph evaluation.
        sc.view_layers[0].update()
        assert sc.camera.data.type=='ORTHO'
        assert set(scene.objects).issubset(set(sc.objects))
        assert np.isclose(sc.unit_settings.scale_length,.001)
        links=[obj for obj in sc.objects if 'RG2.' in obj.name]
        assert len(links)==7 and all(link.active_material for link in links)
        assert all(np.allclose(link.location,(x,y,tip-75.)) for link in links)
        pads=[bounds(sc.objects[name[:2]+' RG2.'+side+'_inner_finger']) for side in ('left','right')]
        assert np.allclose([pads[0][2],pads[1][2]],tip,atol=.0001,rtol=0),pads
        assert np.allclose([pads[0][1],pads[1][4]],[y+9.8,y-9.8],atol=.0001,rtol=0)
        print(name,'7 RG2 links, pad bottoms',pads[0][2],pads[1][2],
              'inner planes Y',pads[0][1],pads[1][4],'gap',pads[0][1]-pads[1][4],flush=True)

try:
    print('MODE', 'REOPEN' if VERIFY else 'BUILD', 'mm, BASE +X forward, +Y left; table datum 0; map Z illustrative',flush=True)
    m=json.loads((WORK/'작업맵_CAD/AI_절대좌표.json').read_text())
    if not VERIFY:
        b.ops.wm.read_factory_settings(use_empty=True)
    scene=b.context.scene
    if not VERIFY:
        scene.name='C1 · 공구 배치'
        scene.unit_settings.system='METRIC'
        scene.unit_settings.scale_length=.001
        scene.unit_settings.length_unit='MILLIMETERS'
        scene['좌표계']='BASE +X 전방, +Y 왼쪽. 1 BU = 1 mm'
        scene['참조']='상판면 Z0 기준. 스터드 6.2, 벽 31.2 등 작업판 높이는 예시. 실측 전.'
        groups=build_map(m)
    for file,name,z,mat in [('stand','롤러 거치대',0,'Dock'),('fork','포크',8,'Teal'),
                             ('roller64','롤러 Ø64',8,'Tire'),('pin','축',8,'Brass'),('clip','고정 키',8,'Brass')]:
        stl(0,name,CAD/'rg2_roller_v6_d64/cad'/(file+'.stl'),(405,-203,z),mat)
    stl(1,'스크래퍼 거치대',CAD/'rg2_scraper_stand_v1/cad/rg2_scraper_stand_v1.stl',(505,-222,0),'Dock')
    stl(1,'스크래퍼',CAD/'rg2_scraper_v5/out/rg2_scraper_v5.stl',(505,-222,7.5),'Amber')
    stl(2,'블록 적재대',WORK/m['storage_rack']['stl_jig']['source_stl'],m['storage_rack']['center_xy_mm'],'Jig')
    b.context.view_layer.update()
    view=next(area.spaces.active for area in b.context.screen.areas if area.type=='VIEW_3D')
    r=view.region_3d
    if not VERIFY:
        view.clip_start=.1
        view.clip_end=10000
        view.overlay.show_overlays=False
        view.shading.type='SOLID'
        view.shading.color_type='MATERIAL'
        view.shading.show_cavity=True
        view.shading.cavity_type='BOTH'
        view.shading.background_type='VIEWPORT'
        view.shading.background_color=(.026,.034,.05)
        r.view_perspective='ORTHO'
        r.view_rotation=Vector((1,.63,-1.30)).to_track_quat('-Z','Y')
        r.view_location=Vector((418,-32,0))
        r.view_distance=875
        add_picks()
        check_picks()
        b.context.preferences.filepaths.save_version=0
        b.ops.wm.save_as_mainfile(filepath=str(FILE),compress=True)
    else:
        check_picks()
    print('view',r.view_perspective,tuple(r.view_location),r.view_distance,'objects',len(scene.objects),flush=True)
    assert r.view_perspective=='ORTHO' and not view.overlay.show_overlays
    assert view.shading.color_type=='MATERIAL' and not b.context.selected_objects
    assert np.isclose(scene.unit_settings.scale_length,.001)
    assert all(o.active_material for o in scene.objects)
    for name,expected in [('롤러 거치대',(368,-231,0,442,-175,42)),('스크래퍼 거치대',(477,-269,0,533,-175,35)),
                          ('블록 적재대',(194,-25,0,330,221,5)),('작업판',(330,-175,0,715,210,4.5))]:
        actual=bounds(scene.objects[name])
        assert np.allclose(actual,expected,atol=.0001,rtol=0),(name,actual)
    for w in m['wall_regions']+[dict(m['road'],id='도로')]:
        assert np.allclose(bounds(scene.objects[w['id']])[[0,1,3,4]],xy(w),atol=.0001,rtol=0)
    print('PASS both bases Y touch -175, X gap 35; board, rack, road, 10 walls; saved bytes',FILE.stat().st_size,flush=True)
except BaseException:
    traceback.print_exc()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(1)
os._exit(0)
