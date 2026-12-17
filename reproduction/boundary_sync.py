"""Local-only bounded receipt publishing. Never execute downloaded files or modify remote jobs."""
import argparse,csv,io,json,os,re,shutil,subprocess as sp,tarfile,time
from pathlib import Path
from datetime import datetime
ROOT=Path(__file__).resolve().parents[1]
BRANCH="research/capability-boundary"
BASE="096ec6b9b890eff2a6e4a2ca2d171e289cfc9973"
FIX="ac94093773440cd2a816d6699f304fc02d427e6d"
phases=dict(P1=24,E1=40,E2=52,E4=84,FINE=92,E3=100,P3=124)
names=['report.md','runs.csv','runtime.json','performance.png','trajectory.png']
def check(condition,text):
    if not condition: raise RuntimeError(text)
def git(*argv):
    return sp.check_output(['git',*argv],timeout=70,text=True,cwd=ROOT).strip()
def log(*v):print(datetime.now().isoformat(timespec='seconds'),*v,flush=True)
def sync(args):
    check(git('branch','--show-current')==BRANCH,'unexpected local branch')
    check(git('remote','get-url','origin').removesuffix('.git')=='https://github.com/30thinkdiff/PHP','unexpected remote')
    check(git('merge-base','HEAD',BASE)==BASE,'unexpected baseline')
    target=ROOT/'reproduction'/'boundary'/args.id
    def get(cmd):
        return sp.check_output(['ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=15','-p',str(args.port),
                                args.host,'cd /root/autodl-tmp/php/boundary/'+args.id+' && '+cmd],timeout=60)
    def push():
        rev=git('rev-parse','HEAD')
        git('push','origin','HEAD:refs/heads/'+BRANCH)
        check(git('ls-remote','origin','refs/heads/'+BRANCH).split()[0]==rev,'remote receipt mismatch')
        log('verified',rev)
    if git('rev-list','--count','origin/'+BRANCH+'..HEAD')!='0':push()
    info=json.loads(get('cat status.json'))
    log(info['state'],info['done'],info['detail'],info['finish'])
    for phase,expected in phases.items():
        folder=target/phase
        if folder.exists() and git('ls-files',str(folder/'report.md')):continue
        if info['done']<expected:break
        data=get(f"if test -f {phase}.ok; then cd snapshots/{phase} && tar czf - "+' '.join(names)+'; fi')
        if not data:break
        check(len(data)<6000000,'snapshot too big')
        with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as tar:
            check(sorted(tar.getnames())==sorted(names) and all(m.isfile() and m.size<3000000 for m in tar),'unsafe archive')
            files={name:tar.extractfile(name).read() for name in names}
        runtime=json.loads(files['runtime.json'])
        split=43 if args.id=='cb20261217_01' and expected>43 else expected
        check(runtime['sha']==(FIX if split<expected else BASE),'SHA mismatch')
        if split<expected:
            check(runtime['previous']==BASE and runtime['completed_before_fix']==43,'unverified migration')
        check(all(files[name].startswith(b'\x89PNG') for name in names if name.endswith('.png')),'figure')
        rows=list(csv.DictReader(io.StringIO(files['runs.csv'].decode())))
        check(len(rows)==len({r['run'] for r in rows})==expected,'missing or duplicate experiment')
        check(rows[-1]['phase']==phase and all(r['sha']==(BASE if i<split else FIX) and float(r['max_residual_N'])==0 and
            485<float(r['sim_hz'])<515 and 48<float(r['policy_hz'])<52 and args.id in r['run'] for i,r in enumerate(rows)),'bad receipts')
        check(not git('status','--porcelain'),'checkout changed, stop publishing')
        folder.mkdir(exist_ok=True,parents=True)
        for name,content in files.items():
            (folder/name).write_bytes(content)
        if args.mirror:
            shutil.copytree(folder,Path(args.mirror)/args.id/phase,dirs_exist_ok=True)
        git('add','--',str(folder))
        git('commit','-m',f'Archive {phase} checks, intervals and figures after {expected} frozen-policy trials','--',str(folder))
        push()
    return info['state']!='RUNNING' or time.time()-info['heartbeat']>180
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('host');p.add_argument('port',type=int);p.add_argument('id')
    p.add_argument('--mirror');p.add_argument('--watch',action='store_true')
    args=p.parse_args()
    check(re.fullmatch(r'cb[0-9_]+',args.id) and not args.host.startswith('-'),'invalid id or host')
    os.environ['GIT_TERMINAL_PROMPT']='0'
    until=time.monotonic()+10800
    while True:
        try:
            if sync(args) or not args.watch:break
        except (sp.SubprocessError,OSError) as e:
            log(e)
            if not args.watch:raise
        if time.monotonic()>until:break
        time.sleep(100)
