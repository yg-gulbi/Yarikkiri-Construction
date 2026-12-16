"""Extend the C-1 ASCII DXF and map JSON. Units mm, robot BASE XY. Read back via GDAL."""
from pathlib import Path
from datetime import datetime
from hashlib import sha256
import json, sys, traceback, ctypes as ct

OUT = Path(__file__).resolve().parents[1]
MAP = OUT.parents[1]/'작업맵_CAD'
DXF, JSON = OUT/'C1_docks.dxf', OUT/'C1_docks.json'
# ACI, RGB, lineweight (1/100 mm)
LAYERS = {'DOCK_ROLLER':(4,0x087974,50), 'DOCK_SCRAPER':(30,0xc45119,50),
          'DOCK_CENTER':(3,0x157d60,25), 'DOCK_HOLES':(5,0x365588,18),
          'DOCK_TEXT':(7,0x263f56,18), 'DOCK_GRASP':(7,0x375e72,18)}

def dock(layer, stand, tool, x,y,w,d,r,h,lift,total):
    a,b,c,e = x-w/2,y-d/2,x+w/2,y+d/2
    return dict(cad_layer=layer,stand=stand,tool=tool,center_xy_mm=[x,y],
                size_xyz_mm=[w,d,h],corner_radius_mm=r,rotation_z_deg=0,
                bounds_mm=dict(x_min=a,x_max=c,y_min=b,y_max=e),
                board_contact_xy_mm=[[a+r,e],[c-r,e]],board_contact_length_mm=w-2*r,
                base_z_mm=0,tool_bottom_z_mm=lift,docked_height_mm=total,mount_holes=[])

def grasp_table(add,info):
    """Dimension table outside the original drawing. Use the existing Korean type style."""
    def line(a,b,c,d):
        add('LINE','DOCK_GRASP','Line',10,a,20,b,11,c,21,d)
    def caption(x,y,s,h=7,width=450,center=False):
        # Leave room for TrueType cap-height scaling and full-width characters.
        assert sum(1 if ord(ch)>127 else .8 for ch in s)*h*1.45 < width, s
        add('TEXT','DOCK_GRASP','Text',10,x,20,y,30,0,40,h,1,s,7,'ROAD_KO',
            72,int(center),11,x,21,y,31,0,100,'AcDbText')
    left,right = 800,1270
    for x in (left,right): line(x,-270,x,230)
    for y in (230,-270): line(left,y,right,y)
    caption(814,205,'RG2   /   공구 안착 높이와 파지',12)
    caption(814,184,'단위 mm    |    각 받침 밑면 Z = 0    |    패드는 닫힌 상태 기준',7)
    r,s = info['roller'],info['scraper']
    rows=[('안착 상태','롤러 V6  Ø64','스크래퍼 V5'),
          ('파지 중심 BASE (X, Y)',*(f"({p['center_xy_mm'][0]}, {p['center_xy_mm'][1]})" for p in (r,s))),
          ('받침 상단 Z',r['size_xyz_mm'][2],s['size_xyz_mm'][2]),
          ('공구 최저점 Z',f"바퀴  {r['tool_bottom_z_mm']}",f"날끝  {s['tool_bottom_z_mm']}"),
          ('바퀴 축 중심 Z',r['axle_z_mm'],'—'),
          ('손잡이 상단 Z',r['docked_height_mm'],s['docked_height_mm'])]
    for key,title in [('bottom','패드 하단 Z'),('center','패드 중심 Z'),('top','패드 상단 Z')]:
        rows.append((title,*(p['grasp'][f'pad_{key}_z_mm'] for p in (r,s))))
    for i,(title,v,w) in enumerate(rows):
        y=170-24*i
        line(left,y,right,y)
        caption(813,y-16,title,width=182)
        caption(1065,y-16,str(v),width=126,center=True)
        caption(1200,y-16,str(w),width=126,center=True)
    line(left,-46,right,-46)
    for x in (1000,1130): line(x,-46,x,170)
    caption(814,-72,'위에서 수직으로 집는 순서',10)
    for i,step in enumerate(info['grasp']['sequence_ko'],1):
        caption(814,-75-i*23,f'{i:02d}    {step}',6.7)
    line(left,-226,right,-226)
    caption(814,-245,'설계 기준치입니다. 실측 후 TCP와 그리퍼 높이 변화를 보정하세요.',7)
    caption(814,-261,'표의 높이는 받침 기준이며 BASE Z나 로봇 티칭값이 아닙니다.',6.5)

