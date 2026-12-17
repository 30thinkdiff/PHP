"""Wrap only the two official entry points. Keep their parsers, loops and controllers."""
import os, sys, runpy, time, json, random
from pathlib import Path
import numpy as np

out = Path(os.environ["EPISODE"])
switch = json.loads(os.getenv("PHP_SWITCH","{}"))
checked = os.getenv("PHP_BATCH")=="1"
_transport = []
if checked:
    import baseline_health as health
seed = int(os.environ["SEED"])
random.seed(seed)
np.random.seed(seed)
clock = time.monotonic
duration = float(os.environ["DURATION"])

def instrument_sim():
    import mujoco as mj
    import gantry_guard
    gantry_guard.install()
    from holosoma.utils.sim_utils import DirectSimulation
    from holosoma.simulator.mujoco.command_registry import CommandRegistry

    import threading
    from holosoma.simulator.plugins.depth_shm_plugin import DepthShmPlugin
    render = DepthShmPlugin._render_loop
    def close_in_owner(self):
        try:
            render(self)
        finally:
            renderers = self.simulator.backend._mj_renderers
            for key in list(renderers):
                if key[0] == threading.get_ident():
                    renderers.pop(key).close()
    DepthShmPlugin._render_loop = close_in_owner
    original = DirectSimulation.run
    def run(self):
        sim = self.simulator
        model, data = sim.root_model, sim.root_data
        if sim.headless and sim.viewer is None:
            sim.render = lambda: None  # viewer-only no-op that logs at 60 Hz
        gantry = sim.virtual_gantry
        body = int(sim.body_ids[gantry.body_link_id])
        if checked:
            health.check_model(model,body,out)
        keys = CommandRegistry(sim)
        assert gantry.enabled and abs(model.opt.timestep-.002)<1e-8
        mj.mj_saveModel(model,str(out/"scene.mjb"))
        (out/"geoms.json").write_text(json.dumps([model.body(i).name for i in model.geom_bodyid]))
        step = sim.simulate_at_each_physics_step
        lower = None
        num = 0
        triggered = False
        feet={i for i in range(model.ngeom) if 'ankle_roll' in model.body(model.geom_bodyid[i]).name}
        floor={i for i in range(model.ngeom) if model.geom(i).name=='floor'}
        with (out/"sim.jsonl").open("w",buffering=1) as f:
            def tracked():
                nonlocal lower,num,triggered
                step()
                num += 1
                if checked and not gantry.enabled and data.xfrc_applied[body].any():
                    raise RuntimeError("post-release torso wrench")
                if num % 5: return
                now = clock()
                if gantry.enabled:
                    if lower is None and (out/"lower").exists():
                        lower = data.time
                    if lower is not None and data.time >= lower:
                        if gantry.length >= float(os.getenv("LOWER","1.1"))-1e-6:
                            if not data.ncon:
                                raise RuntimeError("no contact before release")
                            if checked:
                                health.check_feet(model,data)
                            keys.execute_command(ord("9"))
                            if checked and (gantry.enabled or data.xfrc_applied[body].any()):
                                raise RuntimeError("gantry release failed")
                            (out/"released").write_text(str(clock()))
                        else:
                            keys.execute_command(ord("8"))
                            lower = data.time + .15
                contacts = [[int(c.geom1),int(c.geom2),float(c.dist)] for c in data.contact]
                if switch and not triggered and data.qpos[0]>=switch["x"]:
                    landed = any((a in feet and b in floor or b in feet and a in floor)
                                 and dist<=1e-5 for a,b,dist in contacts)
                    if switch["kind"] in ("P","N") or landed:
                        tmp=out/"trigger.tmp"
                        tmp.write_text(json.dumps([now,float(data.qpos[0]),landed]))
                        tmp.replace(out/"trigger.json")
                        triggered=True
                f.write(json.dumps([now,data.time,gantry.enabled,data.qpos.tolist(),data.qvel.tolist(),
                                    data.ctrl.tolist(),contacts,data.xfrc_applied[body].tolist()],separators=(",",":"))+"\n")
                if (out/"done").exists(): raise KeyboardInterrupt
            sim.simulate_at_each_physics_step = tracked
            (out/"ready").touch()
            original(self)
            if checked:
                # Keep the bridge alive until after the official context manager
                # closes the simulation and releases its depth shared memory.
                _transport.append(self)
    DirectSimulation.run = run

