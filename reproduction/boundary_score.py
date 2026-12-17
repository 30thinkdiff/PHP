"""Read-only local event score. No latent intention or global fall propagation."""
import json
import numpy as np
import mujoco as mj
from scipy.spatial import ConvexHull
from boundary_scene import read,require

def first(mask):
    ii=np.flatnonzero(mask)
    return int(ii[0]) if ii.size else None

def sustained(mask,n,amount=None):
    if len(mask)<n: return np.array([],dtype=int)
    return np.flatnonzero(np.convolve(mask.astype(int),np.ones(n),mode='valid')>=(amount or n))

def boxes(m):
    out=[]
    for g in range(m.ngeom):
        if m.geom_bodyid[g]!=0 or m.geom_type[g]!=mj.mjtGeom.mjGEOM_MESH: continue
        mesh=m.mesh(m.geom_dataid[g])
        rot=np.empty(9)
        mj.mju_quat2Mat(rot,m.geom_quat[g])
        a=int(mesh.vertadr[0])
        v=m.mesh_vert[a:a+int(mesh.vertnum[0])]@rot.reshape(3,3).T+m.geom_pos[g]
        l,h=v.min(axis=0),v.max(axis=0)
        if h[2]<.01: continue
        eq=ConvexHull(v[:,:2]).equations
        mid=(l[0]+h[0])/2
        bounds=[max(-(i*mid+k)/j for i,j,k in eq if j< -1e-6),
                min(-(i*mid+k)/j for i,j,k in eq if j>1e-6)]
        out.append((g,l[0],h[0],h[2],*bounds))
    return sorted(out,key=lambda a:a[1])

