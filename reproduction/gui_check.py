"""Optional smoke test. Run only on a dedicated test display with no user session."""
import time
from Xlib import display, X, XK
from Xlib.ext import xtest

d=display.Display()
root=d.screen().root

def window(prefix):
    for w in root.query_tree().children:
        if (w.get_wm_name() or "").startswith(prefix):
            return w
    raise RuntimeError(f"No {prefix} window")

def key(w, name, hold=.04):
    w.set_input_focus(X.RevertToParent,X.CurrentTime)
    d.sync()
    code=d.keysym_to_keycode(XK.string_to_keysym(name))
    assert code>0
    xtest.fake_input(d,X.KeyPress,code)
    d.sync()
    time.sleep(hold)
    xtest.fake_input(d,X.KeyRelease,code)
    d.sync()

sim=window("MuJoCo")
policy=window("PHP")
print("viewer",sim.get_geometry().width,sim.get_geometry().height)
for i in range(11):
    key(sim,"8")
    time.sleep(.12)
key(sim,"9")
key(policy,"bracketright")
time.sleep(2)
key(policy,"w",2)
time.sleep(1)
print("sent GUI inputs")
