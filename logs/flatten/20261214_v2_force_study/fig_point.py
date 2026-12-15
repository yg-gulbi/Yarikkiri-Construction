"""한 점의 하강 중 ΔFz–z 곡선 (2026-12-14). 실행: python3 fig_point.py <run> <pt>"""
import csv, json, statistics as st, sys, time
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib import font_manager
f='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; font_manager.fontManager.addfont(f)
plt.rcParams['font.family']=font_manager.FontProperties(fname=f).get_name(); plt.rcParams['axes.unicode_minus']=False
run,pt=sys.argv[1],sys.argv[2]; print('fig start',time.strftime('%F %T'),run,pt)
rs=[r for r in csv.DictReader(open('samples_all.csv')) if r['run']==run and r['pt']==pt]
b=[r for r in rs if r['phase']=='base']; d=[r for r in rs if r['phase']=='down']
zt=float(b[0]['z']); z=[float(r['z']) for r in d]; fz=[float(r['fz']) for r in d]; t=[float(r['t']) for r in d]
air=[v for zi,v in zip(z,fz) if zt-2.5<zi<=zt-0.5]; ref=st.mean(air); sd=st.pstdev(air)
dz=[v-ref for v in fz]; sm=[st.mean(dz[max(0,i-4):i+1]) for i in range(len(dz))]
gaps=[i for i in range(1,len(t)) if t[i]-t[i-1]>0.1]
p=[r for r in csv.DictReader(open('points.csv')) if r['run']==run and r['pt']==pt][0]
summ=json.load(open(f'../{run}_s04_surf/summary.json'))['points']; q=[x for x in summ if str(x['point'])==pt][0]
zc,zo=q['z_contact'],q['z_contact_old']
fig,axs=plt.subplots(1,2,figsize=(13,5),gridspec_kw={'width_ratios':[1.4,1]})
for ax,lo in ((axs[0],min(z)-0.3),(axs[1],z[-1]-0.2)):
    hi=zt+0.2 if ax is axs[0] else z[-1]+3.0
    ax.axvspan(zt-2.5,zt-0.5,color='#cfe3f7',label='공중 기준 구간 (2 mm)')
    ax.axhspan(-3*sd,3*sd,color='#eee',label=f'공중 잡음 ±3σ ({3*sd:.2f} N)')
    ax.plot(z,dz,'.',ms=2.5,color='#9aa',label='ΔFz 원값 (50 Hz)')
    ax.plot(z,sm,color='#1f5fa8',lw=1.6,label='5샘플 평균')
    ax.axhline(1.0,color='#d33',ls='--',lw=1.2,label='정지 기준 1 N')
    ax.axvline(z[-1],color='#d33',lw=1.2); ax.text(z[-1],1.25,f' 정지 z {z[-1]:.2f}',color='#d33',fontsize=9)
    if zc: ax.axvline(zc,color='#2a2',ls=':',lw=1.8,label=f'기록 z_contact {zc:.2f}')
    if zo: ax.axvline(zo,color='#a60',ls=':',lw=1.4,label=f'예전 판정 z_contact_old {zo:.2f} (0.5 N×5샘플)')
    for i in gaps: ax.axvline(z[i],color='#bbb',lw=0.8)
    ax.set_xlim(hi,lo); ax.set_xlabel('날 높이 z (mm)  ← 위            아래 →'); ax.set_ylabel('ΔFz = Fz − 공중 평균 (N)')
axs[0].set_title(f'{run} 점{pt} x {p["x"]}: 하강 전체 ({zt:.1f} → {z[-1]:.1f} mm, 1 mm/s), 회색 세로선 = 값 끊김 {len(gaps)}번')
axs[1].set_title('정지 직전 3 mm 확대'); axs[0].legend(fontsize=8,loc='upper left',frameon=False)
fig.tight_layout(); out=f'fz_curve_{run}_p{pt}.png'; fig.savefig(out,dpi=130); print('saved',out,'end',time.strftime('%F %T'))
