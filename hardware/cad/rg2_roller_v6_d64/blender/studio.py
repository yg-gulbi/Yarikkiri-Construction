"""C1 • Roller probe | Blender 5.3. Run in a factory-startup background process."""
import os, sys, math, random, datetime, traceback
from pathlib import Path
import bpy as b
from mathutils import Vector, Matrix, Quaternion
import numpy as np
BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/'blender'))
import gripper
CAD=BASE/'cad'
IM=BASE/'images'
preview='--draft' in sys.argv
def log(*args):
    print(datetime.datetime.now().astimezone().isoformat(timespec='seconds'), *args,flush=True)
def group(scene,name):
    g=b.data.collections.new(name)
    scene.collection.children.link(g)
    return g
def mat(label,col,rough=.36,texture=False,metal=0):
    m=b.data.materials.new(label)
    m.use_nodes=True
    nt=m.node_tree
    p=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    m.diffuse_color=tuple(col)+(1,)
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if texture:
        n=nt.nodes.new("ShaderNodeTexNoise"); n.location=(-550,-200)
        n.inputs['Scale'].default_value=205
        n.inputs['Detail'].default_value=2.5
        q=nt.nodes.new('ShaderNodeBump'); q.location=(-230,-140)
        q.inputs['Strength'].default_value=.12
        q.inputs['Distance'].default_value=.026
        nt.links.new(n.outputs['Fac'],q.inputs['Height'])
        nt.links.new(q.outputs['Normal'],p.inputs['Normal'])
    return m
def lookat(xyz,at):
    return (Vector(at)-Vector(xyz)).to_track_quat('-Z','Y')
def mesh(g,name,pts,faces,m):
    me=b.data.meshes.new(name)
    me.from_pydata(pts,[],faces)
    me.validate();me.update();me.materials.append(m)
    o=b.data.objects.new(name,me);g.objects.link(o)
    return o
def studio(name,at,view,size,aspect,base=None):
    sc=b.data.scenes.new(name)
    sc.unit_settings.system='METRIC';sc.unit_settings.length_unit='MILLIMETERS';sc.unit_settings.scale_length=.001
    sc.world=b.data.worlds.new('Studio '+name[:2])
    sc.world.use_nodes=True
    bg=next(n for n in sc.world.node_tree.nodes if n.type=='BACKGROUND')
    bg.inputs[0].default_value=(.74,.83,1,1);bg.inputs[1].default_value=.29
    sc.render.engine='CYCLES';sc.cycles.device='CPU'
    sc.cycles.samples=4 if preview else 10
    sc.cycles.use_denoising=True; sc.cycles.max_bounces=5
    sc.cycles.diffuse_bounces=3; sc.cycles.sample_clamp_indirect=4.
    sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB'
    sc.render.resolution_x=840 if preview else 1280
    sc.render.resolution_y=round(sc.render.resolution_x/aspect);sc.render.resolution_percentage=100
    sc.view_settings.view_transform='AgX'
    try: sc.view_settings.look='AgX - Medium High Contrast'
    except TypeError: pass
    st=group(sc,name[:2]+' | Studio')
    cam=b.data.cameras.new(name+' | ortho')
    cam.type='ORTHO';cam.ortho_scale=size;cam.clip_start=.05;cam.clip_end=5000
    co=b.data.objects.new(name+' | Camera',cam);st.objects.link(co)
    co.location=Vector(at)+Vector(view).normalized()*430
    co.rotation_euler=lookat(co.location,at).to_euler();sc.camera=co
    def area(title,xyz,span,power,color):
        d=b.data.lights.new(title,'AREA')
        d.energy=power;d.shape='DISK';d.size=span;d.color=color
        o=b.data.objects.new(title,d);st.objects.link(o)
        o.location=Vector(xyz)+Vector(at)
        o.rotation_euler=lookat(o.location,at).to_euler()
    area("Softbox | key",(-40,-104,131),82,330000,(1,.94,.87))
    area("Softbox | fill",(115,-25,60),94,71000,(.79,.90,1))
    area("Softbox | edge",(28,93,101),74,250000,(.95,.99,1))
    if base is not None:
        mesh(st,'Studio • background',[(-1400,-1400,base),(1400,-1400,base),(1400,1400,base),(-1400,1400,base)],[(0,1,2,3)],ivory)
    st.hide_select=True
    return sc
