"""Offline interface check. Closed-loop measurements are collected by hooks.py."""
import os, json, time, resource
import numpy as np
import onnxruntime as ort
from holosoma_inference.config.config_values.inference import g1_wbt_distillation_d435i as cfg

def inspect_model(key, feed):
    s = ort.InferenceSession(os.environ[key], providers=["CPUExecutionProvider"])
    timings = []
    for i in range(110):
        start = time.perf_counter_ns()
        y = s.run(None, feed)
        if i >= 10:
            timings.append((time.perf_counter_ns() - start) / 1e6)
    assert all(np.isfinite(a).all() for a in y)
    info = dict(provider=s.get_providers(), inputs={k:list(x.shape) for k,x in feed.items()},
                outputs={k.name:list(x.shape) for k,x in zip(s.get_outputs(),y)},
                median_p95_ms=np.percentile(timings,[50,95]).tolist(), first_output=y[0].tolist())
    return info, y[0], s.get_modelmeta().custom_metadata_map

depth, latent, _ = inspect_model("BACKBONE",dict(depth_image=np.zeros((1,58,87),np.float32)))
obs = np.zeros((1,140),np.float32)
obs[0,92], obs[0,93], obs[:,108:] = -1, 1, latent
student, actions, meta = inspect_model("STUDENT", dict(obs=obs,time_step=np.zeros((1,1),np.float32)))
assert actions.shape == (1,29)
robot = cfg.robot
print(json.dumps(dict(ort=ort.__version__,depth=depth,student=student,policy_hz=cfg.task.rl_rate,
    robot_order=robot.dof_names,model_order=meta["joint_names"].split(","),
    action_scale=list(map(float,meta["action_scale"].split(","))), default=robot.default_dof_angles,
    kp=robot.motor_kp,kd=robot.motor_kd,peak_rss_kib=resource.getrusage(0).ru_maxrss),indent=2))
