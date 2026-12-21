"""Independent native ownership/error-prefix checks for runtime Label updates."""
from pathlib import Path
import hashlib,json,os,subprocess,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 cc=Path('C:/msys64/mingw64/bin/g++.exe');env=dict(os.environ);env['PATH']=str(cc.parent)+os.pathsep+env['PATH'];host=HERE/'native_boundary_host';host.mkdir(exist_ok=True)
 src=[HERE/'native_boundaries.cpp',BASE/'label_property_native/property.cpp',BASE/'label_lifecycle_native/label.cpp',BASE/'callback_lists_native/callbacks.cpp']
 inputs=src+[Path(__file__),BASE/'label_property_native/property.hpp',BASE/'label_lifecycle_native/label.hpp',BASE/'callback_lists_native/callbacks.hpp'];pins={str(p):sha(p)for p in inputs}
 p=subprocess.run([str(cc),'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror',*map(str,src),'-o',str(host/'boundaries.exe')],env=env,text=True,capture_output=True,timeout=60);(host/'compile.log').write_text(p.stdout+p.stderr);p.check_returncode()
 p=subprocess.run([str(host/'boundaries.exe')],env=env,text=True,capture_output=True,timeout=30);(host/'run.log').write_text(p.stdout+p.stderr);print(p.stdout+p.stderr);p.check_returncode()
 assert all(sha(path)==pin for path,pin in pins.items()),'Source changed during test'
 report=json.loads(p.stdout);report.update(source_pins=pins,emulator_executed=False,scope='Independent authored native guard, allocation freshness, missing-service and callback-failure/reentry prefix checks; original semantics tested separately by root instruction oracle.')
 (HERE/'native_boundaries_verification.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
