"""Wrap only the two official entry points. Keep their parsers, loops and controllers."""
import os, sys, runpy, time, json, random
from pathlib import Path
import numpy as np

out = Path(os.environ["EPISODE"])
seed = int(os.environ["SEED"])
random.seed(seed)
np.random.seed(seed)
clock = time.monotonic
duration = float(os.environ["DURATION"])

def instrument_sim():
    import mujoco as mj
    from holosoma.utils.sim_utils import DirectSimulation
    from holosoma.simulator.mujoco.command_registry import CommandRegistry

    original = DirectSimulation.run
    def run(self):
        sim = self.simulator
        model, data = sim.root_model, sim.root_data
        gantry = sim.virtual_gantry
        keys = CommandRegistry(sim)
        assert gantry.enabled and abs(model.opt.timestep-.002)<1e-8
        mj.mj_saveModel(model,str(out/"scene.mjb"))
        (out/"geoms.json").write_text(json.dumps([model.body(i).name for i in model.geom_bodyid]))
        step = sim.simulate_at_each_physics_step
        lower = None
        num = 0
        with (out/"sim.jsonl").open("w",buffering=1) as f:
            def tracked():
                nonlocal lower,num
                step()
                num += 1
                if num % 5: return
                now = clock()
                if gantry.enabled:
                    if lower is None and (out/"lower").exists():
                        lower = data.time
                    if lower is not None and data.time >= lower:
                        if gantry.length >= float(os.getenv("LOWER","1.1"))-1e-6:
                            if not data.ncon:
                                raise RuntimeError("no contact before release")
                            keys.execute_command(ord("9"))
                            (out/"released").write_text(str(clock()))
                        else:
                            keys.execute_command(ord("8"))
                            lower = data.time + .15
                contacts = [[int(c.geom1),int(c.geom2),float(c.dist)] for c in data.contact]
                f.write(json.dumps([now,data.time,gantry.enabled,data.qpos.tolist(),data.qvel.tolist(),
                                    data.ctrl.tolist(),contacts],separators=(",",":"))+"\n")
                if (out/"done").exists(): raise KeyboardInterrupt
            sim.simulate_at_each_physics_step = tracked
            (out/"ready").touch()
            original(self)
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
        self.start_at = None
        self._ticks = 0
        with (out/"policy.jsonl").open("w",buffering=1) as self.log:
            run(self)
    P.policy_action, P.run, P.rl_inference = controlled, logged, measured

sys.argv.pop(0)
if sys.argv[0].endswith("run_sim.py"): instrument_sim()
else: instrument_policy()
runpy.run_path(sys.argv[0],run_name="__main__")
