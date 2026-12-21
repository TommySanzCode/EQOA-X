from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
def main():
 env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');out=HERE/'host';out.mkdir(exist_ok=True)
 cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra','-Werror',str(HERE/'boundaries.cpp'),str(HERE/'packets.cpp'),str(HERE.parent/'widget_packets_native/packets.cpp'),'-o',str(out/'boundaries.exe')]
 p=subprocess.run(cmd,env=env,text=True,capture_output=True,timeout=60);(out/'boundaries_compile.log').write_text(p.stdout+p.stderr);p.check_returncode();p=subprocess.run([str(out/'boundaries.exe')],env=env,text=True,capture_output=True,timeout=10);(out/'boundaries.log').write_text(p.stdout+p.stderr);p.check_returncode()
 report=dict(status='passed',checks=int(p.stdout),inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in [Path(__file__),HERE/'boundaries.cpp',HERE/'packets.cpp',HERE/'packets.hpp',HERE/'shared_helpers.inc',HERE.parent/'widget_packets_native/metadata.hpp',HERE.parent/'widget_packets_native/packets.hpp']},scope='Authored native invalid ownership, allocation/failure prefix and shared-resource lifetime boundaries, not original recovery claims.')
 (HERE/'boundary_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='passed',checks=report['checks'])))
if __name__=='__main__':main()
