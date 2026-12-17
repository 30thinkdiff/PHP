"""Pre-register the cases and create only missing local single-box meshes."""
import hashlib, math
from pathlib import Path
import trimesh


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def plan(root):
    cases=[]
    meshes=root/'runs'/'meshes'
    meshes.mkdir(exist_ok=True)
    stand=[0,0,"stand"]
    def add(name,seconds,actions,terrain='plane',yaw=0):
        angle=math.radians(yaw/2)
        pose=f"0 0 0.8 0 0 {math.sin(angle)} {math.cos(angle)}" if yaw else ""
        cases.append(dict(name=name,duration=seconds,terrain=str(terrain),
                          commands=[stand]+actions,pose=pose,yaw=yaw))
    def box(name,h=.38,x=5,mode=0,yaw=0,start=2,left=False,asset=None):
        mesh=meshes/(asset+'.obj' if asset else f'h{h}_x{x}.obj')
        if not mesh.exists() and not asset:
            floor=trimesh.creation.box((80,80,.1)).apply_translation((20,0,-.05))
            obj=trimesh.creation.box((1,1.5,h)).apply_translation((x,0,h/2))
            (floor+obj).export(mesh)
        scene=trimesh.load(mesh,force='mesh')
        parts=scene.split(only_watertight=False)
        assert len(parts)==2 and all(a.is_watertight for a in parts),mesh
        assert abs(scene.bounds[1,2]-h)<.01 and abs(max(parts,key=lambda p:p.bounds[1,2]).bounds[:,0].mean()-x)<.001
        actions=([[start,0,'left_45'],[start+.55,0,'forward']] if left else [[start,mode,'forward']])
        add(name,start+(14 if h>=.58 else 10),actions,mesh,yaw)
    add('flat',26,[[2,0,'forward'],[4,0,'left_45'],[5,0,'forward'],[6,1,'forward'],[8,1,'stand']])
    box('base')
    add('stand',10,[])
    add('stop',15,[[2,0,'forward'],[5,0,'stand']])
    add('restart',18,[[2,0,'forward'],[4,0,'stand'],[8,0,'right_45'],[9,0,'forward'],[11,0,'stand']])
    add('faststop',16,[[2,1,'forward'],[6,1,'stand']])
    for mode in [0,1]:
        add(['course','fastcourse'][mode],32,[[2,mode,'forward']],'default')
    for h in [.2,.58,.76]: box(f'h{round(h*100)}',h=h)
    for x in [2,3,3.5,4]: box(f'x{round(x*10)}',x=x)
    box('fast',mode=1)
    box('left',left=True)
    box('late',start=3)
    for angle in [10,-10,20,-20]: box('yaw'+('p' if angle>0 else 'm')+str(abs(angle)),yaw=angle)
    for h in [58,76]: box('asset'+str(h),h=h/100,asset='climb_'+str(h))
    assert len(cases)==24
    return [dict(c,seed=seed) for seed in (42,43) for c in cases]
