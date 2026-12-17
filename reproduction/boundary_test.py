"""Offline contract tests for selection, event schedule and archived receipts."""
from boundary_plan import make,SIZES,ARMS
from boundary_scene import event,read,SRC
from boundary_report import pairs,wilson
import itertools
for scenario in [0,1,2]:
    rows=[]
    for phase,n in SIZES.items():
        jobs=make(phase,rows)
        assert len(jobs)==n and len(set(str(c) for c in jobs))==n
        for i,c in enumerate(jobs):
            e=event(c)
            if e:
                assert e['mode']!=c['commands'][-1][1] and e['x']>0
            if len(c['seq'])==2:assert c['gap']>=1.5
            ok=[False,True,bool(i%3)][scenario]
            rows.append(dict(c,success=ok,first=ok,aligned2=ok,second=ok,triggered=bool(e),mesh=c['seq']))
    assert len(rows)==124 and len(pairs(rows[-24:]))==2
assert wilson(0,0)==(0.,1.)
p=SRC/'reproduction/boundary'
old=read(p/'audit48.json')
assert len(old)==48 and old[22]['fall'] and not old[6]['fall'] and old[6]['labels'][2]=='pass'
pilots=read(p/'pilot01/receipt.json')
assert all(r['score']['success'] and r['health']['max_residual_N']==0 for r in pilots)
assert pilots[1]['score']['events'][0]['peak_tilt']>75 and not pilots[1]['score']['fall']
assert pilots[2]['score']['switched']['trigger'][2] and [a[1] for a in pilots[2]['score']['commands']]==[0,1,6]
print('design, adaptive paths, archived fall, climb and event switch checks OK')
