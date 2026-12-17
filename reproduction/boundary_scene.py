"""Geometry, commands and quality checks for the frozen PHP policy."""
from pathlib import Path
import json, os, hashlib, subprocess as sp, sys
import numpy as np
import trimesh
from baseline_health import require

SRC=Path(__file__).resolve().parents[1]
ROOT=SRC.parent
BASE=ROOT/'boundary'
SOURCE=SRC/'thirdparty/holosoma/src/holosoma/holosoma/data/terrains/terrain.obj'

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def save(p,x):
    t=p.with_suffix(p.suffix+'.tmp')
    t.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False))
    t.replace(p)

def read(p):
    return json.loads(p.read_text())

def geometry(c,b):
    parts=sorted(trimesh.load(SOURCE,force='mesh').split(only_watertight=False),key=lambda a:a.bounds.mean(0)[0])
    floor=next(a for a in parts if a.extents[2]<.2)
    scene=floor.copy()
    lo=c['dist']
    boxes=[]
    for i,k in enumerate(c['seq']):
        height={'A':.38,'B':.76}[k]
        ob=next(a for a in parts if abs(a.extents[2]-height)<1e-3).copy()
        v=ob.vertices
        u=next(u for u in v-v[0] if abs(np.linalg.norm(u)-1)<.0001)
        theta=np.arctan2(u[1],u[0])%np.pi
        if theta>np.pi/2: theta-=np.pi
        center=ob.bounds.mean(0)
        ob.apply_translation([-center[0],-center[1],0])
        ob.apply_transform(trimesh.transformations.rotation_matrix(-theta,[0,0,1]))
        y=c['offset'] if i else 0.
        ob.apply_translation([lo+.5,y,0])
        require(ob.is_watertight and np.allclose(ob.extents,[1,1.5,height],atol=1e-4)
                and abs(ob.bounds[0,2])<.0001,'official terrain geometry changed')
        boxes.append(dict(lo=lo,hi=lo+1,y=y,h=height,width=1.5,source_x=float(center[0]),
                          rotated_deg=round(float(-np.degrees(theta)),5)))
        scene+=ob
        lo+=1+c['gap']
    require(len(boxes)==1 or c['gap']>=1.5,'unexpected clearance')
    p=b/'meshes'/("%s_%.2f_%.2f_%+.2f.obj"%(c['seq'],c['dist'],c['gap'],c['offset']))
    p.parent.mkdir(parents=True,exist_ok=True)
    obj=scene.export(file_type='obj')
    if not p.exists(): p.write_text(obj)
    require(p.read_text()==obj,'mesh drift')
    return dict(terrain=str(p),mesh=sha(p),source=sha(SOURCE),boxes=boxes,goal=boxes[-1]['hi']+1.5)

def case(phase,seq,mode,seed,gap=0,dist=3.,offset=0.):
    # Same time window across all matched arms.
    return dict(phase=phase,seq=seq,mode=mode,seed=seed,gap=gap,dist=dist,offset=offset,
                duration=18 if len(seq)==1 else 30,commands=[[0,0,'stand'],[2,int(mode[0]=='H'),'forward']])

def event(c):
    m=c['mode']
    if len(m)==1: return {}
    return dict(kind=m[2],x=c['dist']+({'P':-1.6,'N':-.8,'D':1.0,'T':1.0}[m[2]]),
                delay=.35 if m[2]=='T' else 0,mode=int(m[1]=='H'))

def execute(b,c,tag,log):
    env=dict(os.environ,PHP_BATCH='1',PHP_GANTRY='clear',SEED=str(c['seed']),TAG=tag,
             DURATION=str(c['duration']),TERRAIN=c['terrain'],LOWER='1.1',POSE='',
             COMMANDS=json.dumps(c['commands']),PHP_SWITCH=json.dumps(event(c)))
    with log.open('x') as stream:
        proc=sp.run(['timeout','-k','6',str(c['duration']+110),'bash','reproduction/episode.sh'],
                cwd=SRC,env=env,stdin=sp.DEVNULL,stdout=stream,stderr=sp.STDOUT)
        require(proc.returncode==0,f'exit {proc.returncode} {log}')
        d=Path(log.read_text().splitlines()[0])
        require(d.parent==ROOT/'runs' and all((d/f).exists() for f in
                ('done','policy_closed','policy_returned','sim_closed')),'incomplete shutdown')
        save(d/'case.json',c)
        for name,script in [('hsmujoco','metrics'),('hsinference','verify')]:
            sp.run([ROOT/'envs'/name/'bin/python','reproduction/'+script+'.py',d],check=True,cwd=SRC,
                    stdin=sp.DEVNULL,stdout=stream,stderr=sp.STDOUT,timeout=55)
        if event(c) and (d/'switched.json').exists():
            sw=read(d/'switched.json')
            c=dict(c,commands=c['commands']+[[sw['sec'],sw['mode'],'forward']])
        import baseline_health as bh
        bh.evaluate(d,c)
        require((d/'mesh.sha256').read_text().split()[0]==c['mesh'],'mesh receipt')
        return d

if __name__=='__main__':
    for c in [case('pilot','A','L',101),case('pilot','B','H',101,dist=4.),case('pilot','AA','LHD',101,4.)]:
        print(geometry(c,Path(sys.argv[1])))
