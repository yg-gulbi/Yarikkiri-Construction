import json,statistics as st,datetime,csv,glob,os
print('start',datetime.datetime.now().isoformat())
def m(r):
    o={}
    for p in json.load(open(f'20261214_{r}_s04_surf/summary.json'))['points']:
        z=p['z_contact']
        if z is None and p['stop_reason']=='floor': z=7.2
        if z is not None: o[p['x']]=z
    return o
def cmp(a,b,t):
    A,B=m(a),m(b);x=sorted(set(A)&set(B));
    if len(x)<2: print(t,a,b,'common',len(x));return
    d=[B[i]-A[i] for i in x]; va=[A[i] for i in x]; vb=[B[i] for i in x]
    print(f"{t} {a}->{b} n={len(x)} sd {st.pstdev(va):.2f}->{st.pstdev(vb):.2f} range {max(va)-min(va):.1f}->{max(vb)-min(vb):.1f} mean {st.mean(va):.2f}->{st.mean(vb):.2f} | diff mean {st.mean(d):+.2f} sd {st.pstdev(d):.2f} med|d| {st.median(map(abs,d)):.2f} max|d| {max(map(abs,d)):.2f}")
for a,b in [('085737','090905'),('194440','195310'),('200037','201231'),('201949','203053'),('203425','204613'),('205011','210255')]: cmp(a,b,'쓸기 전후')
for a,b in [('090905','091940'),('201231','201949'),('203053','203425'),('204613','205011'),('192159','193455'),('193455','194440'),('195310','200037')]: cmp(a,b,'쓸기 없이 다음 측정')
A,B=m('201231'),m('201949'); print({x:(round(A[x],2),round(B[x],2)) for x in sorted(set(A)&set(B))})
A,B=m('205011'),m('210255'); print({x:(round(A[x],2),round(B[x],2)) for x in sorted(set(A)&set(B))})
for r in ['20261214_085207_s04_drag','20261214_092714_s04_drag','20261214_192853_s04_drag','20261213_145645_s04_drag','20261214_191822_s04_surf']:
    R=list(csv.DictReader(open(r+'/samples.csv'))); print('##',r,len(R),list(R[0])[:40])
    k=[c for c in R[0] if c in('t','phase','stroke','point','x','y','z','tcp_x','tcp_y','tcp_z','fx','fy','fz','Fx','Fz','ext_fx','ext_fz','ext_fy')]
    for q in R[-25::4]+[R[-1]]: print({c:q[c][:9] for c in k})
    c=json.load(open(r+'/run.json'))['config'];print({k:c.get(k) for k in('starts_x','lengths','labels','force_max_n')})
print('end',datetime.datetime.now().isoformat())