def dxf(text,info):
    docks = (info['roller'],info['scraper'])
    # Keep source entity handles; allocate new ones starting at the header seed.
    lines = text.splitlines()
    assert len(lines)%2 == 0 and lines[-1]=='EOF'
    seed = lines.index('$HANDSEED')+2
    serial = int(lines[seed],16)
    def handle():
        nonlocal serial
        serial+=1
        return f'{serial-1:X}'
    def tags(*items):
        assert len(items)%2==0
        return ''.join(f'{c:3d}\n{v}\n' for c,v in zip(items[::2],items[1::2]))
    # Expand the derivative view and move only the overlapping right-edge callout.
    for k in ('5A8','5A9','5AA'):
        i=lines.index(k)
        assert lines[i-1].strip()=='5' and lines[i+2]=='17'
        for j in range(i+1,len(lines),2):
            if int(lines[j])==0: break
            if int(lines[j]) in (10,11):
                lines[j+1]=str(float(lines[j+1])+155)
    # Adjust HEADER and model layout extents only, preserving dimension coordinates.
    for i,v in enumerate(lines):
        if v=='-229.5' and lines[i-1].strip() in ('20','24'):
            assert lines[i+4]=='$EXTMAX' or lines[i+3].strip()=='15'
            lines[i]='-285.0'
            j=i+6 if lines[i+4]=='$EXTMAX' else i+4
            assert lines[j]=='743.0'
            lines[j]='1280.0'
    viewport=lines.index('*Active')
    for i in range(viewport+1,viewport+48,2):
        if int(lines[i])==22: lines[i+1]='-19'
        if int(lines[i])==12: lines[i+1]='635'
        if int(lines[i])==40: lines[i+1]='1010'
    # Layer table and model space have handles 1 and 17 in this specific source.
    tab = lines.index('LAYER')
    assert lines[tab+2]=='1' and lines[tab+7].strip()=='70'
    lines[tab+8]=str(int(lines[tab+8])+len(LAYERS))
    layers = ''.join(tags(0,'LAYER',5,handle(),330,1,100,'AcDbSymbolTableRecord',
                    100,'AcDbLayerTableRecord',2,name,70,0,62,aci,420,rgb,
                    6,'Continuous',370,lw,390,13,347,21) for name,(aci,rgb,lw) in LAYERS.items())
    entities=[]
    def add(kind,layer,sub,*data):
        entities.append(tags(0,kind,5,handle(),330,17,100,'AcDbEntity',8,layer,100,'AcDb'+sub,*data))
    def note(x,y,h,caption):
        add('TEXT','DOCK_TEXT','Text',10,x,20,y,30,0,40,h,1,caption,72,1,11,x,21,y,31,0,100,'AcDbText')
    for part,caption in zip(docks,['ROLLER  D64','SCRAPER  V5']):
        x,y=part['center_xy_mm']
        a,c,b,e=part['bounds_mm'].values()
        r=part['corner_radius_mm']
        # Closed CCW polyline, four exact quarter arcs expressed as bulges.
        xy=[(a+r,b),(c-r,b),(c,b+r),(c,e-r),(c-r,e),(a+r,e),(a,e-r),(a,b+r)]
        data=[90,8,70,1]
        for i,(u,v) in enumerate(xy):
            data.extend([10,u,20,v,42,2**.5-1 if i%2 else 0])
        add('LWPOLYLINE',part['cad_layer'],'Polyline',*data)
        add('POINT','DOCK_CENTER','Point',10,x,20,y,30,0)
        for dx,dy in [(4,0),(0,4)]:
            add('LINE','DOCK_CENTER','Line',10,x-dx,20,y-dy,30,0,11,x+dx,21,y+dy,31,0)
        for hole in part['mount_holes']:
            u,v=hole['center_xy_mm']
            for dia in (hole['through_diameter_mm'],hole['counterbore_diameter_mm']):
                add('CIRCLE','DOCK_HOLES','Circle',10,u,20,v,30,0,40,dia/2)
        note(x,y-10,3.1,caption)
        note(x,y-16,2.9,f'X {x}   Y {y}')
    add('LINE','DOCK_CENTER','Line',10,442,20,-204,11,477,21,-204)
    for x in (442,477):
        add('LINE','DOCK_CENTER','Line',10,x-1,20,-205,11,x+1,21,-203)
    note(459.5,-201,3.5,'35')
    note(632,-231,4,'TOOL DOCKS   /   BASE XY   /   mm')
    note(632,-240,3.5,'DESIGN ONLY   -   NOT TAUGHT POSITIONS')
    grasp_table(add,info)
    lines[seed]=f'{serial:X}'
    text='\n'.join(lines)+'\n'
    for where,stop,body in [('  2\nLAYER\n','  0\nENDTAB\n',layers),
                            ('  2\nENTITIES\n','  0\nENDSEC\n',''.join(entities))]:
        pos=text.index(stop,text.index(where))
        text=text[:pos]+body+text[pos:]
    return text,len(entities)

