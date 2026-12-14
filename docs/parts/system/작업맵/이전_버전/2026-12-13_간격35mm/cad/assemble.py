from pathlib import Path
from hashlib import sha256
import sys, json
sys.path.append(str(Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/python/lib/python3.12/site-packages'))
from pypdf import PdfWriter, PdfReader

root=Path(__file__).resolve().parents[1]
src=root/'tmp/pdfs'
target=root/'C1_docks.pdf'
meta=json.loads((root/'C1_docks.json').read_text())['tool_docks']
assert sha256((root/'C1_docks.dxf').read_bytes()).hexdigest()==meta['dxf_sha256']
for k,xy,z,pads in [('roller',[405,-203],117,[83,97.9,112.8]),('scraper',[505,-222],76.5,[42.5,57.4,72.3])]:
    g=meta[k]['grasp']
    assert meta[k]['center_xy_mm']==g['center_xy_mm']==xy and meta[k]['docked_height_mm']==z
    assert [g[f'pad_{part}_z_mm'] for part in ['bottom','center','top']]==pads
    print(k,xy,z,pads,'agrees with CAD')
writer=PdfWriter()
writer.add_metadata({'/Title':'C-1 작업맵 · 롤러 및 스크래퍼 적재대와 RG2 파지 기준'})
for i,(k,name) in enumerate([('plan','작업맵 / 거치 높이'),('grip','파지 정면도 / 인출과 반납'),('template','실물 배치표 / A4 세로 100%')]):
    writer.append(src/(k+'.pdf'))
    writer.add_outline_item(name,i)
writer.write(target)
r=PdfReader(target)
assert len(r.pages)==3
for i,p in enumerate(r.pages):
    sizes=[round(float(a)*25.4/72,2) for a in (p.mediabox.width,p.mediabox.height)]
    print('page',i+1,sizes)
    assert sizes==([297,210] if i<2 else [210,297])
    assert p.rotation==0
assert r.pages[2].get_contents().get_data()==PdfReader(src/'template.pdf').pages[0].get_contents().get_data()
print('PASS, template unchanged, sha256',sha256(target.read_bytes()).hexdigest())
