"""Autonomous, serial Sim2Sim batch. Never retry a failed attempt invisibly."""
import csv
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import time
import traceback

import numpy as np
from baseline_health import require, evaluate
from matrix import plan, digest

src=Path(__file__).resolve().parents[1]
root=src.parent
base=root/'batches'
os.chdir(src)
os.umask(0o077)


def now():
    return time.strftime('%F %T')


def write(path,text):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(text)
    tmp.replace(path)


def git(*args):
    return sp.check_output(['git',*args],text=True).strip()


def assets(cases):
    paths=[Path(os.environ[k]) for k in ('BACKBONE','STUDENT')]
    paths.append(Path(os.environ['H'])/'src/holosoma/holosoma/data/terrains/terrain.obj')
    paths.extend(sorted({Path(c['terrain']) for c in cases if c['terrain'].startswith('/')}))
    return {str(p):digest(p) for p in paths}


def init(name):
    b=base/name
    b.mkdir(parents=True)
    cases=plan(root)
    require(not git('status','--porcelain'),'dirty working tree')
    sub=git('-C','thirdparty/holosoma','rev-parse','HEAD')
    require(sub=='4a0bf04cde5930af5ed59da797568d32be972525','submodule mismatch')
    spec=dict(created=now(),sha=git('rev-parse','HEAD'),submodule=sub,cases=cases,assets=assets(cases))
    write(b/'plan.json',json.dumps(spec,indent=2))
    tmp=base/'.new'
    tmp.unlink(missing_ok=True)
    tmp.symlink_to(name)
    tmp.replace(base/'latest')
    return b


def checkpoint(b,spec,rows,current,phase,detail='',failed=False):
    n=len(rows)
    cases=spec['cases']
    costs=[r['elapsed']-r['duration'] for r in rows[-8:]]
    overhead=float(np.median(costs)) if costs else 26.
    elapsed=time.time()-current.get('started',time.time())
    eta=sum(overhead+c['duration'] for c in cases[n:])
    if current and not failed:
        eta-=min(elapsed,cases[n]['duration']+overhead-3)
    active=phase=='RUNNING'
    finish=time.strftime('%H:%M:%S',time.localtime(time.time()+eta)) if active else '--'
    minutes=round(eta/60,1)
    text=f"{phase}  {n}/{len(cases)}  ({100*n/len(cases):.1f}%)  {now()} 北京时间"
    if active:
        text+=f"\n预计剩余 {minutes} 分钟  预计结束 {finish}"
    if current:
        text+=f"\n第 {n+1} 轮  {current['name']}  seed={current['seed']}  本轮已用 {int(elapsed)}s"
    text+='\n'+detail
    if rows:
        text+=f"\n最近完成 {rows[-1]['run']}  {rows[-1]['outcome']}  {rows[-1]['policy_hz']:.1f} Hz"
    text+=f"\n{b}\n"
    write(b/'progress.txt',text)
    write(b/'status.json',json.dumps(dict(state=phase,pid=os.getpid(),heartbeat=time.time(),
          done=n,total=len(cases),eta_seconds=round(eta) if active else None,current=current,
          detail=detail,updated=now()),ensure_ascii=False,indent=2))


