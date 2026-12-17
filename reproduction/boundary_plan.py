"""Predeclared adaptive design. All selections use discovery data only."""
import random
from statistics import mean
from boundary_scene import case

SIZES={'P1':24,'E1':16,'E2':12,'E4':32,'FINE':8,'E3':8,'P3':24}
ARMS=['L','H','LHP','HLP','LHN','HLN','LHD','HLD']
def make(phase,rows):
    jobs=[]
    rng=random.Random(7823+list(SIZES).index(phase))
    def block(seq,modes,seeds,gap=0,dist=3.,offset=0.):
        for seed in seeds:
            arms=list(modes)
            rng.shuffle(arms)
            jobs.extend(case(phase,seq,m,seed,gap,dist,offset) for m in arms)
    if phase=='P1':
        for seed in range(111,114):
            arms=[(seq,m,d) for seq in 'AB' for m,d in [('L',2.),('L',3.),('H',3.),('H',4.25)]]
            rng.shuffle(arms)
            for seq,m,d in arms: block(seq,[m],[seed],dist=d)
    if phase=='E1':
        for gap in (4.,3.,2.,1.5):block('AA','LH',[121,122],gap)
    if phase=='E2':
        for seq in ('AB','BA','BB'):block(seq,'LH',[121,122],3.)
    def subset(phases,seq,gap):
        return [r for r in rows if r['phase'] in phases and r['seq']==seq and r['gap']==gap]
    def rate(group,key='success'):return mean(int(r[key]) for r in group)
    if phase=='E4':
        # Prefer AA and one higher combination with first clearance and B alignment.
        def priority(seq,gap):
            g=subset(('E1','E2'),seq,gap)
            both=mean(int(r['first'] and r['aligned2']==True) for r in g)
            singles=[rate([r for r in rows if r['phase']=='P1' and r['seq']==o and r['dist']==3.],'first') for o in seq]
            return (min(singles)+both+1-abs(rate(g)-.5)*2,rate(g,'first'),gap)
        aa=max([4.,3.,2.,1.5],key=lambda x:priority('AA',x))
        other=max(['AB','BA','BB'],key=lambda s:priority(s,3.))
        for seq,gap in [('AA',aa),(other,3.)]:
            block(seq,ARMS,[141,142],gap)
    if phase=='FINE':
        gaps=[4.,3.,2.,1.5]
        def diff(pair):
            return max(abs(rate([r for r in subset(['E1'],'AA',g) if r['mode']==m])-
                           rate([r for r in subset(['E1'],'AA',h) if r['mode']==m]))
                       for g,h in [pair] for m in 'LH')
        pair=max(zip(gaps,gaps[1:]),key=diff)
        block('AA','LH',range(151,155),mean(pair))
    if phase=='E3':
        for offset in (-.35,.35):block('AA','LH',[121,122],3.,offset=offset)
    if phase=='P3':
        # Compare best constant against best actually triggered switch. All assignments count.
        for seq,gap in sorted(set((r['seq'],r['gap']) for r in rows if r['phase']=='E4')):
            g=subset(['E4'],seq,gap)
            def rank(m):
                ss=[r for r in g if r['mode']==m]
                return rate(ss),rate(ss,'second'),rate(ss,'first')
            base=max(ARMS[:2],key=rank)
            eligible=[m for m in ARMS[2:] if any(r['mode']==m and r['triggered'] for r in g)]
            alt=max(eligible,key=rank) if eligible else ('H' if base=='L' else 'L')
            for i in range(6):
                for m in ([base,alt] if i%2==0 else [alt,base]):
                    c=case('P3',seq,m,171+i,gap)
                    c['arm']='constant' if m==base else 'alternative'
                    jobs.append(c)
    assert len(jobs)==SIZES[phase]
    return jobs