def readback(path):
    # System GDAL C API. Read geometry independently without an extra Python module.
    lib=ct.CDLL('libgdal.so')
    P,S,I=ct.c_void_p,ct.c_char_p,ct.c_int
    def fn(name,ret,*args):
        f=getattr(lib,name)
        f.argtypes=args
        f.restype=ret
        return f
    fn('GDALAllRegister',None)()
    dataset=fn('GDALOpenEx',P,S,I,P,P,P)(bytes(path),4,None,None,None)
    assert dataset
    layer=fn('GDALDatasetGetLayer',P,P,I)(dataset,0)
    assert layer
    nextf=fn('OGR_L_GetNextFeature',P,P)
    field=fn('OGR_F_GetFieldAsString',S,P,I)
    geom=fn('OGR_F_GetGeometryRef',P,P)
    extent=fn('OGR_G_GetEnvelope',None,P,P)
    destroy=fn('OGR_F_Destroy',None,P)
    rows={}
    while f:=nextf(layer):
        name=field(f,0).decode()
        env=(ct.c_double*4)()
        if g:=geom(f): extent(g,ct.byref(env))
        rows.setdefault(name,[]).append(list(env))
        destroy(f)
    fn('GDALClose',None,P)(dataset)
    print('GDAL reopen',path.name,{k:len(v) for k,v in rows.items()})
    return rows