def part(g,key,desc,m,shift=(0,0,0),pivot=(0,0,32)):
    stl=CAD/(key+'.stl')
    tri=np.fromfile(stl,dtype=[('n','<f4',3),('p','<f4',(3,3)),('a','<u2')],offset=84)['p']
    points,idx=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
    o=mesh(g,desc,(points-np.array(pivot)).tolist(),idx.reshape(-1,3).tolist(),m)
    o.location=Vector(pivot)+Vector(shift)
    o.data.shade_smooth(); o.data.set_sharp_from_angle(angle=math.radians(32))
    o['CAD source']=stl.name
    log('mesh',desc,'triangle count',len(tri),'bounds',points.min(axis=0),points.max(axis=0))
    return o
def pieces(sc,exploded=False):
    g=group(sc,sc.name[:2]+' | Probe  •  Ø6.3')
    poses=[(0,18,5),(0,18,-43),(0,-22,-43),(-10,-32,-4)] if exploded else [(0,0,0)]*4
    out=[]
    for i,(key,label,m) in enumerate([
        ('fork','A    V5 grip + fork',body),('roller63','B    Roller   64 × 24   •   bore 6.3',orange),
        ('pin','C    Solid D pin   •   Ø6',graphite),('clip','D    Inset wedge',accent)]):
        o=part(g,key,sc.name[:2]+'  /  '+label,m,poses[i],(0,0,71 if not i else 32));out.append(o)
        if i==1:
            o.lock_location=(True,True,True);o.lock_rotation=(True,False,True)
            o['Spin direction']='Global Y  ·  R Y'
    return out
def gravel(sc):
    # Stylised small gravel under the held roller. This display bed is not a DEM model.
    r=random.Random(912)
    g=group(sc,'04 | Gravel • illustration')
    import bmesh
    tones=[(.43,.22,.064),(.78,.5,.15),(.77,.62,.37),(.58,.34,.096),(.95,.65,.16),(.48,.30,.16)]
    objs=[]
    for j,col in enumerate(tones):
        me=b.data.meshes.new('grain')
        bm=bmesh.new();bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1)
        for v in bm.verts: v.co*=r.uniform(.80,1.09)
        bm.to_mesh(me);bm.free()
        me.shade_smooth();me.materials.append(mat('Stone '+str(j),col,.69));objs.append(me)
    for iy in range(-8,9):
        for ix in range(-29,30):
            o=b.data.objects.new('grain',r.choice(objs));g.objects.link(o)
            x=(ix+.5*(iy%2))*5.25+r.uniform(-1.1,1.1);y=iy*4.48+r.uniform(-1,1)
            o.scale=(r.uniform(2.42,3.66),r.uniform(2.12,3.12),r.uniform(1.88,2.55))
            o.rotation_euler=(r.uniform(-.47,.47),r.uniform(-.5,.5),r.uniform(-2.7,2.7))
            o.location=(x,y,-2.32+r.uniform(-.75,.68))
    mesh(g,'Sand base',[(-163,-38,-3.45),(163,-38,-3.45),(163,38,-3.45),(-163,38,-3.45)],[(0,1,2,3)],objs[3].materials[0])
    g.hide_select=True


