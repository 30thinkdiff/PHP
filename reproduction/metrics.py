"""Summarize the recorded physical state, irrespective of success."""
import json, sys
from pathlib import Path
import numpy as np
import mujoco as mj

def summarize(d):
    s=[x for x in map(json.loads,(d/"sim.jsonl").read_text().splitlines()) if not x[2]]
    p=list(map(json.loads,(d/"policy.jsonl").read_text().splitlines()))
    r=np.loadtxt(d/"resources")
    stamp=np.array([x[0] for x in s])
    t=stamp-p[0][0]
    q=np.array([x[3] for x in s])
    v=np.array([x[4] for x in s])
    speed=np.linalg.norm(v[:,:2],axis=1)
    upright=1-2*(q[:,4]**2+q[:,5]**2)
    falling=(q[:,2]<.4)|(upright<.25)
    falls=np.flatnonzero(np.convolve(falling.astype(int),np.ones(25),mode="valid")>=25)
    dp=np.array([x[:7] for x in p])
    cmd=dp[:,2].astype(int)
    change=np.flatnonzero(np.diff(cmd)!=0)+1
    indices=np.clip(np.searchsorted(stamp,dp[:,0]),0,len(s)-1)
    m=mj.MjModel.from_binary_path(str(d/"scene.mjb"))
    segments=[]
    for start,end in zip([0,*change],[*change,len(p)]):
        sl=slice(indices[start],indices[end] if end<len(p) else len(s))
        a=q[sl]
        segments.append(dict(command=int(cmd[start]),t=dp[start,1],xy=a[0,:2].tolist(),
            delta=(a[-1,:2]-a[0,:2]).tolist(),vxy0=v[sl][0,:2].tolist(),median_speed=np.median(speed[sl])))
    floor_ids={i for i in range(m.ngeom) if m.geom_bodyid[i]==0 and m.geom(i).name=="floor"}
    feet={i for i in range(m.ngeom) if "ankle_roll" in m.body(m.geom_bodyid[i]).name}
    grounded=np.array([any((i in floor_ids and j in feet) or (j in floor_ids and i in feet)
                           for i,j,_ in x[-1]) for x in s])
    obstacles=[]
    # World-X box score is undefined for the bundled Y-oriented slope.
    slope="terrain_slope.obj" in (d/"meta").read_text()
    for g in range(0 if slope else m.ngeom):
        if m.geom_bodyid[g]!=0 or m.geom_type[g]!=mj.mjtGeom.mjGEOM_MESH: continue
        mesh=m.mesh(m.geom_dataid[g])
        rot=np.empty(9)
        mj.mju_quat2Mat(rot,m.geom_quat[g])
        i=int(mesh.vertadr[0])
        vertices=m.mesh_vert[i:i+int(mesh.vertnum[0])]@rot.reshape(3,3).T+m.geom_pos[g]
        lo,hi=vertices.min(0),vertices.max(0)
        if hi[2]<.01: continue
        center=(hi+lo)*.5
        cross=np.flatnonzero(q[:,0]>=center[0])
        k=cross[0] if len(cross) else None
        near=(q[:,0]>=lo[0]-.2)&(q[:,0]<=hi[0]+.2)
        hit=sorted({m.body(m.geom_bodyid[j if i==g else i]).name for x in s for i,j,_ in x[-1] if g in (i,j)})
        exit_frames=np.flatnonzero(q[:,0]>hi[0]+.25)
        status="unreached"
        passed=None
        if k is not None:
            # For rotated obstacles test against the slice at center x via the convex hull.
            from scipy.spatial import ConvexHull
            hull=ConvexHull(vertices[:,:2])
            inside=np.all(hull.equations[:,:2]@np.array([center[0],q[k,1]])+hull.equations[:,2]<=1e-4)
            if not inside: status="off_line"
            elif not len(exit_frames): status="incomplete"
            else:
                j=exit_frames[0]
                landing=np.flatnonzero((np.arange(len(q))>=j)&grounded&(q[:,2]<1.12)&(upright>.7))
                if len(falls) and falls[0]<=j+100: status="fall"
                elif not len(landing) or landing[0]+100>=len(q): status="unconfirmed"
                elif np.any(falling[landing[0]:landing[0]+100]): status="unstable"
                else:
                    status="pass"
                    passed=t[landing[0]]
        if len(falls) and (k is None or falls[0]<k): status="fell_before"
        obstacles.append(dict(x=center[0],h=hi[2],status=status,contact=hit,pass_s=passed,
             y_at_x=q[k,1] if k is not None else None,z_max=q[near,2].max() if near.any() else None))
    cpu=np.diff(r[:,1])/np.diff(r[:,0])
    result=dict(run=d.name,sha=(d/"meta").read_text().splitlines()[1],duration_s=t[-1],
        steps=len(p),policy_hz=(len(p)-1)/np.ptp(dp[:,0]),sim_hz=(s[-1][1]-s[0][1])/.002/np.ptp(stamp),
        wall_s=r[-1,0]-r[0,0],infer_ms_p50_p95=np.percentile(dp[:,3],[50,95]).tolist(),
        depth_range=[dp[:,4].min(),dp[:,5].max()],peak_gpu_MiB=r[:,3].max(),peak_gpu_pct=r[:,4].max(),
        peak_rss_MiB=r[:,2].max()/2**20,median_cpu_cores=np.median(cpu[cpu>=0]),
        last_xyz=q[-1,:3].tolist(),min_z=q[:,2].min(),last_speed=np.median(speed[-100:]),
        fall_s=t[falls[0]] if len(falls) else None,segments=segments,obstacles=obstacles)
    if len(change) and cmd[-1]==0:
        k=indices[change[-1]]
        stopped=np.flatnonzero((np.convolve((speed<.1).astype(int),np.ones(100),"valid")>=95))
        stopped=stopped[stopped>=k]
        if len(stopped):
            j=stopped[0]
            result.update(stop_delay=t[j]-t[k],stop_distance=np.linalg.norm(q[j,:2]-q[k,:2]))
    if (d/"onnx_inputs.npz").exists():
        inputs=np.load(d/"onnx_inputs.npz")
        assert len(inputs["obs"])==len(p)
        result.update(changed_frames=int(np.any(np.diff(inputs["depth"],axis=0)!=0,axis=(1,2)).sum()))
    def rounded(x):
        if isinstance(x,dict): return {k:rounded(v) for k,v in x.items()}
        if isinstance(x,list): return list(map(rounded,x))
        return round(float(x),4) if isinstance(x,(np.floating,float)) else x
    result=rounded(result)
    (d/"summary.json").write_text(json.dumps(result,indent=2))
    print(d.name,result["last_xyz"],result["fall_s"],[o["status"] for o in result["obstacles"][:4]],result.get("stop_delay"))

for name in sys.argv[1:]:
    summarize(Path(name))
