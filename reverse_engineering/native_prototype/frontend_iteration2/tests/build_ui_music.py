from pathlib import Path
import subprocess,json,hashlib,os
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
def main():
    out=HERE/'ui_music_results';out.mkdir(exist_ok=True);env=os.environ.copy();env['PATH']='C:/msys64/mingw64/bin;'+env.get('PATH','')
    sources=[HERE/'ui_music_test.cpp',BASE/'native/ui_audio.cpp',BASE/'native/ui_music.cpp']
    cmd=['C:/msys64/mingw64/bin/g++.exe','-std=c++11','-O2','-fno-fast-math','-ffp-contract=off','-Wall','-Wextra','-Werror','-static']+list(map(str,sources))+['-o',str(out/'ui_music_test.exe')]
    p=subprocess.run(cmd,capture_output=True,text=True,env=env);(out/'build.log').write_text(p.stdout+p.stderr);assert p.returncode==0,(p.returncode,p.stdout+p.stderr)
    p=subprocess.run([str(out/'ui_music_test.exe'),str(out)],capture_output=True,text=True);(out/'test.log').write_text(p.stdout+p.stderr);assert p.returncode==0,p.stdout+p.stderr
    result=json.loads(p.stdout);result.update({'command':cmd,'pins':{str(p.relative_to(BASE)):hashlib.sha256(p.read_bytes()).hexdigest()for p in sources+[BASE/'native/ui_audio.hpp',BASE/'native/ui_music.hpp',BASE/'native/ui_music_data.hpp',out/'ui_music_test.exe']}});(out/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
