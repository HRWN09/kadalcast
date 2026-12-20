"""Run a command and report wall time and peak resident memory of the child process.

Usage: python field/measure.py -- <command ...>
"""
import json
import resource
import subprocess
import sys
import time

cmd = sys.argv[sys.argv.index("--") + 1:]
t0 = time.time()
proc = subprocess.run(cmd)
wall = time.time() - t0
peak_mb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024
print(json.dumps({"cmd": " ".join(cmd), "exit": proc.returncode, "wall_s": round(wall, 2), "peak_rss_mb": round(peak_mb, 1)}))
sys.exit(proc.returncode)
