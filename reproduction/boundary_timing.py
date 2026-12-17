"""Follow-up to E4. Uses the same frozen AutoDL runtime and a separate cohort."""
import os,sys,hashlib,time,itertools,fcntl,shutil,traceback,threading,json
from pathlib import Path
import boundary_run as runner
from boundary_scene import case,BASE,ROOT,read,save,geometry,sha,require
from boundary_run import git,stamp

def design():
    orders=list(itertools.permutations(('L','LHP','LHD')))
    # Six permutations plus two cyclic orders. Each arm appears 2-3 times at each position.
    orders.extend([orders[0],orders[3]])
    return [case('timing','BB',mode,seed,3.) for seed,arms in enumerate(orders,201) for mode in arms]

def main():
    parent=BASE/'cb20261217_01'
    b=BASE/'cb20261217_02'
    meta=read(parent/'version.json')
    jobs=design()
    require(len({(j['seed'],j['mode']) for j in jobs})==24,'duplicate timing arms')
    require(sha(Path(__file__))==sys.argv[1],'driver hash')
    expected='ac94093773440cd2a816d6699f304fc02d427e6d'
    require(meta['sha']==expected and git('rev-parse','HEAD')==expected,'wrong version')
    require(sha(Path(__file__).with_name('boundary_timing.py'))==sys.argv[1],'driver path')
    while time.time()<meta['deadline']-1600:
        state=read(parent/'status.json')
        if state['state']=='DONE':
            require(state['done']==124 and (parent/'P3.ok').exists(),'unfinished main cohort')
            break
        require(state['state']=='RUNNING','main cohort stopped')
        time.sleep(15)
    else:raise RuntimeError('insufficient hours remaining for balanced follow-up')
    guard=(ROOT/'batches/batch.lock').open('a')
    fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
    require(not b.exists() and not (parent/'PAUSE').exists(),'refuse to overwrite or bypass pause')
    require((BASE/'latest').resolve()==parent,'alternate study running')
    for f,h in meta['assets'].items():require(sha(Path(f))==h,'weights changed')
    b.mkdir()
    save(b/'version.json',dict(meta,started_at=stamp(),driver_sha256=sys.argv[1],driver_commit=sys.argv[2]))
    save(b/'timing.plan.json',jobs)
    runner.b=b
    runner.rev=expected
    runner.clips=set()
    rows=[]
    current={}
    stop=threading.Event()
    lock=threading.Lock()
    def progress(state,msg=''):
        avg=sum(r['seconds'] for r in rows)/len(rows) if rows else 54.
        eta=(24-len(rows))*avg-min(avg,time.time()-current.get('start',time.time()))
        status=dict(state=state,heartbeat=time.time(),pid=os.getpid(),done=len(rows),total=24,
                    current=current,finish=stamp(time.time()+eta),detail=msg)
        save(b/'status.json',status)
        lines=[f"{state}   {124+len(rows)}/148  独立时机对照 {len(rows)}/24   {stamp()} 北京时间"]
        if current:lines.append(f"BB  {current['mode']} seed={current['seed']}  预计结束 {status['finish']}")
        if msg:lines.append(msg)
        lines.append(str(b))
        (b/'p.tmp').write_text('\n'.join(lines)+'\n')
        (b/'p.tmp').replace(b/'progress.txt')
    def pulse():
        while not stop.wait(8):
            with lock:progress('RUNNING')
    progress('RUNNING')
    link=BASE/'next_timing'
    link.symlink_to(b.name)
    link.replace(BASE/'latest')
    task=threading.Thread(target=pulse,daemon=True)
    task.start()
    try:
        for i,c in enumerate(jobs,1):
            if (b/'PAUSE').exists() or time.time()+220>meta['deadline'] or shutil.disk_usage(ROOT).free<6*2**30:
                stop.set();task.join();progress('PAUSED','暂停或预算保护');return
            require(git('rev-parse','HEAD')==expected and not git('status','--porcelain'),'checkout changed')
            tag=f'{b.name}_{i:03d}_timing_BB_{c["mode"]}'
            with lock:
                current=dict(c,start=time.time(),tag=tag)
                progress('RUNNING')
            print(stamp(),tag,flush=True)
            r=runner.run_job(c.copy(),tag)
            with lock:
                with (b/'rows.jsonl').open('a') as f:
                    f.write(json.dumps(r,allow_nan=False)+'\n')
                    f.flush()
                    os.fsync(f.fileno())
                rows.append(r)
                current={}
                progress('RUNNING')
        stop.set();task.join()
        require(len({r['mesh'] for r in rows})==1,'geometry changed')
        # Archive all event evidence and representative traces; leave raw streams on the data disk.
        save(b/'timing.json',rows)
        (b/'timing.ok').write_text(stamp())
        progress('DONE','主批次 124 轮，补充配对 24 轮')
    except BaseException as exc:
        stop.set();task.join()
        (b/'error.txt').write_text(traceback.format_exc())
        save(b/'invalid.json',dict(**current,reason=str(exc)))
        progress('ERROR',str(exc))
        raise
if __name__=='__main__':main()
