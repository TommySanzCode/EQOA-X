from pathlib import Path
import subprocess,json,hashlib,os
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    out=HERE/'ui_audio_results';out.mkdir(exist_ok=True)
    command=['C:/msys64/mingw64/bin/g++.exe','-std=c++11','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-static',str(HERE/'ui_audio_test.cpp'),str(BASE/'native/ui_audio.cpp'),str(BASE/'native/ui_music.cpp'),'-o',str(out/'ui_audio_test.exe')]
    env=os.environ.copy();env['PATH']='C:/msys64/mingw64/bin;'+env.get('PATH','')
    p=subprocess.run(command,capture_output=True,text=True,env=env);(out/'build.log').write_text(p.stdout+p.stderr);assert p.returncode==0,(p.returncode,p.stdout+p.stderr)
    p=subprocess.run([str(out/'ui_audio_test.exe'),str(out)],capture_output=True,text=True);(out/'test.log').write_text(p.stdout+p.stderr);assert p.returncode==0,p.stdout+p.stderr
    result=json.loads(p.stdout);result.update({'command':command,'pins':{str(p.relative_to(BASE)):sha(p)for p in [BASE/'native/ui_audio.hpp',BASE/'native/ui_audio.cpp',BASE/'native/ui_audio_assets.hpp',BASE/'native/ui_audio_gaussian.hpp',HERE/'ui_audio_test.cpp',out/'ui_audio_test.exe']}})
    (out/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
