from pathlib import Path
from subprocess import run,check_output
import sys
p=Path(__file__).parent
work="/tmp/c1-workmap-tool-docks-20261213-2307"
base="fa1ed6b8c32cf092d8de499a50eb4d07f1dab5ae"
mp='docs/parts/system/작업맵'
def git(*a):
    return check_output(['git','-C',work,*a]).decode().strip()
target=git('rev-parse','HEAD')
print('Map paths at baseline:',git('-c','core.quotePath=false','ls-tree','-r','--name-only',base,'--',mp))
def merge(rev,sha):
    res=run(['git','-C',work,'-c','core.quotePath=false','merge-tree','--write-tree','--name-only',rev,sha],capture_output=True,text=True)
    assert res.returncode in (0,1),res.stderr
    return (res.stdout.split('\n\n')[0].splitlines()[1:] if res.returncode else [])
n=0
for row in (p/sys.argv[1]).read_text().splitlines():
    sha,ref=row.split()
    if ref in ('refs/heads/main','refs/heads/docs/workmap-tool-docks'):continue
    assert git('rev-parse', 'origin/'+ref.split('/',2)[2])==sha
    if ref=='refs/heads/logs/part1-flatten':
        same=run(['git','-C',work,'merge-base',base,sha],capture_output=True)
        if same.returncode==1:
            assert not git('ls-tree','-r','--name-only',sha,'--',mp)
            print(ref,sha[:8],'separate history; no workmap files, no merge intended')
            continue
    n+=1
    common=git('merge-base',base,sha)
    touches=git('-c','core.quotePath=false','diff','--name-only',common,sha,'--',mp).splitlines()
    before=merge(base,sha)
    after=merge(target,sha)
    new=set(after)-set(before)
    print(ref,sha[:8],'map delta=',touches,'prior conflicts=',len(before),'new=',sorted(new),'map conflicts=',[v for v in after if v.startswith(mp)])
    assert not new and not any(v.startswith(mp) for v in after)
print('PASS MAP-PUB-01 checked',n,'branches. Compared origin/main',base[:8],'with',target[:8])
