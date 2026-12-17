"""Keep native interactive controls, cap only session worker counts."""
import os
import signal
import threading
import time
import runpy
import sys
import onnxruntime as ort

def watch_viewer():
    # A detached xterm can leave script(1) and its Python child alive.
    while True:
        time.sleep(.5)
        try:
            os.kill(int(os.environ["GUI_SIM_PID"]),0)
        except ProcessLookupError:
            os.kill(os.getpid(),signal.SIGINT)
            return

threading.Thread(target=watch_viewer,daemon=True).start()
session = ort.InferenceSession
def cpu_session(path, **kwargs):
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    return session(path, sess_options=options, **kwargs)

ort.InferenceSession = cpu_session
sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name="__main__")
