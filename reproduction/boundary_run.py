"""Single writer, bounded wall time, durable per-attempt receipts and audit trail."""
import sys,os,time,fcntl,shutil,traceback,threading,statistics,collections
from boundary_scene import *
from boundary_plan import SIZES,make
from boundary_score import score

def git(*args):
    return sp.check_output(['git',*args],cwd=SRC,text=True).strip()

def stamp(when=None):
    return time.strftime('%F %T',time.localtime(when or time.time()))

def compact(x):
    if isinstance(x,dict):return {k:compact(v) for k,v in x.items()}
    if isinstance(x,list):return [compact(v) for v in x]
    return round(x,5) if type(x)==float else x

def status(state,detail=''):
    now=time.time()
    per=statistics.median([r['seconds']-r['duration'] for r in rows[-12:]] or [25])
    eta=sum((n-sum(r['phase']==p for r in rows))*(per+(18 if p=='P1' else 30)) for p,n in SIZES.items())
    eta+=max(0,7-len(clips))*8
    label=''
    if current:
        c=current
        elapsed=now-c['start']
        eta-=min(elapsed,per+c['duration']-1)
        label=f"第 {len(rows)+1} 轮 {c['phase']} {c['seq']} 前距 {c['dist']} 净距 {c['gap']} {c['mode']} seed={c['seed']}  已用 {elapsed:.0f}s"
    data=dict(state=state,heartbeat=now,pid=os.getpid(),done=len(rows),total=sum(SIZES.values()),
              detail=detail,current=current,finish=stamp(now+eta),deadline=stamp(deadline))
    save(b/'status.json',data)
    lines=[f"{state}   {len(rows)}/{data['total']}   {stamp()} 北京时间"]
    if state=='RUNNING':lines.append(f"预计剩余 {eta/60:.1f} 分钟   预计完成 {data['finish']}   最晚 {stamp(deadline)}")
    if label:lines.append(label)
    if rows:
        r=rows[-1]
        lines.append(f"上轮 {r['run']}  {r['reason']}  {r['seconds']:.1f}s  {r['mib']:.1f} MiB")
    if detail:lines.append(detail)
    lines.append(str(b))
    tmp=b/'progress.tmp'
    tmp.write_text('\n'.join(lines)+'\n')
    tmp.replace(b/'progress.txt')

def pulse():
    while not stop.wait(8):
        with lock:
            status('RUNNING')

def movie(d,r):
    key=(r['seq'],r['reason'])
    if key in clips or len(clips)>=8 or (len(clips)>=5 and r['phase'] in ['P1','E1']):return
    try:
        with (d/'video.log').open('x') as out:
            sp.run([ROOT/'envs/hsmujoco/bin/python','reproduction/video.py',d],env=dict(os.environ,PHP_BATCH='1'),
                  stdout=out,stderr=sp.STDOUT,stdin=sp.DEVNULL,timeout=65,check=True)
        import imageio_ffmpeg
        n,dur=imageio_ffmpeg.count_frames_and_secs(str(d/'physics.mp4'))
        require(abs(dur-r['duration']-2)<.45,'video duration')
        r.update(video=sha(d/'physics.mp4'),frames=n)
        clips.add(key)
    except Exception as exc:
        r['video_error']=str(exc)
        print('video warning',exc,flush=True)

def run_job(c,tag):
    start=time.time()
    c.update(geometry(c,b))
    save(b/(tag+'.json'),c)
    d=execute(b,c,tag,b/(tag+'.log'))
    require((d/'meta').read_text().splitlines()[1]==rev,'different checkout')
    s=score(d,c)
    h=read(d/'health.json')
    v=read(d/'verification.json')
    met=read(d/'summary.json')
    ev=s['events']
    switches=s['switched']
    expected=[0,6 if c['mode'][0]=='H' else 1]
    if switches:
        expected.append(6 if c['mode'][1]=='H' else 1)
        require(switches['latency']-event(c)['delay']<.16,'switch too late')
    require(expected==[u[1] for u in s['commands']],'switch mismatch')
    save(d/'boundary.json',s)
    r=dict(c,**{k:v0 for k,v0 in s.items() if k not in ('trace','commands')})
    r.update(actual=s['commands'],run=d.name,sha=rev,first=ev[0]['label']=='pass',
        second=len(ev)==2 and ev[1]['label']=='pass',aligned2=ev[-1]['aligned'] if len(ev)>1 else None,
        triggered=bool(switches),health=h,replay=v['max_abs_latent_action_target_history'],
        p95=met['infer_ms_p50_p95'][1],gpu=met['peak_gpu_MiB'],rss=met['peak_rss_MiB'],
        cpu=met['median_cpu_cores'],steps=met['steps'],started=stamp(start))
    movie(d,r)
    r['seconds']=time.time()-start
    r['mib']=sum(f.stat().st_size for f in d.iterdir() if f.is_file())/2**20
    return compact(r)

