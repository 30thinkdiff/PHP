"""Read-only final receipt and state audit, from AutoDL /root/autodl-tmp/php."""
import json,sys,hashlib,collections
import numpy as np
from pathlib import Path
from itertools import groupby
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def check(ok,item):
    if not ok:raise ValueError(item)
def verify(stage):
    b=Path('boundary')/('cb20261217_'+stage)
    version=read(b/'version.json')
    rows=list(map(json.loads,(b/'rows.jsonl').read_text().splitlines()))
    check(len(rows)==(124 if stage=='01' else 24) and read(b/'status.json')['state']=='DONE','incomplete')
    if stage=='01':
        check(hashlib.sha256(b''.join((b/'rows.jsonl').read_bytes().splitlines(True)[:43])).hexdigest()==version['original_rows_sha256'],'first43')
    plan=sum([read(b/(k+'.plan.json')) for k in dict.fromkeys(r['phase'] for r in rows)],[])
    check(len(plan)==len(rows)==len(set(r['run'] for r in rows)), 'counts')
    for j,(c,r) in enumerate(zip(plan,rows),1):
        number=j+(124 if stage=='02' else 0)
        d=Path('runs')/r['run']
        check(all(r[k]==v for k,v in c.items()),d)
        runtime=version['previous'] if number<=43 else version['sha']
        meta=(d/'meta').read_text()
        check(runtime==r['sha']==meta.splitlines()[1] and all(h in meta for h in version['assets'].values()),d)
        check(all((d/k).exists() for k in ['done','sim_closed','policy_closed','policy_returned']),d)
        check(number<=43 or (d/'sim_returned').exists(),d)
        check(digest(Path(r['terrain']))==r['mesh'] and r['source']==version['source'],d)
        check(not r.get('video_error') and (not r.get('video') or digest(d/'physics.mp4')==r['video']),d)
        v=read(d/'verification.json')
        check(v['samples']==50 and max(v['max_abs_latent_action_target_history'])<1e-4 and r['health']['max_residual_N']==0,d)
        s=read(d/'boundary.json')
        check(s['success']==r['success'] and s['reason']==r['reason'],d)
        tr=np.array(s['trace'])
        for i,e in enumerate(r['events']):
            for key in ['center','entry','exit']:
                if e[key]:check(e[key]['t']<=r['duration']+.1,d)
        # Independent ingress anchor before earliest acceleration trigger, at X=1.25 for all BB.
        prec={}
        if r['seq']=='BB':
            p=np.array([json.loads(line)[:7] for line in open(d/'policy.jsonl')])
            state=next(a for a in map(json.loads,open(d/'sim.jsonl')) if not a[2] and a[3][0]>=1.25)
            q=state[3];w,x,y,z=q[3:7]
            yaw=np.degrees(np.arctan2(2*(w*z+x*y),1-2*(y*y+z*z)))
            sample=max(0,np.searchsorted(p[:,0],state[0],side='right')-1)
            depth=np.load(d/'onnx_inputs.npz')['depth']
            left=lambda a:float(a[:,:29].mean())
            right=lambda a:float(a[:,58:].mean())
            frame=depth[sample]
            prec=dict(y=q[1],yaw=yaw,speed=np.linalg.norm(state[4][:2]),height=q[2],
                cmd=p[sample,2],t=p[sample,1],depth_mean=frame.mean().item(),lr=left(frame)-right(frame))
            second=r['events'][1]['entry']
            if second:
                i=max(0,np.searchsorted(p[:,1],second['t'],side='right')-1)
                prec.update(next_lr=left(depth[i])-right(depth[i]),next_mean=depth[i].mean().item())
        # Exact contact intervals from the event summary. The graph is decimated to 10 Hz.
        short=dict(index=number,pre=prec,**r)
        if stage=='02' and r['seed'] in (201,202): short['trace']=s['trace']
        print(json.dumps(short,allow_nan=False,default=lambda x:x.item()),flush=True)

if __name__=='__main__':verify(sys.argv[1])
