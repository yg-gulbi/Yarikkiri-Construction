"""Reopen the actual file and check the assembled geometry against CAD meshes."""
from pathlib import Path
import bpy as b
import sys, os, traceback
import numpy as np
try:
    base=Path(__file__).resolve().parents[1]
    print('OPEN', b.data.filepath,b.app.version_string,flush=True)
    assert Path(b.data.filepath)==base/'RG2_roller_v6_D64.blend'
    scs=sorted(b.data.scenes,key=lambda x:x.name)
    assert len(scs)==9 and b.context.scene==scs[0] and not b.data.libraries
    assert not [im for im in b.data.images if im.source=='FILE' and im.filepath and not im.packed_file]
    for i,sc in enumerate(scs):
        sc.view_layers[0].update()
        parts=[o for o in sc.objects if 'CAD source' in o]
        print(sc.name,'CAD meshes',len(parts),'objects',len(sc.objects))
        assert sc.name.startswith('%02d'%i) and sc.camera and sc.unit_settings.length_unit=='MILLIMETERS'
        assert abs(sc.unit_settings.scale_length-.001)<1e-8
        assert len(parts)==[9,5,4,4,4,5,4,1,8][i]
        if i in [4,5]:
            rg=[o for o in sc.objects if o.name.startswith('RG2.')]
            assert len(rg)==7
        if i not in (1,5,6,7): continue
        for ob in parts:
            src=ob['CAD source']
            tri=np.fromfile(base/'cad'/src,dtype=[('n','<f4',3),('t','<f4',(3,3)),('a','<u2')],offset=84)['t']
            vertices=np.unique(tri.reshape(-1,3),axis=0)
            z=8 if i in (1,5) and src!='stand.stl' else 0
            vs=np.empty(len(ob.data.vertices)*3,dtype='f')
            ob.data.vertices.foreach_get('co',vs)
            mx=np.array(ob.matrix_world)
            xyz=vs.reshape((-1,3))@mx[:3,:3].T+mx[:3,3]
            err=abs(vertices+[0,0,z]-xyz).max()
            print(src,len(vertices),'max_error mm',err)
            assert err < .00001
            if src=='roller63.stl':
                assert list(ob.lock_rotation)==[True,False,True] and tuple(ob.location)==(0,0,32+z)
    print('PASS 9 scenes, no linked libraries, RG2 pairs, units, pivots, vertices, poses',flush=True)
except BaseException:
    traceback.print_exc()
    sys.stderr.flush();sys.stdout.flush();os._exit(1)
os._exit(0)
