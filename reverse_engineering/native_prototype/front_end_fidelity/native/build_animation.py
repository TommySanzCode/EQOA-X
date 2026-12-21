"""Build and exercise only the new portable Windows animation helper."""
from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];BIN=HERE/'host_bin'
BIN.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
prior=ROOT/'native_prototype/main_menu'
assert (prior/'checkpoint.json').is_file()
def protected():
    paths=list(prior.rglob('*'))+[ROOT/'module_research/recovered_AUT/SETUP.REL',ROOT/'module_research/recovered_AUT/SUPPORT.REL']
    return {str(p.relative_to(ROOT)):sha(p) for p in paths if p.is_file()}
before=protected();gxx=Path('C:/msys64/mingw64/bin/g++.exe');assert gxx.is_file()
env=os.environ.copy();env['PATH']=str(gxx.parent)+os.pathsep+env.get('PATH','')
flags=['-std=c++11','-O2','-Wall','-Wextra','-Werror','-Wpedantic','-ffp-contract=off','-fno-fast-math','-static-libgcc','-static-libstdc++']
log=[]
for stem in ('animation_tests','animation_trace'):
    cmd=[str(gxx),*flags,str(HERE/'title_animation.cpp'),str(HERE/(stem+'.cpp')),'-o',str(BIN/(stem+'.exe'))]
    p=subprocess.run(cmd,env=env,text=True,capture_output=True);log.append({'command':cmd,'returncode':p.returncode,'stdout':p.stdout,'stderr':p.stderr})
    (HERE/'animation_build.log.json').write_text(json.dumps(log,indent=2)+'\n')
    if p.returncode:raise RuntimeError(p.stderr)
tests=subprocess.run([str(BIN/'animation_tests.exe')],env=env,text=True,capture_output=True)
assert tests.returncode==0,(tests.returncode,tests.stdout,tests.stderr)
test_result=json.loads(tests.stdout)
trace=subprocess.run([str(BIN/'animation_trace.exe')],env=env,text=True,capture_output=True)
assert trace.returncode==0,(trace.returncode,trace.stderr)
trace_data=json.loads(trace.stdout);assert len(trace_data['frames'])==5 and trace_data['calls_executed']==301
(HERE/'animation_trace.json').write_text(json.dumps(trace_data,indent=2)+'\n')
assert before==protected(),'A protected earlier artifact changed during build'
inputs=['title_animation.hpp','title_animation.cpp','title_animation_tables.hpp','generate_animation_tables.py','animation_tests.cpp','animation_trace.cpp','title_rng.hpp','build_animation.py']
report={'status':'PASS','compiler':str(gxx),'compiler_sha256':sha(gxx),
        'compiler_version':subprocess.check_output([str(gxx),'--version'],env=env,text=True).splitlines()[0],
        'flags':flags,'authored_tests':test_result,'trace':{'path':'animation_trace.json','sha256':sha(HERE/'animation_trace.json'),
        'calls_executed':301,'capture_calls':[f['call'] for f in trace_data['frames']],
        'total_commands':trace_data['total_commands'],'total_random_calls':trace_data['total_random_calls']},
        'inputs':{name:sha(HERE/name) for name in inputs},'binaries':{p.name:sha(p) for p in BIN.glob('*.exe')},
        'protected_file_count':len(before),'protected_files':before,
        'limits':'Windows command-emitter tests only. No GPU backend, original PS2 run, Xbox execution, audio sync, or original runtime RNG seed claim.'}
(HERE/'animation_validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ('status','authored_tests','trace','binaries','protected_file_count')},indent=2))
