"""Native ownership/failure-prefix checks, separate from original-word proof."""
from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent
NATIVE=HERE.parent/'widget_property_lifecycle_native'
def main():
 out=HERE/'boundary_host';out.mkdir(exist_ok=True)
 cc=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(cc.parent)+os.pathsep+env.get('PATH','')
 sources=[HERE/'native_boundaries.cpp',NATIVE/'properties.cpp']
 command=[str(cc),'-std=c++17','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-static',*map(str,sources),'-o',str(out/'boundaries.exe')]
 build=subprocess.run(command,env=env,text=True,capture_output=True);(out/'compile.log').write_text(build.stdout+build.stderr);build.check_returncode()
 run=subprocess.run([str(out/'boundaries.exe')],env=env,text=True,capture_output=True);(out/'run.log').write_text(run.stdout+run.stderr)
 result=json.loads(run.stdout.splitlines()[-1]);pins={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in sources+[NATIVE/'properties.hpp',Path(__file__),out/'boundaries.exe']}
 report=dict(status='passed'if run.returncode==0 and result['failures']==0 else 'failed',result=result,source_pins=pins,command=command,scope=__doc__)
 (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(result));print(run.stderr);run.check_returncode();assert result['failures']==0
if __name__=='__main__':main()
