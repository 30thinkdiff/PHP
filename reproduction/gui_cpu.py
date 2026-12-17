"""Keep native interactive controls, cap only session worker counts."""
import runpy
import sys
import onnxruntime as ort

session = ort.InferenceSession
def cpu_session(path, **kwargs):
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    return session(path, sess_options=options, **kwargs)

ort.InferenceSession = cpu_session
sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name="__main__")
