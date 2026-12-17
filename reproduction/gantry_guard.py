"""Release the virtual gantry in classic MuJoCo only. No policy or gain changes."""
import json
import os
import runpy
import sys
import numpy as np

def install():
    from holosoma.simulator.shared.virtual_gantry import VirtualGantry
    original = VirtualGantry._clear_forces_mujoco
    mode = os.environ.get("PHP_GANTRY", "clear")
    if mode not in ("stock", "clear"):
        raise ValueError(mode)

    def release(self):
        forces = self.sim.applied_forces
        if not isinstance(forces, np.ndarray):
            return original(self)
        body = int(self.sim.body_ids[self.body_link_id])
        force = forces[body, :3]
        before = force.copy()
        original(self)
        stock = force.copy()
        if mode == "clear":
            # The pinned Classic gantry owns these three entries in this single-robot scene.
            # Leave torques, other bodies and all subsequent physics steps alone.
            force[:] = 0.
        print("GantryRelease", json.dumps(dict(mode=mode,body=body,before=before.tolist(),
              stock=stock.tolist(),after=force.tolist())), flush=True)
    VirtualGantry._clear_forces_mujoco = release

if __name__ == "__main__":
    install()
    sys.argv.pop(0)
    runpy.run_path(sys.argv[0],run_name="__main__")
