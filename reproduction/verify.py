"""Replay selected measured sensor/actor inputs for independent numerical checks."""
import os, json, sys
from pathlib import Path
import numpy as np
import onnxruntime as ort

def load(key):
    options=ort.SessionOptions()
    options.intra_op_num_threads=1
    options.inter_op_num_threads=1
    return ort.InferenceSession(os.environ[key],options,providers=["CPUExecutionProvider"])

backbone,student=load("BACKBONE"),load("STUDENT")
q0=np.array(json.loads(Path(__file__).with_name("interface.json").read_text())["default"])
for path in sys.argv[1:]:
    d=Path(path)
    inputs=np.load(d/"onnx_inputs.npz")
    rows=list(map(json.loads,(d/"policy.jsonl").read_text().splitlines()))
    states=list(map(json.loads,(d/"sim.jsonl").read_text().splitlines()))
    if len(states[0]) > 7 and "PHP_GANTRY=clear" in (d/"meta").read_text():
        force=np.asarray([s[7][:3] for s in states if not s[2]])
        if not force.size or not np.all(force==0):
            raise RuntimeError("Gantry release failed: residual force detected after disable")
    t=np.array([s[0] for s in states])
    errors=[]
    assert len(rows)==len(inputs["depth"])==len(inputs["obs"])
    for i in np.linspace(0,len(rows)-1,50,dtype=int):
        row=rows[i]
        obs=inputs["obs"][i]
        latent=backbone.run(None,{"depth_image":inputs["depth"][i:i+1]})[0][0]
        actions=student.run(["actions"],dict(obs=obs[None],time_step=np.zeros((1,1),np.float32)))[0][0].clip(-100,100)
        prev=rows[i-1][8] if i else np.zeros(29)
        matched=states[np.argmin(abs(t-row[0]))]
        errors.append([np.max(abs(latent-obs[108:])),np.max(abs(actions-row[8])),
            np.max(abs(actions+q0-row[9])),np.max(abs(obs[:29]-prev)),
            np.mean(abs(np.array(matched[3][7:36])-row[7][7:36]))])
    e=np.array(errors)
    result=dict(run=d.name,samples=len(e),max_abs_latent_action_target_history=e[:,:4].max(0).tolist(),
        median_nearest_joint_mae_rad=float(np.median(e[:,4])),provider=student.get_providers())
    assert e[:,:4].max()<1e-4 and np.median(e[:,4])<.05, result
    (d/"verification.json").write_text(json.dumps(result,indent=2))
    print(d.name, e[:,:4].max(),result["median_nearest_joint_mae_rad"])
