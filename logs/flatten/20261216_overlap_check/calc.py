import json,sys
sys.path.insert(0,sys.argv[2]); from paving_flatten.roller_plan import roller_surface
W=sys.argv[1]
def J(k,f='summary'): return json.load(open(f'{W}/{k}/{f}.json'))
for k in ['20261215_204955_s05_roll','20261215_205641_s05_roll','20261215_210323_s05_roll','20261215_211843_s05_roll','20261215_212649_s05_roll','20261216_071657_s05_roll']:
    c=J(k,'run')['config']; print(k,c['force_n'],c.get('force_mode'),J(k,'run').get('result'),[(w['y'],w['pass'],w['x_from'] and round(w['x_from']),w.get('x_reached'),w['stop']) for w in J(k)['rows']])
for k in ['20261215_210931_s04_surf','20261215_213312_s04_surf','20261216_072211_s04_surf']:
    r=J(k,'run'); print(k,r.get('start_pose',[0]*3)[:3],[(p['x'],p['z_contact'] and round(p['z_contact'],2)) for p in J(k)['points']])
def cmp(R,S):
    L={}
    for w in J(R)['rows']:
        if w['profile']: L[w['y']]=[(p['x'],p['z']) for p in w['profile']]
    for p in J(S)['points']:
        v={y:[z-1 for x,z in roller_surface(c) if abs(x-p['x'])<=2] for y,c in L.items()}; v={y:max(q) for y,q in v.items() if q}
        if v and p['z_contact']: print(R[4:15],S[4:15],'x',p['x'],'롤러 줄별',{y:round(q,2) for y,q in v.items()},'스크래퍼 %.2f'%p['z_contact'],'롤러(최고)−스크래퍼 %+.2f'%(max(v.values())-p['z_contact']))
for R,S in [('20261215_204955_s05_roll','20261215_210931_s04_surf'),('20261215_205641_s05_roll','20261215_210931_s04_surf'),('20261215_210323_s05_roll','20261215_210931_s04_surf'),('20261215_212649_s05_roll','20261215_213312_s04_surf'),('20261216_071657_s05_roll','20261216_072211_s04_surf')]: cmp(R,S)
