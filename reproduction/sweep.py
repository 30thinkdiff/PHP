"""Small fixed one-factor comparisons. No retries or replacement of failed outcomes."""
import os,json,subprocess,sys
from pathlib import Path
import trimesh

src=Path(__file__).resolve().parents[1]
root=src.parent
meshdir=root/"runs"/"meshes"
meshdir.mkdir(exist_ok=True)
cases=[
    ("base",.38,5,0,"forward",2),
    ("low",.20,5,0,"forward",2),
    ("mid",.58,5,0,"forward",2),
    ("high",.76,5,0,"forward",2),
    ("near",.38,3.5,0,"forward",2),
    ("fast",.38,5,1,"forward",2),
    ("left",.38,5,0,"left_45",2),
    ("late",.38,5,0,"forward",3),
]
for name,height,distance,mode,direction,start in cases:
    if len(sys.argv)>1 and name not in sys.argv[1:]: continue
    mesh=meshdir/f"h{height}_x{distance}.obj"
    ground=trimesh.creation.box((80,80,.1)).apply_translation((20,0,-.05))
    step=trimesh.creation.box((1,1.5,height)).apply_translation((distance,0,height/2))
    if not mesh.exists(): (ground+step).export(mesh)
    cmd=[[0,0,"stand"],[start,mode,direction]]
    if direction!="forward": cmd.append([start+.55,mode,"forward"])
    env=dict(os.environ,SEED="42",TERRAIN=str(mesh),COMMANDS=json.dumps(cmd),TAG="s_"+name,DURATION=str(start+10))
    subprocess.run(["bash","reproduction/episode.sh"],cwd=src,env=env,check=True)
    folder=sorted((root/"runs").glob("*-s_"+name))[-1]
    for script in ("metrics","video"):
        subprocess.run([sys.executable,"reproduction/"+script+".py",str(folder)],cwd=src,check=True)
