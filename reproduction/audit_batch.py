"""Audit archived Sim2Sim records against the ordered plan, without running physics."""
import sys, json, hashlib, csv
from pathlib import Path
from statistics import median

def check(ok, why):
    if not ok:
        raise RuntimeError(why)

def read(path):
    return json.loads(path.read_text())

def audit(b):
    plan=read(b/'plan.json')
    rows=[json.loads(s) for s in (b/'completed.jsonl').read_text().splitlines()]
    check(len(rows)==len({r['run'] for r in rows})==len(plan['cases']), 'incomplete or duplicate runs')
    check(read(b/'status.json')['state']=='DONE', 'worker has not finished')
    with (b/'results.csv').open() as stream:
        check([r['run'] for r in csv.DictReader(stream)]==[r['run'] for r in rows], 'CSV mismatch')
    evidence=[]
    for i,(r,c) in enumerate(zip(rows,plan['cases']),1):
        d=b.parent.parent/'runs'/r['run']
        check(all(r[k]==c[k] for k in ('name','duration','seed')), f'order at {i}')
        s=read(d/'summary.json')
        v=read(d/'verification.json')
        h=read(d/'health.json')
        meta=(d/'meta').read_text()
        check(r['sha']==s['sha']==meta.splitlines()[1] and plan['submodule'] in meta,d)
        for p,digest in plan['assets'].items():
            if p.endswith('.onnx'):
                check(digest in meta,d)
        check(all((d/f).is_file() for f in ('done','sim_closed','policy_closed')),d)
        check(h['max_residual_N']==0 and v['samples']==50 and v['provider']==['CPUExecutionProvider'],d)
        digest=hashlib.sha256((d/'physics.mp4').read_bytes()).hexdigest()
        check(digest==(d/'video.sha256').read_text().split()[0],d)
        evidence.append(dict(index=i,run=d.name,video_sha256=digest,peak_rss_MiB=s['peak_rss_MiB'],
            median_cpu_cores=s['median_cpu_cores'],final_xyz=s['last_xyz'],sim_s=s['duration_s'],
            steps=s['steps'],replay_max_abs=max(map(abs,v['max_abs_latent_action_target_history'])),
            native_process_exit=(d/'policy_returned').is_file(),
            obstacles=[{k:o[k] for k in ('x','h','status','pass_s','y_at_x')} for o in s['obstacles']]))
    return dict(batch=b.name, samples=50*len(rows), peak_rss_MiB=max(e['peak_rss_MiB'] for e in evidence),
        median_cpu_cores=median(e['median_cpu_cores'] for e in evidence), evidence=evidence)

if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1]).resolve()),indent=2))