def evaluate_case(folder,case,index):
    result=json.loads((folder/'summary.json').read_text())
    require((folder/'done').exists() and (folder/'scene.mjb').is_file(),'incomplete physics logs')
    require((folder/'physics.mp4').stat().st_size>10000 and
            digest(folder/'physics.mp4')==(folder/'video.sha256').read_text().split()[0],'video checksum')
    import imageio_ffmpeg
    count,seconds=imageio_ffmpeg.count_frames_and_secs(str(folder/'physics.mp4'))
    require(abs(seconds-case['duration']-2)<.4,'video duration')
    require(all((folder/f).exists() for f in ('policy_closed','sim_closed')),'incomplete cleanup')
    health=evaluate(folder,case)
    obs=result['obstacles']
    is_plane=case['terrain']=='plane'
    if is_plane:
        outcome='review' if result['fall_s'] is not None or result['last_speed']>.1 else 'stable_end'
    else:
        require(len(obs)==(12 if case['terrain']=='default' else 1),'unexpected terrain geometry')
        # A climbing lean can trigger the old tilt detector. Never classify it as a definite fall.
        outcome=next((o['status'] for o in obs if o['status']!='pass'),'pass')
        if outcome in ('fall','fell_before','unstable'): outcome='review_tilt'
    if index==0:
        require(result['stop_delay'] is not None and outcome=='stable_end' and result['min_z']>.55
                and result['last_xyz'][0]>2,'flat preflight did not stand, walk and stop')
    if index==1:
        require(obs[0]['status']=='pass' and result['last_xyz'][0]>5.5,'38 cm preflight needs review')
    return dict(run=folder.name,sha=result['sha'],name=case['name'],seed=case['seed'],duration=case['duration'],
        outcome=outcome,boxes=len(obs),passed=sum(o['status']=='pass' for o in obs),
        first_pass_s=obs[0]['pass_s'] if obs else None,stop_s=result.get('stop_delay'),
        last_speed=result['last_speed'],tilt_flag_s=result['fall_s'],min_z=result['min_z'],
        infer95_ms=result['infer_ms_p50_p95'][1],peak_mib=result['peak_gpu_MiB'],
        video_frames=count,**health)


def publish(b,rows):
    if not rows: return
    with (b/'results.tmp').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (b/'results.tmp').replace(b/'results.csv')
    report=['# 纠正吊架残力后的串行实验', '',f'已完整校验 {len(rows)} 轮。详细指标在 results.csv。','',
            '|目录|种子|结果|通过障碍数|策略 Hz|停车秒|','|---|---:|---|---:|---:|---:|']
    for r in rows:
        report.append(f"|{r['run']}|{r['seed']}|{r['outcome']}|{r['passed']}/{r['boxes']}|{r['policy_hz']:.2f}|{r['stop_s']}|")
    report+=['','stable_end 只表示末段稳定。review_tilt 需要看视频判别俯身和跌倒。任务失败照常保留。']
    write(b/'report.md','\n'.join(report)+'\n')


