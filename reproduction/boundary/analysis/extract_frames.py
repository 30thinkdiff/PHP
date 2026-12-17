"""Capture numeric actor inputs for the first triad, not new rollouts."""
import numpy as np,json,sys
from pathlib import Path
base=Path('boundary/cb20261217_02')
out={}
for r in json.load(open(base/'timing.json'))[:3]:
    d=Path('runs')/r['run']
    frames=np.load(d/'onnx_inputs.npz')['depth']
    p=np.array([json.loads(l)[:3] for l in open(d/'policy.jsonl')])
    rows=[x for x in map(json.loads,open(d/'sim.jsonl')) if not x[2]]
    stamps=[]
    for x in [1.25,4.10,5.8,6.35]:
        row=next(a for a in rows if a[3][0]>=x)
        k=max(0,np.searchsorted(p[:,0],row[0],side='right')-1)
        stamps.append(k)
    out[r['mode']]=frames[stamps]
    out[r['mode']+'_sec']=p[stamps,1]
    out[r['mode']+'_cmd']=p[stamps,2]
    names=json.load(open(d/'geoms.json'))
    contacts=[]
    for row in rows:
        cs=set()
        for a,b,dist in row[6]:
            if dist>1e-5: continue
            if names[b]=='world': a,b=b,a
            if names[a]=='world':
                if 'ankle' in names[b]:cs.add(0)
                if 'knee' in names[b]:cs.add(1)
                if 'hand' in names[b]:cs.add(2)
        contacts.append([row[0]-p[0,0]]+[int(i in cs) for i in range(3)])
    out[r['mode']+'_contact']=np.array(contacts)
np.savez_compressed(sys.stdout.buffer,**out)
