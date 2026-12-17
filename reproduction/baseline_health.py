"""Sanity checks for the pinned single-robot D435i Classic deployment, independent of task outcome."""
import json
from pathlib import Path

import numpy as np

REF = json.loads(Path(__file__).with_name('interface.json').read_text())


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def check_model(m, body, out):
    import mujoco as mj
    mass = mj.mj_getTotalmass(m)
    names = [m.joint(i).name.removeprefix('robot_') for i in range(1,m.njnt)]
    require(names == REF['robot_order'] and m.nu == 29, "G1 joint mapping")
    require(np.allclose(m.opt.gravity,[0,0,-9.81]) and abs(mass-33.591142)<.001
            and not m.body_gravcomp.any() and not m.opt.disableflags, "gravity, mass or disabled physics")
    require(m.body(body).name == "robot_torso_link", "unexpected gantry attachment")
    require(m.ncam==1 and abs(m.cam_fovy[0]-58.5953)<.01, "D435i projection")
    require(np.allclose(m.cam_pos[0],[.01,.01,.44]) and np.allclose(m.cam_quat[0],[.60290764,.37585401,-.362958,-.60290764]),"D435i extrinsics")
    require(np.allclose(m.geom_friction[0],[.7,.005,.001]), "unexpected ground friction")
    require(np.allclose(m.actuator_ctrlrange,m.jnt_actfrcrange[1:])
            and np.all(m.actuator_ctrlrange[:,1]>0), "torque bounds")
    report = dict(mujoco=mj.__version__,dt=m.opt.timestep,gravity=m.opt.gravity.tolist(),mass=mass,
                  camera_fovy=m.cam_fovy.tolist(),camera_pos=m.cam_pos.tolist(),camera_quat=m.cam_quat.tolist(),
                  friction=m.geom_friction[0].tolist(),contact_pairs=int(m.npair),
                  joint_order=names,ctrlrange=m.actuator_ctrlrange.tolist(),gantry_body=m.body(body).name)
    (out/'model.json').write_text(json.dumps(report,indent=2))


def check_policy(policy):
    require(policy.rl_rate == 50, "policy frequency")
    require(list(policy.robot_config.dof_names)==REF['robot_order'], "policy joint ordering")
    for value,key in [(policy.robot_config.motor_kp,'kp'),(policy.robot_config.motor_kd,'kd'),
                      (policy.policy_action_scale,'action_scale'),(policy.default_dof_angles,'default')]:
        require(np.allclose(value,REF[key]), 'policy '+key)


def check_feet(m,data):
    feet=set()
    for c in data.contact:
        a,b=map(int,c.geom)
        for foot,floor in [(a,b),(b,a)]:
            if m.geom(floor).name=="floor" and c.dist<=1e-5:
                feet.add(m.body(m.geom_bodyid[foot]).name)
    require({'robot_left_ankle_roll_link','robot_right_ankle_roll_link'}<=feet,
            "missing bilateral foot contact at release")


def evaluate(d,case):
    def read(name):
        return json.loads((d/name).read_text())
    s=read('summary.json')
    v=read('verification.json')
    sim=[r for r in map(json.loads,(d/'sim.jsonl').read_text().splitlines()) if not r[2]]
    p=list(map(json.loads,(d/'policy.jsonl').read_text().splitlines()))
    t=np.array([r[0] for r in sim])-p[0][0]
    q=np.array([r[3] for r in sim])
    vel=np.array([r[4] for r in sim])
    tp=np.array([r[1] for r in p])
    dt=np.diff(tp)
    initial=(t>=0)&(t<1.8)
    upright=1-2*(q[:,4]**2+q[:,5]**2)
    drift=np.linalg.norm(q[initial,:2]-q[0,:2],axis=1).max()
    require(drift<.25 and q[initial,2].min()>.68 and upright[initial].min()>.9,
            'unstable initialization before first direction')
    require(abs(t[-1]-case['duration'])<.3 and 485<s['sim_hz']<515 and
            48<s['policy_hz']<52 and dt.max()<.20 and np.percentile(dt,99)<.045,'timing out of bounds')
    require(s['changed_frames']>=case['duration']*7 and s['depth_range'][1] <=.501
            and s['depth_range'][0]>=-.56 and s['depth_range'][0]<.4,'depth range or freshness')
    require(v['samples']==50 and v['provider']==['CPUExecutionProvider'],'missing independent ORT check')
    require(np.max(np.abs([r[7] for r in sim]))==0, 'post-release wrench')
    require(np.max(np.abs(np.linalg.norm(q[:,3:7],axis=1)-1))<1e-4, 'invalid orientation')
    require(np.isfinite(vel).all() and np.isfinite(q).all() and np.isfinite([r[5] for r in sim]).all(),
            'nonfinite state')
    offsets={'stand':0,'forward':1,'left_45':2,'right_45':4}
    for i,(start,mode,cmd) in enumerate(case['commands']):
        end=case['commands'][i+1][0] if i+1<len(case['commands']) else case['duration']
        codes=[x[2] for x in p if start+.05 < x[1] < end-.02]
        require(set(codes)=={offsets[cmd]+(5*mode if cmd!='stand' else 0)},'command mismatch')
    times=(t>=2)&(t<min(8,t[-1]))
    # Ground contact velocity at sampled foot points in world coordinates.
    import mujoco as mj
    model=mj.MjModel.from_binary_path(str(d/'scene.mjb'))
    data=mj.MjData(model)
    slip=[]
    for row in sim[::4]:
        if row[0]<p[0][0]+2: continue
        data.qpos[:]=row[3]
        data.qvel[:]=row[4]
        mj.mj_fwdPosition(model,data)
        for c in data.contact:
            a,b=map(int,c.geom)
            if model.geom(b).name=='floor': a,b=b,a
            body=model.geom_bodyid[b]
            if model.geom(a).name=='floor' and 'ankle_roll' in model.body(body).name and c.dist<=0:
                jac=np.zeros((3,model.nv))
                mj.mj_jac(model,data,jac,None,c.pos,body)
                slip.append(np.linalg.norm((jac@data.qvel)[:2]))
    health=dict(initial_drift_m=float(drift),max_policy_gap_ms=round(dt.max()*1e3,2),
                changed_depth_frames=s['changed_frames'],max_residual_N=0,sim_hz=s['sim_hz'],
                policy_hz=s['policy_hz'],tilt95_deg_2_8=round(np.percentile(np.degrees(
                np.arccos(np.clip(upright[times],-1,1))),95),2),
                contact_xy_median_mps=round(np.median(slip),4) if slip else None,
                contact_samples=len(slip),pelvis_vz_abs_max=round(abs(vel[:,2]).max(),4),
                joint_mae_rad=v['median_nearest_joint_mae_rad'])
    (d/'health.json').write_text(json.dumps(health,indent=2))
    return health
