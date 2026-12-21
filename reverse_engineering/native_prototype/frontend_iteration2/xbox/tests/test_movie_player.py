from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent.parent
OUT=HERE/'movie_player_host';OUT.mkdir(exist_ok=True)
sources=[HERE.parent/'movie_player.cpp',HERE/'movie_player_test.cpp'];exe=OUT/'movie_player_test.exe'
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror',*map(str,sources),'-o',str(exe)]
r=subprocess.run(cmd,env=env,capture_output=True,text=True);(OUT/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
r=subprocess.run([str(exe)],env=env,capture_output=True,text=True);(OUT/'run.log').write_text(r.stdout+r.stderr);r.check_returncode()
report=json.loads(r.stdout);report.update(target_execution=False,original_execution=False,source='Controlled source and output callbacks; no media decode in this test',
inputs={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources+[HERE.parent/'movie_player.hpp',Path(__file__)]})
(OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
