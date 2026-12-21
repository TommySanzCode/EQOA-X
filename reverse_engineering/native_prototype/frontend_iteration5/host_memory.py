"""Compile the same app-local memory primitive into affected host integrations."""
from pathlib import Path
import subprocess
HERE=Path(__file__).resolve().parent
def build(out,env):
    source=HERE/'xbox/fast_memory.c';obj=out/'fast_memory.o'
    r=subprocess.run(['C:/msys64/mingw64/bin/gcc.exe','-O2','-fno-builtin','-c',str(source),'-o',str(obj)],env=env,capture_output=True,text=True)
    (out/'fast_memory_build.log').write_text(r.stdout+r.stderr)
    r.check_returncode();return obj
