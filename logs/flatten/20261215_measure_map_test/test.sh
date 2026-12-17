# 가짜 ros2 로 measure_map.sh 흐름 확인 (로봇 없음)
cd "$(dirname "$0")"; S=../../../ws_cobot1/src/paving_flatten/tools/measure_map.sh
date -Is; W=$(mktemp -d); mkdir $W/bin
cat > $W/bin/ros2 <<'P'
#!/usr/bin/env python3
import sys,os,json,time
a=sys.argv; root=os.environ['LOG_ROOT']; c=os.environ['CASE']; roll='tool:=roller' in a
print('  ros2',len(a),[x for x in a if 'args:=' in x])
if c=='nolog': sys.exit(0)
time.sleep(1.1); t=time.strftime('%Y%m%d_%H%M%S')
def w(s,r,sm=None):
    d=f'{root}/{t}{s}'; os.makedirs(d); json.dump({'result':r},open(d+'/run.json','w'))
    if sm is not None: json.dump(sm,open(d+'/summary.json','w'))
w('_scr_flatten','user_stop_returned' if c=='ctrlc' else 'ok')
if roll:
    st=['done','no_contact' if c=='skip' else 'done','done']
    w('_s05_roll','error: 줄 2' if c=='rollerr' else 'ok',{'rows':[{'lane':i+1,'stop':s} for i,s in enumerate(st)]})
else: w('_s04_surf','ok',{'points':[{}]*(5 if c=='few' else 7)})
P
chmod +x $W/bin/ros2
for c in ok skip rollerr ctrlc nolog few; do mkdir $W/$c; mkdir $W/$c/20200101_000000_s05_roll; echo "== $c"; CASE=$c LOG_ROOT=$W/$c PATH=$W/bin:$PATH bash $S; echo "종료 코드 $?"; done
rm -r $W; date -Is
