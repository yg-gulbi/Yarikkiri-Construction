from pathlib import Path
from hashlib import sha256
import json, sys
import xml.etree.ElementTree as ET
import gi
gi.require_version('Rsvg','2.0')
from gi.repository import Rsvg
here=Path(__file__).parent
base=Path('../../작업맵_CAD')
src=Path('../../부품_CAD/rg2_docks_layout')
dest=Path('docs/parts/system/작업맵')
original=json.loads((base/'AI_절대좌표.json').read_text())
full=json.loads((src/'C1_docks.json').read_text())
assert 'tool_docks' not in original
d=full.pop('tool_docks')
assert full==original and sha256((src/'C1_docks.dxf').read_bytes()).hexdigest()==d['dxf_sha256']
assert d['board_edge_y_mm']==original['board']['bounds_mm']['y_min']==-175
s=(base/'presentation.svg').read_text()
assert sha256(s.encode()).hexdigest()=='230c72333c263a99645daf6f300dfd67022748d46156c5a5f44901efe2b61493'
def text(x,y,val,size=20,color='#182f38',weight=500,anchor='start'):
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{val}</text>'
def rule(x,y,u,v,col='#ccd9db',w=1):
    return f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{col}" stroke-width="{w}"/>'
s=s.replace('</desc>',' 오른쪽에 롤러와 스크래퍼 받침이 Y −175에서 판과 맞닿는다. 높이는 받침 밑면 기준의 설계값이다.</desc>')
s=s.replace('평면도  /  단위 mm','+X 로봇 정면   ·   +Y 왼쪽   ·   −Y 오른쪽      /      단위 mm')
s=s.replace('>적재대 칸 중심<','>블록 적재대 칸 중심<')
s=s.replace('>기준점 좌표</text>','>기준점 좌표</text>'+text(1845,159,'스터드 피치 385 ÷ 24 ≈ 16.0417 mm',19,'#587078',450,'end'))
left,last=s.split('<g id="right-edges">')
edge,rest=last.split('<path d="M548.5')
edge=edge.replace('401.35','251.35').replace('391.35','241.35').replace('427.35','277.35')
body,legend=left.split('<text x="1083" y="755"')
legend='<text x="1083" y="755"'+legend.split('<line x1="1083" y1="891"')[0]
# Preserve map geometry and extend only the right margin and the table.
items=[('roller','Ø64 롤러','#006e65','#cef2eb'),('scraper','스크래퍼','#a8400c','#ffe3c9')]
draw=['<g id="tool-docks">']
tab=['<g id="dock-grasp">',text(1083,747,'공구 거치 높이',28,weight=700),text(1845,747,'받침 밑면 Z 0  ·  닫힌 패드 기준',19,'#587078',450,'end'),'<rect x="1083" y="759" width="762" height="34" fill="#eef4f4"/>']
def row(y,vals,color,header=False):
    for i,(x,v) in enumerate(zip([1098,1336,1460,1580,1692,1826],vals)):
        tab.append(text(x,y,v,18 if header else 21,color if i in (0,5) else '#344f5b',650 if i in (0,5) or header else 500,'start' if not i else 'end'))
row(783,['공구','중심 (X, Y)','공구 하단','전체 높이','패드 하단','패드 중심'],'#344f5b',True)
for i,(k,name,c,fill) in enumerate(items):
    v=d[k]
    x,y=v['center_xy_mm']
    w,h,z=v['size_xyz_mm']
    xy=f'({x}, −{-y})'
    cx,cy=520-y*1.14,997-x*1.14
    print(k,'BASE',x,y,'projected',cx,cy,'width',h*1.14,'height',w*1.14)
    pos=818 if not i else 851
    g=v['grasp']
    row(pos,[name,xy,v['tool_bottom_z_mm'],v['docked_height_mm'],g['pad_bottom_z_mm'],g['pad_center_z_mm']],c)
    tab.append(rule(1083,pos+10,1845,pos+10))
    draw.append(f'<g id="dock-{k}" data-base-x="{x}" data-base-y="{y}"><title>{name} 중심 {xy} mm</title>')
    def r(dx,dy,radius,fill,idname,off=0):
        return f'<rect id="{k}-{idname}" x="{cx-(dy/2-off)*1.14:.4f}" y="{cy-dx*0.57:.4f}" width="{dy*1.14:.4f}" height="{dx*1.14:.4f}" rx="{radius*1.14:.4f}" fill="{fill}" stroke="{c}" stroke-width="1.7"/>'
    draw.append(r(w,h,v['corner_radius_mm'],fill,'foot'))
    for hole in v['mount_holes']:
        a,b=hole['center_xy_mm']
        draw.append(f'<circle cx="{520-1.14*b:.4f}" cy="{997-1.14*a:.4f}" r="2.565" fill="white" stroke="{c}" stroke-width="1"/>')
    if k=='roller':
        draw.extend([r(64,24,2,'#83cbbd','wheel'),r(17.9,37.6,1,'#83cbbd','fork')])
    else:
        draw.append(r(9.6,75,1,'#eca779','blade'))
    draw.extend([r(30,23.6,2,c,'grip'),f'<circle cx="{cx:.4f}" cy="{cy:.4f}" r="4.1" fill="white"/>',rule(cx-6,cy,cx+6,cy,c,1.4),rule(cx,cy-6,cx,cy+6,c,1.4)])
    u=847
    draw.extend([rule(cx+h*.57+2,cy,u-6,cy,c,1.5),text(u,cy-7,name,22,c,700),text(u,cy+21,xy,20),'</g>'])
draw.append('</g>')
draw.extend(['<g id="dock-instructions">',text(75,901,'RG2 파지 기준',23,weight=700),text(75,934,'수직 접근 후 Y축 양쪽 홈 파지',19),text(75,965,'접촉 폭 19.6 mm · 설계값',19),text(75,996,'설치 후 공구별 TCP 확인',19,'#425c64'),'</g>'])
tab.append('</g>')
s=body+'\n'+'\n'.join(tab)+'\n<g transform="translate(0 162)">'+legend+'</g></g><g id="right-edges">'+edge+'<path d="M548.5'+rest
s=s.replace('</svg>','\n'+'\n'.join(draw)+'\n</svg>\n')
ET.fromstring(s)
(here/'preview.svg').write_text(s)
img=Rsvg.Handle.new_from_data(s.encode()).get_pixbuf()
assert (img.get_width(),img.get_height())==(1920,1080)
img.savev(str(here/'preview.png'),'png',[],[])
print('Rendered',img.get_width(),img.get_height())
if '--apply' in sys.argv:
    for fn in ['C1_docks.blend','C1_docks.pdf','C1_docks.dxf','C1_grip.png']:
        assert not (dest/fn).exists() or (dest/fn).read_bytes()==(src/fn).read_bytes()
    for fn,prior in [('작업맵_평면도.svg','presentation.svg'),('AI_절대좌표.json','AI_절대좌표.json')]:
        assert (dest/fn).read_bytes()==(base/prior).read_bytes()
    for fn in ['C1_docks.blend','C1_docks.pdf','C1_docks.dxf','C1_grip.png']:
        (dest/fn).write_bytes((src/fn).read_bytes())
    (dest/'AI_절대좌표.json').write_bytes((src/'C1_docks.json').read_bytes())
    (dest/'작업맵_평면도.svg').write_text(s)
    print('Saved only validated files in',dest)