def score(d,c=None):
    s=[r for r in map(json.loads,(d/'sim.jsonl').read_text().splitlines()) if not r[2]]
    p=np.array([r[:7] for r in map(json.loads,(d/'policy.jsonl').read_text().splitlines())])
    t=np.array([r[0] for r in s])-p[0,0]
    q=np.array([r[3] for r in s])
    vel=np.array([r[4][:3] for r in s])
    x,y,z,w,a,b,k=q[:,:7].T
    yaw=np.degrees(np.arctan2(2*(w*k+a*b),1-2*(b*b+k*k)))
    up=1-2*(a*a+b*b)
    tilt=np.degrees(np.arccos(np.clip(up,-1,1)))
    speed=np.linalg.norm(vel[:,:2],axis=1)
    idx=np.arange(len(s))
    m=mj.MjModel.from_binary_path(str(d/'scene.mjb'))
    obs=boxes(m)
    if c:
        require(len(obs)==len(c['boxes']),'wrong number of obstacles')
        for (_,lo,hi,h,yl,yr),o in zip(obs,c['boxes']):
            require(np.allclose([lo,hi,h,yl,yr],[o['lo'],o['hi'],o['h'],o['y']-.75,o['y']+.75],atol=1e-4),
                    'geometry does not match generated plan')
    names=read(d/'geoms.json')
    ground={g for g in range(m.ngeom) if m.geom(g).name=='floor'}
    support=np.zeros(len(s),bool)
    hard=support.copy()
    hits={g:{} for g,*_ in obs}
    touch=np.zeros(len(s),int)
    for i,row in enumerate(s):
        for g,j,dist in row[6]:
            if dist>1e-5: continue
            if names[j]=='world': g,j=j,g
            if names[g]!='world': continue
            name=names[j].removeprefix('robot_').removesuffix('_link')
            if 'ankle_roll' in name: support[i]=True
            if g in ground and ('torso' in name or 'pelvis' in name or 'head' in name):hard[i]=True
            if g in hits:
                hits[g].setdefault(name,[]).append(i)
                touch[i]=g+1
    # 100 Hz records. High tilt alone means neither a fall nor a failure.
    collapsed=(z<.30)&((up<.45)|hard)
    fall_idx=np.union1d(sustained(collapsed,40,35),sustained((z<.43)&hard,25,20))
    falls=np.zeros(len(s),bool)
    falls[fall_idx]=True
    def state(i):
        if i is None:return None
        j=max(0,np.searchsorted(p[:,0],s[i][0],side='right')-1)
        return dict(t=t[i],x=x[i],y=y[i],z=z[i],speed=speed[i],vx=vel[i,0],vy=vel[i,1],
            vz=vel[i,2],yaw=yaw[i],tilt=tilt[i],foot=bool(support[i]),cmd=int(p[j,2]),depth_mean=p[j,6])
    events=[]
    for g,lo,hi,h,yl,yr in obs:
        mid=(lo+hi)/2
        approach=first(x>=lo-.65)
        center=first(x>=mid)
        leave=first(x>=hi+.10)
        landing=first((idx>=leave)&support&(z>.43)&(up>.30)) if leave is not None else None
        contact=hits[g]
        flat=[i for arr in contact.values() for i in arr]
        begin=first(x>=lo-1.15)
        stop=min(len(s),leave+60) if leave is not None else len(s)
        active=(idx>=(begin if begin is not None else len(s)))&(idx<stop)
        y0=(yl+yr)/2
        inside=center is not None and yl<=y[center]<=yr
        aligned=None if approach is None else bool(yl<=y[approach]<=yr)
        high=(z>h+.06)
        over=(x>=lo)&(x<=hi)&(y>=yl)&(y<=yr)&high
        crossing=inside and z[center]>h+.06 and np.sum(over&active)>=5
        effort=bool(crossing or any(('ankle' in name or 'knee' in name) and
                        any(active[j] for j in js) for name,js in contact.items()) or
                        np.any(active&(x>=lo-.40)&(x<=hi)&(y>=yl)&(y<=yr)&(z>.91)))
        local_fall=bool(np.any(falls&active))
        if center is not None and not inside: label='side'
        elif begin is None: label='unreached'
        elif local_fall: label='attempt_fall' if effort else 'fall_before_attempt'
        elif leave is not None and crossing:
            if leave+50>=len(s): label='timeout'
            elif np.any((z[leave:leave+50]<.36)&(up[leave:leave+50]<.4)): label='review'
            else: label='pass'
        elif leave is not None: label='review'
        elif effort: label='attempt_stalled' if np.median(speed[-100:])<.2 else 'timeout'
        elif np.median(speed[-100:])<.2: label='no_attempt_evidence'
        else: label='timeout'
        events.append(dict(label=label,attempt_proxy=effort,fall=local_fall,aligned=aligned,inside=bool(inside),
            h=h,lo=lo,hi=hi,y0=y0,halfwidth=(yr-yl)/2,entry=state(approach),center=state(center),
            exit=state(leave),support=state(landing),contact={name:[t[min(js)],t[max(js)]] for name,js in contact.items()},
            peak_tilt=float(tilt[active].max()) if active.any() else None,
            contact_samples=len(set(flat)),alarm=bool(np.any(active&((up<.25)|(z<.4))))))
    gap={}
    if len(obs)==2:
        midgap=(obs[0][2]+obs[1][1])/2
        window=(x>obs[0][2])&(x<obs[1][1])
        if window.any():
            gap=dict(mid=state(first(x>=midgap)),mean_speed=speed[window].mean(),peak_tilt=tilt[window].max(),
                     support_frac=support[window].mean(),time_in_gap=window.sum()*.01)
    # Goal at +1.5 m after last far edge, within a 3 m wide target strip.
    dest=obs[-1][2]+1.5 if obs else None
    target=first((x>=dest)&(x<=dest+1)&(abs(y-events[-1]['y0'])<=1.5)&(z>.43)&(up>.3)) if obs else None
    firstfall=first(falls)
    goal=target is not None and (firstfall is None or firstfall>target)
    clear=all(e['label']=='pass' for e in events)
    ok=bool(events and goal and clear)
    reason=next((e['label'] for e in events if e['label']!='pass'),
                'success' if ok else 'fall' if firstfall is not None else
                'outside_goal' if dest and x.max()>=dest else 'timeout')
    commands=[[float(p[i,1]),int(p[i,2])] for i in [0,*list(np.flatnonzero(np.diff(p[:,2]))+1)]]
    graph=np.column_stack([t,x,y,z,yaw,tilt,speed,support,touch])
    result=dict(events=events,success=ok,goal=goal,reason=reason,goal_state=state(target),
        fall=state(firstfall),start=state(first(t>=2)),end=state(len(t)-1),gap_state=gap,
        commands=commands,switched=read(d/'switched.json') if (d/'switched.json').exists() else None,
        trace=graph[::10].round(3).tolist())
    return json.loads(json.dumps(result,default=lambda u:u.item(),allow_nan=False))
