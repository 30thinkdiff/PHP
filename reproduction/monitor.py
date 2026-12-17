import time, psutil, subprocess
parent = psutil.Process().parent()
while True:
    cpu = rss = 0
    for p in parent.children(recursive=True):
        try:
            c = p.cpu_times()
            cpu += c.user + c.system
            rss += p.memory_info().rss
        except psutil.Error:
            pass
    gpu = subprocess.check_output(["nvidia-smi","--query-gpu=memory.used,utilization.gpu",
                                   "--format=csv,noheader,nounits"],text=True).strip()
    print(time.monotonic(), cpu, rss, gpu.replace(",",""),flush=True)
    time.sleep(.5)
