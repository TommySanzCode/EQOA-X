from pathlib import Path
import hashlib,json,os,subprocess
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent.parent;OUT=HERE/'movie_binding_host';OUT.mkdir(exist_ok=True)
sources=[HERE/'movie_binding_test.cpp',HERE.parent/'movie_xbox.cpp',HERE.parent/'movie_player.cpp',ROOT/'movie_source/color_evidence/ipu_color.cpp',ROOT/'movie_source/audio_evidence/movie_audio.cpp']
sources.append(ROOT/'native/movie_color_frame.cpp')
sources.append(HERE.parent/'test_observer.cpp')
env=dict(os.environ);env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','');exe=OUT/'test.exe'
cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-I'+str(HERE/'fake_movie'),*map(str,sources),'-o',str(exe)]
r=subprocess.run(cmd,env=env,capture_output=True,text=True);(OUT/'build.log').write_text(r.stdout+r.stderr);r.check_returncode()
r=subprocess.run([str(exe)],env=env,capture_output=True,text=True);(OUT/'run.log').write_text(r.stdout+r.stderr);r.check_returncode()
report=json.loads(r.stdout);report.update(target_execution=False,decoder_is_controlled_stub=True,actual_binding_and_coordinator=True,
    inputs={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources})
(OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