def main():
    global current
    require(not git('status','--porcelain') and git('-C','thirdparty/holosoma','rev-parse','HEAD')==
        '4a0bf04cde5930af5ed59da797568d32be972525','dirty checkout/submodule')
    frozen=read(b/'version.json')
    require(rev==frozen['sha'] and sha(SOURCE)==frozen['source'],'runtime changed')
    for name,digest in frozen['assets'].items():require(sha(Path(name))==digest,'weight mismatch')
    # Resume after a deliberate pause, never retry incomplete/invalid attempts on its own.
    for phase in SIZES:
        if (b/(phase+'.ok')).exists():continue
        config=b/(phase+'.plan.json')
        if not config.exists():save(config,make(phase,rows))
        jobs=read(config)
        start=sum(r['phase']==phase for r in rows)
        for i,c in enumerate(jobs[start:],start):
            if (b/'PAUSE').exists() or time.time()+210>deadline or shutil.disk_usage(ROOT).free<6*2**30:
                return 'PAUSED','操作暂停或剩余时间/磁盘不足'
            if len(rows)>=6:
                typical=statistics.median([r['seconds']-r['duration'] for r in rows[-10:]])
                todo=sum((n-sum(r['phase']==p for r in rows))*(typical+(18 if p=='P1' else 30)) for p,n in SIZES.items())
                if time.time()+todo>deadline+300:return 'PAUSED','按实测耗时预测明显超出预算'
            require(git('rev-parse','HEAD')==rev and not git('status','--porcelain'),'runtime changed')
            tag=f'{b.name}_{len(rows)+1:03d}_{phase}_{c["seq"]}_{c["mode"]}'
            with lock:
                current=dict(c,start=time.time(),tag=tag)
                status('RUNNING')
            print(stamp(),tag,'start',flush=True)
            r=run_job(c.copy(),tag)
            with lock:
                with (b/'rows.jsonl').open('a') as stream:
                    stream.write(json.dumps(r,allow_nan=False)+'\n')
                    stream.flush()
                    os.fsync(stream.fileno())
                rows.append(r)
                current={}
                status('RUNNING')
            print(stamp(),r['run'],r['reason'],r['seconds'],flush=True)
        require(sum(r['phase']==phase for r in rows)==SIZES[phase],'phase size')
        # Produce versioned snapshots only after the phase is complete.
        from boundary_report import publish
        publish(b,rows,phase)
        (b/(phase+'.ok')).write_text(stamp())
    return 'DONE','已完成并生成报告'

if __name__=='__main__':
    os.chdir(SRC)
    require(sys.flags.optimize==0 and not os.getenv('PYTHONOPTIMIZE'),'assertions required')
    BASE.mkdir(exist_ok=True)
    guard=(ROOT/'batches/batch.lock').open('a')
    fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
    rev=git('rev-parse','HEAD')
    b=BASE/sys.argv[1]
    if not b.exists():
        b.mkdir()
        deadline=float(sys.argv[2])
        require(time.time()<deadline<=time.time()+10800,'budget')
        assets={os.environ['BACKBONE']:'5b22466a218944e3b0ab0f4f82a910e3eec35375ee03e7fb94eb65fa88431b56',
                os.environ['STUDENT']:'e426c4206181d511b838c76efc48e43636299b76cb5a15183977011589931628'}
        save(b/'version.json',dict(sha=rev,source=sha(SOURCE),assets=assets,start=time.time(),deadline=deadline,
              submodule=git('-C','thirdparty/holosoma','rev-parse','HEAD'),device=sp.check_output(
              ['nvidia-smi','--query-gpu=name,driver_version','--format=csv'],text=True)))
        new=BASE/('current_'+b.name)
        new.symlink_to(b.name)
        new.replace(BASE/'latest')
    deadline=read(b/'version.json')['deadline']
    rows=[json.loads(row) for row in (b/'rows.jsonl').read_text().splitlines()] if (b/'rows.jsonl').exists() else []
    clips={(r['seq'],r['reason']) for r in rows if r.get('video')}
    current={}
    lock=threading.Lock()
    stop=threading.Event()
    thread=threading.Thread(target=pulse,daemon=True)
    thread.start()
    try:
        state,msg=main()
    except BaseException as exc:
        stop.set();thread.join()
        (b/'error.txt').write_text(traceback.format_exc())
        status('ERROR',str(exc))
        if current:save(b/(current['tag']+'.invalid.json'),dict(**current,reason=str(exc),at=stamp()))
        raise
    stop.set();thread.join()
    status(state,msg)
