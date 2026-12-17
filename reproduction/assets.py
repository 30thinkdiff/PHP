"""Position two verified official obstacle meshes on a separate floor, no scaling."""
from pathlib import Path
import trimesh

root=Path(__file__).resolve().parents[2]
output=root/"runs"/"meshes"
output.mkdir(exist_ok=True)
for name in ["climb_58","climb_76"]:
    path=output/(name+".obj")
    mesh=trimesh.load(root/"databases"/"terrain"/name/"box.obj",force="mesh")
    assert mesh.is_watertight
    center=mesh.bounds.mean(axis=0)
    # Preserve the original heights relative to z=0, including submerged geometry.
    mesh.apply_translation([5-center[0],-center[1],0])
    ground=trimesh.creation.box((80,80,.1)).apply_translation((20,0,-.05))
    if not path.exists():
        (ground+mesh).export(path)
    print(path,mesh.bounds)
