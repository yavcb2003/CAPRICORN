import os

import psutil

me = os.getpid()
for proc in psutil.process_iter(["pid", "name", "cmdline"]):
    if proc.pid == me:
        continue
    cmd = proc.info.get("cmdline") or []
    joined = " ".join(cmd)
    if any(part.endswith("main.py") for part in cmd) or "capri_macro" in joined:
        print("kill", proc.pid, proc.info.get("name"), cmd[-1] if cmd else "")
        proc.kill()
print("left:")
for proc in psutil.process_iter(["pid", "name", "cmdline"]):
    cmd = proc.info.get("cmdline") or []
    if any(part.endswith("main.py") for part in cmd):
        print(proc.pid, cmd)
