"""Render recorded MuJoCo qpos from real closed-loop episodes at 25 fps simulation time."""
import json, sys, os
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
dashboard = os.getenv("PHP_BATCH")=="1"
size=(1344,540) if dashboard else (960,540)
if dashboard:
    import cv2
    cv2.setNumThreads(1)
    policy = list(map(json.loads,(p/"policy.jsonl").read_text().splitlines()))
    times = np.asarray([r[0] for r in policy])
    depth = np.load(p/"onnx_inputs.npz")["depth"]
    fixed=mj.MjvCamera()
    mj.mjv_defaultFreeCamera(m,fixed)
    fixed.distance,fixed.elevation,fixed.azimuth=7.,-18.,100.
    fixed.lookat[:]=[4.5,0.,.8]
    canvas=np.zeros((540,1344,3),np.uint8)
    names={0:"stand",1:"forward L",2:"left 45 L",4:"right 45 L",6:"forward H"}
    def label(x,y,t):
        cv2.putText(canvas,t,(x,y),cv2.FONT_HERSHEY_SIMPLEX,.53,(250,250,250),1,cv2.LINE_AA)
writer = ff.write_frames(str(p/"physics.mp4"),size,fps=25,codec="libx264",quality=7,
                         macro_block_size=1,output_params=["-threads","3","-movflags","+faststart"])
writer.send(None)
try:
    with mj.Renderer(m,height=540,width=960) as renderer:
        for stamp,t,supported,q,v,ctrl,contacts,*_ in rows[max(0,start-200)::4]:
            d.time,d.qpos[:],d.qvel[:],d.ctrl[:] = t,q,v,ctrl
            mj.mj_forward(m,d)
            cam.lookat[:] = [q[0]+.6,q[1],max(.65,q[2])]
            renderer.update_scene(d,camera=cam)
            frame=renderer.render()
            if not dashboard:
                writer.send(frame)
                continue
            canvas[:,:960]=frame
            canvas[:,960:]=[14,25,37]
            renderer.update_scene(d,camera=fixed)
            canvas[28:244,960:]=cv2.resize(renderer.render(),(384,216),interpolation=cv2.INTER_AREA)
            k=np.searchsorted(times,stamp,side="right")-1
            if k>=0:
                tile=np.clip((depth[k]+.5)*255,0,255).astype(np.uint8)
                canvas[280:512,978:1326]=cv2.resize(tile,(348,232),interpolation=cv2.INTER_NEAREST)[:,:,None]
            label(975,20,"Fixed view   /   x = 4.5 m")
            label(975,268,"D435i input   /   dark = near")
            label(975,532,"Depth sample %d" % k if k>=0 else "Waiting for policy")
            canvas[:38,:960]//=3
            cmd="gantry" if supported else ("initializing" if k<0 else names.get(policy[k][2],str(policy[k][2])))
            label(14,25,f"{stamp-times[0]:5.2f}s   {cmd}    xy=({q[0]:.2f}, {q[1]:.2f})    pelvis={q[2]:.2f}m    v={np.linalg.norm(v[:2]):.2f}m/s    contacts={len(contacts)}")
            writer.send(canvas)
finally:
    writer.close()
print(ff.count_frames_and_secs(str(p/"physics.mp4")))