def run():
    global ivory,body,orange,graphite,accent
    log('START Blender',b.app.version_string,sys.argv,'workspace',BASE)
    b.ops.wm.read_factory_settings(use_empty=True)
    start=b.context.scene
    ivory=mat('Warm studio porcelain',(.635,.684,.71),.8)
    body=mat('01 | Atlantic • matte PLA+',(.008,.128,.174),.33,True)
    orange=mat('02 | Tangerine • matte PLA+',(.98,.177,.017),.34,True)
    graphite=mat('03 | Carbon • matte PLA+',(.049,.064,.084),.36,True)
    accent=mat('04 | Citron • matte PLA+',(.91,.64,.038),.36,True)
    # All display colours are illustrative.
    dockmat=mat('05 | Dock • light slate',(.235,.328,.41),.45,True)
    def dock(sc):
        g=group(sc,sc.name[:2]+' | Dock • Z33.5')
        ob=part(g,'stand',sc.name[:2]+' / E   Pick-up dock',dockmat,pivot=(0,0,0))
        ob.lock_location=(True,True,True)
        tool=pieces(sc)
        for ob in tool: ob.location.z+=8
        return tool
    d=studio('01   DOCK',(0,-1,56),(.84,-1.08,.53),165,1.09,-.01)
    dp=dock(d)
    a=studio('06   ASSEMBLY',(0,-.5,55),(.91,-.88,.36),144,1.01,-.01)
    ap=pieces(a)
    e=studio('02   EXPLODED',(0,-5,36),(1,-.66,.29),234,1.21,-43.05)
    ep=pieces(e,True)
    c=studio('03   SECTION',(0,-.2,34),(1,-.16,.155),98,1.18,-.015)
    cg=group(c,'03 | Half-section  •  X ≤ 0')
    part(cg,'cutroller','Section  /  Bearing lands',orange)
    part(cg,'cutpin','Section  /  Ø6.0',graphite)
    part(cg,'cutfork','Section  /  Cheeks & upper bridge',body)
    part(cg,'cutclip','Section  /  Inset wedge',accent)
    p=studio('04   GRIP',(0,0,64),(1,-.65,.24),186,1.06,-3.9)
    pieces(p)
    gr=group(p,'04 | RG2  •  Reference')
    grip=gripper.build_gripper(gr,mat('Robot | Shell',(.68,.695,.735)),mat('Robot | Pad',(.043,.052,.065)),mat('Robot | Link',(.23,.26,.29),.34,False,.56))
    gravel(p);log('Gravel bed built')
    h=studio('05   PICK',(0,0,76),(1,-.46,.29),193,1.02,-.01)
    dock(h)
    r=group(h,'05 | RG2 • closed')
    for ob in grip:
        q=ob.copy();r.objects.link(q);q.location.z+=8
    f=studio('07   STAND',(0,0,21),(.83,-1.05,.78),128,1.31,-.01)
    part(group(f,'07 | Dock'),'stand','07  /  E    Base & guide lips',dockmat,pivot=(0,0,0))
    ov=studio('00   OVERVIEW',(0,0,78),(1,-.82,.34),334,1.80,-.01)
    right=Vector((.82,1,0)).normalized()
    for source,move in ((d,-74*right),(e,81*right+Vector((0,0,43.05)))):
        g=group(ov,'00 | '+source.name[5:])
        for ob in source.objects:
            if 'CAD source' not in ob: continue
            q=ob.copy();q.name='00 '+ob.name;g.objects.link(q);q.location+=move
    ov.render.resolution_x=1024 if preview else 1900
    ov.render.resolution_y=round(ov.render.resolution_x/1.80)
    # Two separate depictions of the same upright tool at the two lane limits.
    lane=studio('08   LANE',(0,0,54.5),(1,-.015,.12),244,1.75,-.2)
    g=group(lane,'08 | Lane • illustrative 18.2 mm wall')
    walls=mat('08 | Reference walls',(.29,.37,.43),.55)
    for sign in (-1,1):
        for obj in ap:
            q=obj.copy(); q.name='08 / '+str(17*sign)+' / '+obj.name;g.objects.link(q);q.location.y+=(45.1041665+17)*sign
    for centre in (-90.208333,0.,90.208333):
        x0,x1=-37.,37.
        y0,y1=(centre-5,centre+5)
        cols=[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
        vtx=[(x,y,z) for z in (0.,18.2) for x,y in cols]
        faces=[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
        obj=mesh(g,'08 / Wall',vtx,faces,walls)
        bevel=obj.modifiers.new('edge','BEVEL');bevel.width=.34;bevel.segments=4
    log('activating assembly');b.context.window.scene=ov
    b.data.scenes.remove(start)
    for sc in (d,e,c,p,h,a,f,ov,lane):
        sc.camera.data.passepartout_alpha=1
        # Keep the production model clear in the interactive solid viewport.
        sc.view_layers[0].layer_collection.children[sc.name[:2]+' | Studio'].hide_viewport=True
    for area in b.context.screen.areas:
        if area.type=='VIEW_3D':
            v=area.spaces.active
            v.clip_start=.015;v.clip_end=4000
            v.overlay.show_overlays=False
            v.shading.type='SOLID'; v.shading.color_type='MATERIAL'
            v.shading.show_cavity=True; v.shading.cavity_type='BOTH';v.shading.show_specular_highlight=True
            v.region_3d.view_perspective='ORTHO';v.region_3d.view_rotation=ov.camera.rotation_euler.to_quaternion()
            v.region_3d.view_distance=316;v.region_3d.view_location=Vector((0,0,78))
    b.context.view_layer.objects.active=next(o for o in ov.objects if '01  /  B' in o.name)
    b.context.view_layer.objects.active.select_set(True)
    doc=b.data.texts.new('READ ME • C1')
    doc.write("""C-1  |  V6  •  D64  |  RG2 roller probe  •  mm
00 OVERVIEW   Left and right show the same tool. Parts are linked to their respective scenes.
01 DOCK       Single tool resting on the two fork support rails. Wheel-to-base clearance 3 mm. 
02 EXPLODED   Spread for clarity. Pin enters from -Y. Insert the recessed key along +X (follow the chevron).
03 SECTION    X ≤ 0 through axle. Illustration only.
04 GRIP       Reference meshes of RG2 at the nominal V5 grip. Illustrative stones.
05 PICK       RG2 on the docked tool. Nominal static pose only.
06 ASSEMBLY   Rotate B around global Y at (0,0,32). Wheel bore 6.3.
07 STAND      Empty stand. Four optional mounting positions.
08 LANE       Separate lanes at Y -17 and +17 relative to the respective centre. 11.104 mm gap at the illustrated 18.2 mm wall height. 
Use the Scene selector to change views, numeric keypad 0 to frame each camera.
Studio collections are hidden in the viewport only. No physics or torque simulation.
Prototype only. Validate the gap, retention, grip and readings before operating any robot.
""")
    scenes=[(ov,'00_overview'),(d,'01_dock'),(e,'02_exploded'),(h,'05_pick'),(a,'06_assembly'),(c,'03_section'),(p,'04_grip'),(f,'07_stand'),(lane,'08_lane')]
    for sc,name in scenes: sc.render.filepath='//images/'+name+'.png'
    if not preview:
        b.context.preferences.filepaths.save_version=0
        b.ops.wm.save_as_mainfile(filepath=str(BASE/'RG2_roller_v6_D64.blend'),compress=True)
        log('SAVED model',len(b.data.objects),'objects',len(b.data.scenes),'scenes')
    for sc,name in scenes:
        if '--only' in sys.argv and name[:2] not in sys.argv: continue
        path=IM/(('draft_' if preview else '')+name+'.png')
        sc.render.filepath=str(path)
        log('RENDER',sc.name,sc.render.resolution_x,sc.render.resolution_y,sc.cycles.samples)
        b.ops.render.render(write_still=True,scene=sc.name)
        log('DONE',path.name,path.stat().st_size)
    log('END success')
if __name__=='__main__':
    try:run()
    except BaseException:
        traceback.print_exc();log('END error');sys.stderr.flush();os._exit(1)
    # Background process only: do not wait for an unavailable PulseAudio daemon.
    sys.stderr.flush();sys.stdout.flush();os._exit(0)