def instrument_policy():
    import onnxruntime as ort
    session = ort.InferenceSession
    def cpu_session(path, **kw):
        options = ort.SessionOptions()
        options.intra_op_num_threads = options.inter_op_num_threads = 1
        return session(path, sess_options=options, **kw)
    ort.InferenceSession = cpu_session
    from holosoma_inference.policies.depth_distillation import DepthDistillationPolicy as P, StateCommand
    # Python 3.10 independently tracks attached blocks. Only the simulator owns this one.
    from multiprocessing import resource_tracker
    from holosoma_inference.sensors.depth_shm import DepthShmSensor
    attach = DepthShmSensor._open_block
    def consumer(self):
        block = attach(self)
        if block is not None:
            resource_tracker.unregister(block._name,"shared_memory")
        return block
    DepthShmSensor._open_block = consumer
    build_obs = P.prepare_obs_for_rl
    def checked_obs(self, state):
        feed = build_obs(self,state)
        obs = feed["obs"][0]
        assert np.isfinite(obs).all() and obs[93:108].sum()==1
        assert obs[93+self.active_velocity_command_idx]==1
        assert np.allclose(obs[:29],self.last_policy_action[0])
        self.obs_trace.append(obs.copy())
        self.image_trace.append(self.depth_frame_buffer[-1].copy())
        return feed
    P.prepare_obs_for_rl = checked_obs
    class Program:
        def poll_velocity(self): return None
        def poll_commands(self): return []
        def stop(self): pass
    def inputs(self):
        self._velocity_input = self._command_provider = Program()
    P._create_input_providers = inputs
    tick, run, infer = P.policy_action, P.run, P.rl_inference
    schedule = json.loads(os.environ["COMMANDS"])
    def measured(self,state):
        t = clock()
        result = infer(self,state)
        self.elapsed_ms = (clock()-t)*1000
        self.actual_state = state[0].tolist()
        return result
    def controlled(self):
        if self._ticks == 120: (out/"lower").touch()
        self._ticks += 1
        if self.start_at is None and (out/"released").exists():
            self._handle_start_policy()
            self.start_at = clock()
        t = clock()
        sec = None if self.start_at is None else t-self.start_at
        if switch and sec is not None and not self.did_switch and (out/"trigger.json").exists():
            trigger=json.loads((out/"trigger.json").read_text())
            if t>=trigger[0]+switch["delay"] and sec<duration-.15:
                schedule.append([sec,switch["mode"],"forward"])
                self.did_switch=True
                (out/"switched.json").write_text(json.dumps(dict(sec=sec,mode=switch["mode"],
                    latency=t-trigger[0],trigger=trigger)))
        while sec is not None and schedule and sec>=schedule[0][0]:
            _,mode,direction = schedule.pop(0)
            if mode != self.speed_mode: self._dispatch_command(StateCommand.STAND_TOGGLE)
            self.set_velocity_command(self.CMD_CODES[mode][direction])
        self.elapsed_ms = None
        tick(self)
        if sec is not None:
            if not self.use_policy_action or self.elapsed_ms is None:
                raise RuntimeError("policy disabled")
            z = self.depth_frame_buffer[-1]
            self.log.write(json.dumps([t,sec,self.active_velocity_command_idx,self.elapsed_ms,
                float(z.min()),float(z.max()),float(z.mean()),self.actual_state,
                self.last_policy_action[0].tolist(),self.cmd_q.tolist()],separators=(",",":"))+"\n")
            if sec>=duration:
                (out/"done").touch()
                raise KeyboardInterrupt
    def logged(self):
        if checked:
            health.check_policy(self)
        self.obs_trace, self.image_trace = [], []
        self.did_switch = False
        self.start_at = None
        self._ticks = 0
        with (out/"policy.jsonl").open("w",buffering=1) as self.log:
            try:
                run(self)
            finally:
                np.savez(out/"onnx_inputs.npz",obs=self.obs_trace,depth=self.image_trace)
                self._depth_sensor.stop()
                if checked:
                    # Wait for the simulation wrapper and its DDS publisher to finish.
                    # Do not dismantle a subscriber while messages are still arriving.
                    if (out/"done").exists():
                        deadline = clock()+15
                        while not (out/"sim_closed").exists():
                            if clock()>deadline:
                                raise RuntimeError("simulator shutdown handshake timeout")
                            time.sleep(.05)
                        time.sleep(.25)
                    # This pybind object has no close API. Releasing the last
                    # reference here intermittently segfaults, even after sim_closed.
                    # Keep it alive through the official entry point's return.
                    _transport.append(self.interface.unitree_interface)
    P.policy_action, P.run, P.rl_inference = controlled, logged, measured

sys.argv.pop(0)
is_sim = sys.argv[0].endswith("run_sim.py")
if is_sim: instrument_sim()
else: instrument_policy()
runpy.run_path(sys.argv[0],run_name="__main__")

if checked and is_sim:
    # The isolated simulator also owns native Cyclone DDS objects. Only after
    # successful return through the official context manager and depth shutdown
    # skip interpreter finalizers (EntityDelegate::prevent_callbacks abort).
    if (len(_transport) != 1 or not (out/"done").exists() or
            not (out/"sim.jsonl").stat().st_size or Path("/dev/shm/depth_img_shm").exists()):
        raise RuntimeError("incomplete batch simulator shutdown")
    print("simulator returned and depth SHM released",flush=True)
    sys.stderr.flush()
    (out/"sim_returned").touch()
    os._exit(0)

if checked and not is_sim:
    # Only the disposable Sim2Sim policy subprocess. Exceptions and SystemExit
    # from run_path propagate. Never turn an incomplete session into success.
    if len(_transport) != 1 or _transport[0] is None or not all(
        (out / name).is_file() for name in ("done", "sim_closed", "onnx_inputs.npz")
    ):
        raise RuntimeError("incomplete batch policy shutdown")
    print("policy returned; leaving native transport to process exit", flush=True)
    sys.stderr.flush()
    (out / "policy_returned").touch()
    os._exit(0)  # Skip unsafe native finalizers. Parent must also wait for exit 0.
