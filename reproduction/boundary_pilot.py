from boundary_scene import *
import time
b=BASE/sys.argv[1]
b.mkdir(parents=True,exist_ok=False)
save(b/'start.json',dict(t=time.time(),sha=sp.check_output(['git','rev-parse','HEAD'],text=True).strip()))
for i,c in enumerate([case('pilot','A','L',101),case('pilot','B','H',101,dist=4.),case('pilot','AA','LHD',101,4.)],1):
    c.update(geometry(c,b))
    tag=f'{b.name}_{i}'
    save(b/(tag+'.json'),c)
    print(tag,c['seq'],c['mode'],time.ctime(),flush=True)
    d=execute(b,c,tag,b/(tag+'.log'))
    print(d,read(d/'health.json'),flush=True)
print('PILOT FINISHED',flush=True)
