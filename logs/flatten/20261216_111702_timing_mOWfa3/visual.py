import json,math,sys
from pathlib import Path
sys.path.append('/tmp/c1-teaching.qLKAsroV')
from kit import *
a=json.loads(Path("replay.json").read_text())
b=json.loads(Path("bounded.json").read_text())
p=a['plan']['sweeps']
g=Fig("timing","V5 스크래퍼    /    쓸기 사이의 빈 이동","쓸기 20회는 그대로 두고 공중 이동을 450 mm 줄인다","로봇 실험 전 추정치   /   기본 모델과 12가지 가정에서 최종 높이와 재료 손실은 일치했다. 실기 단축 시간은 미확인.")
g.a=[v.replace('C–1   /   00','C–1').replace('2차 통합 후보   /   v2.0','5991c98   /   오프라인 계산') for v in g.a]
g.text(56,186,'실험 기록',28,MUTED,700)
g.text(233,186,'12월 14일 20시 48분 시작   ·   쓸기 10회   ·   총 22분 26초',28,INK,700)
s=a['t']
x=56
for t,col,label,txt in [(s[1]+s[3],MINT,'전후 30점씩 측정   15분 50초  (70.6%)',TEAL),(s[2],ICE,'쓸기  3분 21초',BLUE),(s[0]-sum(s[1:]),BG,'기타  3분 14초',MUTED)]:
    w=1488*t/s[0]
    g.rect(x,206,w-4,68,col,r=8)
    g.text(x+(w-4)/2,250,label,29,txt,700,'middle',w-20)
    x+=w
g.text(56,311,'쓸기에는 공중 이동과 힘 측정이 포함된다. 기타는 공구 교체, 승인 대기, 계획 계산, 단계 전환 등이다.',24,MUTED,500)
g.line(56,343,1544,343)
g.text(56,392,'순서 비교',28,MUTED,700)
g.text(233,392,'같은 날의 작업 전 높이로 새로 계산한 20회 계획   ·   쓸기 사이 19번의 수평 이동만 비교',28,INK,700,maxw=1300)
for y,k,n,c,fill in [(445,'before','기존 순서',BLUE,ICE),(560,'after','순서 조정',TEAL,MINT)]:
    d=b[k]
    g.text(56,y+34,n,31,c,700)
    x=233
    for i,w0 in enumerate(d['d']):
        w=w0*995/1736.
        g.rect(round(x,2),y,round(w,2),44,c if i%2==0 else (['#719CCF','#56B3A4'][k=='after']),r=0)
        if i:g.line(x,y,x,y+44,WHITE,2)
        x+=w
    g.text(x+16,y+34,f"{d['mm']:,.0f} mm",31,c,700)
    g.text(1544,y+34,f"{d['trapezoid_seconds']:.1f}초",33,c,700,'end')
    g.text(233,y+85,'쓸기 번호    '+'  →  '.join(map(str,d['order'])),23,MUTED,500,maxw=1284)
g.rect(56,677,1488,98,BG,r=12)
g.text(82,738,'이동 거리  25.9% 감소',31,TEAL,700)
g.line(433,700,433,752,LINE,2)
g.text(471,738,'예상 절감  약 9.2초',31,INK,700)
g.text(1511,738,'수평 속도 50 mm/s   ·   가속도 50 mm/s² 가정',25,MUTED,500,'end')
g.save()
render('timing',1600,'comparison.png')
print('Rendered 1600x900 comparison for historical run and candidate; no robot motion')