def run(b,phase):
    spec=json.loads((b/'plan.json').read_text())
    rows=[json.loads(x) for x in (b/'completed.jsonl').read_text().splitlines()] if (b/'completed.jsonl').exists() else []
    cases=spec['cases']
    end=2 if phase=='gate' else len(cases)
    if phase=='gate' and not rows and os.environ.get("PHP_RECOVER_FLAT"):
        folder=Path(os.environ["PHP_RECOVER_FLAT"]).resolve()
        require(folder.parent==root/'runs' and (folder/'done').is_file(),'invalid prior record')
        prior=base/folder.name.split('-')[2].split('_01_flat_')[0]
        old=json.loads((prior/'plan.json').read_text())
        require(old['cases'][0]==cases[0] and old['assets']==spec['assets'],'prior plan/asset mismatch')
        require((folder/'meta').read_text().splitlines()[1]==old['sha'], 'prior SHA mismatch')
        require((folder/'verification.json').is_file() and (folder/'video.sha256').is_file(),
                'only a completed, verified rollout is eligible for offline video recovery')
        row=evaluate_case(folder,cases[0],0)
        require(row['sha']==old['sha'],'unexpected recovered SHA')
        row['elapsed']=round((folder/'physics.mp4').stat().st_mtime - (folder/'hsmujoco.txt').stat().st_mtime,2)
        write(b/'recovered.json',json.dumps(dict(source=folder.name,sha=row['sha'],
              reason='post-render ffmpeg tty timeout, MP4 independently decoded'),indent=2))
        write(b/'completed.jsonl',json.dumps(row)+'\n')
        rows.append(row)
        publish(b,rows)
        print(now(),'verified existing flat rollout',folder.name,flush=True)
    if phase!='gate':
        require(len(rows)>=2 and (b/'gates.ok').exists(),'preflight has not passed')
    if len(rows)>=end: return
    current={}
    started=time.time()
    try:
        require(assets(cases)==spec['assets'],'asset checksum mismatch')
        for i in range(len(rows),end):
            case=cases[i]
            if (b/'PAUSE').exists():
                checkpoint(b,spec,rows,{},'PAUSED','已在轮次之间暂停')
                return
            require(git('rev-parse','HEAD')==spec['sha'] and not git('status','--porcelain'),'code changed')
            require(shutil.disk_usage(root).free>5*2**30,'remaining disk below 5 GiB')
            require(time.time()-started<4200,'70 minute batch limit')
            tag=f"{b.name}_{i+1:02}_{case['name']}_{time.time_ns()%1000000:06}"
            current=dict(**case,started=time.time(),tag=tag)
            folder=None
            log=b/(tag+'.log')
            env=dict(os.environ,PHP_GANTRY='clear',PHP_BATCH='1',SEED=str(case['seed']),TAG=tag,
                     DURATION=str(case['duration']),TERRAIN=case['terrain'],POSE=case['pose'],
                     LOWER='1.1',COMMANDS=json.dumps(case['commands'],separators=(',',':')))
            print(now(),tag,'start',flush=True)
            checkpoint(b,spec,rows,current,'RUNNING',f'正在启动，日志 {log.name}')
            with log.open('w') as stream:
                proc=sp.Popen(['timeout','-k','8',str(case['duration']+130),'bash','reproduction/run.sh'],
                    stdin=sp.DEVNULL,stdout=stream,stderr=sp.STDOUT,env=env)
                while proc.poll() is None:
                    if not folder and log.stat().st_size:
                        line=log.read_text(errors='replace').splitlines()[0]
                        if line.startswith(str(root/'runs')+'/'):
                            folder=Path(line)
                            current['run']=folder.name
                    step='启动仿真'
                    if folder:
                        for file,label in [('ready','准备策略'),('lower','吊架下放'),('released','物理闭环'),
                              ('done','核验物理状态'),('verification.json','渲染视频')]:
                            if (folder/file).exists(): step=label
                    checkpoint(b,spec,rows,current,'RUNNING',f'{step}  {log.name}')
                    time.sleep(2)
                require(proc.returncode==0 and folder is not None,f'exit {proc.returncode}, see {log}')
            checkpoint(b,spec,rows,current,'RUNNING','检查状态、通信与 MP4')
            row=evaluate_case(folder,case,i)
            row['elapsed']=round(time.time()-current['started'],2)
            with (b/'completed.jsonl').open('a') as f:
                f.write(json.dumps(row)+'\n')
                f.flush()
                os.fsync(f.fileno())
            rows.append(row)
            current={}
            publish(b,rows)
            print(now(),row['run'],row['outcome'],row['elapsed'],flush=True)
        if phase=='gate':
            write(b/'gates.ok',now())
            checkpoint(b,spec,rows,{},'READY','前两轮通过，等待后台启动')
        else:
            checkpoint(b,spec,rows,{},'DONE','全部完成，结果见 report.md 和 results.csv')
    except BaseException as exc:
        write(b/'error.txt',traceback.format_exc())
        checkpoint(b,spec,rows,current,'ERROR',str(exc),True)
        raise


if __name__=='__main__':
    base.mkdir(exist_ok=True)
    with (base/'batch.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        mode=sys.argv[1]
        require(mode in ('gate','resume'),'use gate or resume')
        batch=init(time.strftime('b%Y%m%d_%H%M%S')) if mode=='gate' else (base/'latest').resolve()
        print(batch,flush=True)
        run(batch,mode)
