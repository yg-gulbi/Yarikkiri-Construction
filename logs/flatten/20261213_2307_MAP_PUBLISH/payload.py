from pathlib import Path
from subprocess import check_output
from hashlib import sha256
import sys,json,xml.etree.ElementTree as ET
import gi
gi.require_version("Rsvg","2.0")
from gi.repository import Rsvg
here=Path(__file__).resolve().parent
work=Path('/tmp/c1-workmap-tool-docks-20261213-2307')
base='fa1ed6b8c32cf092d8de499a50eb4d07f1dab5ae'
folder='docs/parts/system/작업맵/'
allowed=['AI_절대좌표.json','작업맵_평면도.svg']
if sys.argv[1]=='6':
    allowed.extend(['C1_docks.pdf','C1_grip.png','C1_docks.blend','C1_docks.dxf'])
else:
    assert sys.argv[1]=='2'
def git(*a):
    return check_output(['git','-C',str(work),*a]).decode().strip()
assert git('branch','--show-current')=='docs/workmap-tool-docks'
if sys.argv[2]=='index':
    assert git('rev-parse','HEAD')==base
    rev=git('write-tree')
else:
    rev=git('rev-parse','HEAD')
    assert git('show','-s','--format=%P','HEAD')==base and not git('status','--porcelain')
def read(n,ref=rev):
    return check_output(['git','-C',str(work),'show',ref+':'+folder+n])
changes=git('-c','core.quotePath=false','diff','--no-renames','--name-only',base,rev).splitlines()
assert sorted(changes)==sorted(folder+n for n in allowed), changes
print('MAP-PUB-03',sys.argv[2],rev,changes)
for n in allowed:
    content=read(n)
    assert content==Path(folder+n).read_bytes()==(work/folder/n).read_bytes()
    assert sha256(content).hexdigest()+'  '+folder+n in (here/'before.sha').read_text().splitlines()
    print(n,sha256(content).hexdigest()[:14])
j=json.loads(read(allowed[0]))
d=j.pop('tool_docks')
assert j==json.loads(read(allowed[0],base))
assert len(j['stud_centers_xy_mm'])==576 and len(j['wall_regions'])==10 and len(j['storage_rack']['stl_jig']['slots'])==4
assert not j['frame']['physical_base_alignment_verified'] and not d['grasp']['is_robot_command']
assert d['gap_x_mm']==35 and d['required_right_strip_mm']==94
if len(allowed)==6:
    assert sha256(read('C1_docks.dxf')).hexdigest()==d['dxf_sha256']
q=allowed[1]
a,b=ET.fromstring(read(q,base)),ET.fromstring(read(q))
assert a.attrib==b.attrib and b.attrib['viewBox']=='0 0 1920 1080'
def item(x,n):
    return x.find(".//*[@id='"+n+"']")
for n in ['board','central-road','walls','stud-centers','dimensions','base-axes','storage-rack']:
    assert ET.tostring(item(a,n))==ET.tostring(item(b,n)),n
for node in b.iter():
    assert not node.tag.endswith(('script','foreignObject','image'))
    assert not any(attr.endswith('href') or attr.startswith('on') for attr in node.attrib)
tab=[v.text for v in item(b,'dock-grasp').findall('{*}text')]
for k,x,y,m,z in [('roller',405,-203,97.9,117),('scraper',505,-222,57.4,76.5)]:
    rec=d[k]
    assert rec['center_xy_mm']==rec['grasp']['center_xy_mm']==[x,y]
    assert rec['grasp']['pad_center_z_mm']==m and rec['docked_height_mm']==z
    assert rec['bounds_mm']['y_max']==-175
    sig=f'({x}, −{-y})'
    t=tab.index(sig)
    assert tab[t+2]==str(z) and tab[t+4]==str(m)
    ctr=item(b,'dock-'+k).findall('{*}circle')[-1]
    assert abs(float(ctr.attrib['cx'])-(520-1.14*y))<1e-5 and abs(float(ctr.attrib['cy'])-(997-1.14*x))<1e-5
img=Rsvg.Handle.new_from_data(read(q)).get_pixbuf()
assert (img.get_width(),img.get_height())==(1920,1080)
img.savev(str(here/'publish.png'),'png',[],[])
print("PASS MAP-PUB-02 baseline unchanged, 576 studs, 10 walls, 4 slots, 2 new tool docks, SVG standalone 1920x1080.")
print("PASS MAP-PUB-03 change set exact, no code, setup, log or README changes.")