def build():
    src,js=MAP/'layout.dxf',MAP/'AI_절대좌표.json'
    raw=src.read_bytes()
    orig=js.read_bytes()
    data=json.loads(orig)
    assert sha256(raw).hexdigest()==data['source_sha256']['layout.dxf']
    roller=dock('DOCK_ROLLER','rg2_roller_v6_d64/stand','rg2_roller_v6_d64',405,-203,74,56,6,42,8,117)
    scraper=dock('DOCK_SCRAPER','rg2_scraper_stand_v1','rg2_scraper_v5',505,-222,56,94,8,35,7.5,76.5)
    roller['axle_z_mm']=40
    for obj,base in [(roller,83),(scraper,42.5)]:
        obj['grasp']=dict(center_xy_mm=obj['center_xy_mm'],pad_bottom_z_mm=base,
            pad_center_z_mm=round(base+14.9,1),pad_top_z_mm=round(base+29.8,1),
            tool_bottom_z_for_lateral_travel_mm={'strictly_above':obj['size_xyz_mm'][2]})
    roller['mount_holes']=[dict(center_xy_mm=[405+dx,-203+dy],through_diameter_mm=4.5,
         counterbore_diameter_mm=8.4,counterbore_depth_mm=1.3) for dx in (-31,31) for dy in (-22,22)]
    info=dict(status='설계 배치. 실측 및 로봇 티칭 좌표가 아님.',frame='robot_base',units='mm',
         z_reference='각 받침 밑면 Z=0. 실제 BASE Z 미확인.',orientation='X 진행, Y 그리퍼 개폐 및 롤러 축·날 폭, Z 위',
         board_edge_y_mm=data['board']['bounds_mm']['y_min'],gap_x_mm=35,required_right_strip_mm=94,
         layers=list(LAYERS),roller=roller,scraper=scraper)
    info['grasp']=dict(layer='DOCK_GRASP',pad_reference='공구 안착 후 양 패드를 닫은 상태',
         approach_axis='-Z',extraction_axis='+Z',closing_axis='Y',contact_sides=['-Y','+Y'],
         approach_opening_example_mm=32,nominal_contact_gap_mm=19.6,
         is_robot_command=False,requires_tcp_calibration=True,
         sequence_ko=[
             '축과 날 폭을 Y 방향으로 두고 받침 중심 위에서 수직 접근합니다.',
             '개구 32 mm는 접근 예시입니다. 두 패드를 ±Y 양쪽 홈에 맞춥니다.',
             'Y축으로 대칭 닫습니다. 접촉 폭 19.6 mm는 명령값이 아닙니다.',
             '잡힘을 확인한 뒤 공구를 수직으로 들어 올립니다.',
             '공구 최저점이 받침 상단보다 높아진 뒤에만 옆으로 이동합니다.',
             '다른 공구 위로 지나가지 않습니다.'])
    print(json.dumps(info,ensure_ascii=False),flush=True)
    body,count=dxf(raw.decode(),info)
    DXF.write_text(body)
    info['dxf_sha256']=sha256(DXF.read_bytes()).hexdigest()
    JSON.write_text(orig.decode().rstrip()[:-1].rstrip()+',\n  "tool_docks": '+
                    json.dumps(info,ensure_ascii=False,indent=2).replace('\n','\n  ')+'\n}\n')
    copy=json.loads(JSON.read_text())
    assert copy.pop('tool_docks')==info and copy==data
    before,after=readback(src),readback(DXF)
    assert set(after)-set(before)==set(LAYERS)
    for k in before:
        assert len(after[k])==len(before[k])
        if k not in ('NOTES','DIM_MM'): assert after[k]==before[k]
    assert sum(len(after[k]) for k in LAYERS)==count
    max_x=max(box[1] for k in after if k!='DOCK_GRASP' for box in after[k])
    min_x=min(box[0] for box in after['DOCK_GRASP'])
    print('Grasp panel clearance, drawing and annotation X bounds:',max_x,min_x)
    assert max_x<min_x and min_x==800
    assert DXF.read_text().count('DOCK_GRASP\n')==len(after['DOCK_GRASP'])+1
    for p,expected in [(roller,[83,97.9,112.8]),(scraper,[42.5,57.4,72.3])]:
        g=p['grasp']
        assert [g[f'pad_{k}_z_mm'] for k in ['bottom','center','top']]==expected
        assert all(f'\n{height}\n' in body for height in expected)
        assert g['center_xy_mm']==p['center_xy_mm']
        assert p['size_xyz_mm'][2]<expected[0]<expected[2]<p['docked_height_mm']
    assert roller['axle_z_mm']==roller['tool_bottom_z_mm']+32
    assert all(step in body for step in info['grasp']['sequence_ko'])
    print('PASS grasp table, closed pads Z levels, centers, axis and 6 pick instructions.')
    for obj in (roller,scraper):
        bounds=after[obj['cad_layer']][0]
        print(obj['cad_layer'],'GDAL extents',bounds)
        assert max(abs(a-b) for a,b in zip(bounds,obj['bounds_mm'].values()))<.001
        assert bounds[-1]==info['board_edge_y_mm']==-175
        x,y=obj['center_xy_mm']
        assert [x,x,y,y] in after['DOCK_CENTER']
    assert abs(after['DOCK_SCRAPER'][0][0]-after['DOCK_ROLLER'][0][1]-35)<.001
    for hole in roller['mount_holes']:
        x,y=hole['center_xy_mm']
        for r in (2.25,4.2):
            assert any(max(abs(a-b) for a,b in zip(ext,[x-r,x+r,y-r,y+r]))<.01 for ext in after['DOCK_HOLES'])
    assert raw==src.read_bytes() and orig==js.read_bytes()
    print('PASS original map preserved, 2 rounded profiles, centers, 4 through holes and counterbores, board contact -175, X gap 35, JSON extension. Right edge callout shifted +155 X in copy.')

if __name__=='__main__':
    with (OUT/'logs/dxf.log').open('a',encoding='utf-8',buffering=1) as log:
        sys.stdout=sys.stderr=log
        print('START',datetime.now().astimezone().isoformat(),sys.orig_argv)
        try:
            build()
        except Exception:
            traceback.print_exc()
            print('FAIL')
            raise SystemExit(1)
        finally:
            print('END',datetime.now().astimezone().isoformat())
