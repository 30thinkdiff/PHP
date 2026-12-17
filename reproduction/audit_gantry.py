"""Audit a recorded run without resimulating it. Inputs are original 100 Hz states."""
import json
import sys
from pathlib import Path

import mujoco as mj
import numpy as np


def audit(folder):
    model = mj.MjModel.from_binary_path(str(folder / "scene.mjb"))
    data = mj.MjData(model)
    rows = [r for r in map(json.loads,(folder / "sim.jsonl").read_text().splitlines()) if not r[2]]
    s = json.loads((folder / "summary.json").read_text())
    zvel = []
    for row in rows:
        data.qpos[:] = row[3]
        data.qvel[:] = row[4]
        mj.mj_kinematics(model, data)
        mj.mj_comPos(model, data)
        mj.mj_comVel(model, data)
        mj.mj_subtreeVel(model, data)
        zvel.append(data.subtree_linvel[1, 2])
    time = np.array([r[1] for r in rows])
    flight = np.array([not r[6] for r in rows])
    intervals = np.flatnonzero(np.diff(np.r_[False,flight,False])).reshape(-1,2)
    longest = max(intervals, key=lambda pair: pair[1]-pair[0], default=(0,0))
    i,j = longest
    stats = dict(run=folder.name,sha=s["sha"],gravity_z=float(model.opt.gravity[2]),
        mass_kg=mj.mj_getTotalmass(model),max_no_contact_s=round((j-i)*.01,3),
        flight_accel_z=round((zvel[j-2]-zvel[i+1])/(time[j-2]-time[i+1]),3) if j-i>5 else None,
        stop_delay_s=s.get("stop_delay"),stop_distance_m=s.get("stop_distance"),
        final_xyz=s["last_xyz"],fall_s=s["fall_s"],sim_hz=s["sim_hz"],policy_hz=s["policy_hz"])
    if len(rows[0])>7:
        force = np.asarray([r[7][:3] for r in rows])
        stats.update(samples=len(rows),residual_min_N=force.min(0).tolist(),
            residual_max_N=force.max(0).tolist(),weight_offset_pct=round(
                100*force[:,2].mean()/(stats["mass_kg"]*-stats["gravity_z"]),2))
    t = time-time[0]
    q = np.array([r[3] for r in rows])
    tilt = np.degrees(np.arccos(np.clip(1-2*(q[:,4]**2+q[:,5]**2),-1,1)))
    moving = (t>=2)&(t<8)
    if moving.any():
        stats.update(tilt_p95_deg_2_8=round(float(np.percentile(tilt[moving],95)),3),
            no_contact_pct_2_8=round(100*float(flight[moving].mean()),2))
    return stats


if __name__ == "__main__":
    print(json.dumps([audit(Path(d)) for d in sys.argv[1:]],indent=2))

