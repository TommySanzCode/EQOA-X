"""Compile and run the RWL1 bridge autopilot on the host twice; record the snapshot expectations."""
from pathlib import Path
import hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
    cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-msse2','-mfpmath=sse','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',
         str(HERE/'host.cpp'),str(HERE/'walk_bridge.cpp'),str(HERE/'inputs.cpp'),'-o',str(HERE/'host.exe')]
    r=subprocess.run(cmd,env=env,text=True,capture_output=True);(HERE/'host_compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
    runs=[]
    for i in range(2):
        expected=HERE/('expected.bin' if i==0 else 'expected_repeat.bin');trace=HERE/('trace.bin' if i==0 else 'trace_repeat.bin')
        r=subprocess.run([str(HERE/'host.exe'),str(expected),str(trace)],text=True,capture_output=True);(HERE/f'host_execution_{i}.log').write_text(r.stdout+r.stderr);r.check_returncode()
        runs.append(json.loads(r.stdout.strip().splitlines()[-1]))
    assert sha(HERE/'expected.bin')==sha(HERE/'expected_repeat.bin') and sha(HERE/'trace.bin')==sha(HERE/'trace_repeat.bin'),'host autopilot not repeatable'
    assert runs[0]['failures']==0 and runs[0]['snapshots']==8 and runs[0]['snapshot_bytes']==840
    report=dict(status='passed',build_id='ZWL1-20260914-D',runs=runs,expected_sha256=sha(HERE/'expected.bin'),expected_bytes=(HERE/'expected.bin').stat().st_size,trace_sha256=sha(HERE/'trace.bin'),
        files={str(HERE/n):sha(HERE/n) for n in('host.cpp','walk_bridge.cpp','walk_bridge.hpp','projection.hpp','inputs.cpp','inputs.hpp','assets.bin','expected.bin','trace.bin','host.exe')},
        scope='Host execution of the sealed movement/camera update in original room 206 with the authored autopilot; repeatable snapshot bytes. Host binary32 arithmetic, no PS2 runtime or rendered-frame parity.')
    (HERE/'host_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='files'}))
if __name__=='__main__':main()
