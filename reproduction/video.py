"""Render recorded MuJoCo qpos from real closed-loop episodes at 25 fps simulation time."""
import json, sys
from pathlib import Path
import numpy as np
import mujoco as mj
import imageio_ffmpeg as ff

p = Path(sys.argv[1])
m = mj.MjModel.from_binary_path(str(p/"scene.mjb"))
d = mj.MjData(m)
m.vis.global_.offwidth = 960
m.vis.global_.offheight = 540
cam = mj.MjvCamera()
mj.mjv_defaultFreeCamera(m,cam)
cam.distance,cam.elevation,cam.azimuth = 3.6,-16,108
rows = [json.loads(x) for x in (p/"sim.jsonl").read_text().splitlines()]
start = next((i for i,x in enumerate(rows) if not x[2]),0)
writer = ff.write_frames(str(p/"physics.mp4"),(960,540),fps=25,codec="libx264",quality=7,
                         macro_block_size=1,output_params=["-threads","3","-movflags","+faststart"])
writer.send(None)
try:
    with mj.Renderer(m,height=540,width=960) as renderer:
        for _,t,_,q,v,ctrl,*_ in rows[max(0,start-200)::4]:
            d.time,d.qpos[:],d.qvel[:],d.ctrl[:] = t,q,v,ctrl
            mj.mj_forward(m,d)
            cam.lookat[:] = [q[0]+.6,q[1],max(.65,q[2])]
            renderer.update_scene(d,camera=cam)
            writer.send(renderer.render())
finally:
    writer.close()
print(ff.count_frames_and_secs(str(p/"physics.mp4")))
