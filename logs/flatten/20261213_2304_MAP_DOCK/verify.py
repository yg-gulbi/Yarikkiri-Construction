from pathlib import Path
from hashlib import sha256
import re,sys,json,subprocess,math,xml.etree.ElementTree as ET
from PIL import Image
import gi
gi.require_version("Rsvg","2.0")
from gi.repository import Rsvg
dest=Path('docs/parts/system/작업맵')
src=Path('../../부품_CAD/rg2_docks_layout')
def old(n):
    return subprocess.check_output(['git','show','HEAD:'+str(dest/n)])
def eq(a,b):
    assert math.isclose(float(a),float(b),abs_tol=.0001),(a,b)
j="AI_절대좌표.json"
m=json.loads((dest/j).read_text())
assert (dest/j).read_bytes()==(src/'C1_docks.json').read_bytes()
d=m.pop('tool_docks')
assert m==json.loads(old(j))
assert len(m['stud_centers_xy_mm'])==576 and len(m['wall_regions'])==10 and len(m['storage_rack']['stl_jig']['slots'])==4
assert m['frame']['physical_base_alignment_verified']==False and not d["grasp"]["is_robot_command"]
print("PASS MAP-DOCK-01 preserved",list(m),"576 studs, 10 walls and 4 slots; tool_docks only addition, source byte match.")
s='작업맵_평면도.svg'
svg=ET.parse(dest/s).getroot()
ref=ET.fromstring(old(s))
assert svg.attrib==ref.attrib and svg.attrib['viewBox']=='0 0 1920 1080'
def item(xml,local):
    result=xml.find(".//*[@id='"+local+"']")
    assert result is not None,local
    return result
for label in ['board','central-road','walls','stud-centers','dimensions','base-axes','storage-rack']:
    assert ET.tostring(item(svg,label))==ET.tostring(item(ref,label)),label
ids=[v.attrib['id'] for v in svg.iter() if 'id' in v.attrib]
assert len(set(ids))==len(ids)
tab=[v.text for v in item(svg,"dock-grasp").findall("{*}text")]
print("Table cells excluding XML line breaks:",tab)
for k,cxy,foot,pads,z in [('roller',[405,-203],[74,56,42],[83,97.9,112.8],117),('scraper',[505,-222],[56,94,35],[42.5,57.4,72.3],76.5)]:
    v=d[k]
    g=v['grasp']
    assert v['size_xyz_mm']==foot and cxy==v['center_xy_mm']==g['center_xy_mm']
    assert [g['pad_'+h+'_z_mm'] for h in ('bottom','center','top')]==pads
    assert v['docked_height_mm']==z and v['bounds_mm']['y_max']==-175
    r=item(svg,k+'-foot')
    for attr,mm in [('x',719.5),('y',997-1.14*(cxy[0]+foot[0]/2)),('width',1.14*foot[1]),('height',1.14*foot[0]),('rx',1.14*v['corner_radius_mm'])]:
        eq(r.attrib[attr],mm)
    ptr=item(svg,'dock-'+k).findall('{*}circle')[-1]
    eq(ptr.attrib['cx'],520-1.14*cxy[1])
    eq(ptr.attrib['cy'],997-1.14*cxy[0])
    row=[f'({cxy[0]}, −{-cxy[1]})',str(v['tool_bottom_z_mm']),str(z),str(pads[0]),str(pads[1])]
    idx=tab.index(row[0])
    assert tab[idx:idx+len(row)]==row
    print(k,cxy,foot,pads,'closed pads; total height',z)
assert d['scraper']['bounds_mm']['x_min']-d['roller']['bounds_mm']['x_max']==35==d['gap_x_mm']
img=Rsvg.Handle.new_from_data((dest/s).read_bytes()).get_pixbuf()
assert img.get_width()==1920 and img.get_height()==1080
assert (dest/s).read_bytes()==(Path(__file__).parent/'preview.svg').read_bytes()
print("PASS MAP-DOCK-02 dimensions, rack and board intact; table and footprints verified. 1920x1080 rendered.")
md=Path('docs/parts/flatten/README.md')
section=md.read_text().split('## 공구 적재대와 RG2 파지 기준')[1].split('## 단계')[0]
links=re.findall(r'\]\(([^)]+)\)',section)
assert len(links)==6
for link in links:
    file=(md.parent/link).resolve(strict=True)
    assert file.parent==dest.resolve()
    if file.name.startswith("C1_"):
        assert file.read_bytes()==(src/file.name).read_bytes()
    print(file.name,file.stat().st_size)
assert sha256((dest/'C1_docks.dxf').read_bytes()).hexdigest()==d['dxf_sha256']
Image.open(dest/'C1_grip.png').verify()
sys.path.append(str(Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages'))
from pypdf import PdfReader
pdf=PdfReader(dest/'C1_docks.pdf')
assert len(pdf.pages)==3
assert [round(float(v)*25.4/72) for v in (pdf.pages[-1].mediabox.width,pdf.pages[-1].mediabox.height)]==[210,297]
print("PASS MAP-DOCK-03 all six links resolve, CAD and visual copies match. 3 pages with A4 final.")
print("Scope: offline layout, physical reach, actual workpiece alignment, grasping and motion not tested.")

