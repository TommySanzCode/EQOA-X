"""Replay captured NPCs with both actor implementations and count track work."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
XBOX=HERE.parent
ROOT=XBOX.parent
LAB=HERE/'runs/boot-focus'
CC=Path('C:/msys64/mingw64/bin')


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def run():
    env=dict(os.environ,PATH=str(CC)+os.pathsep+os.environ['PATH'])
    shots=[]
    for trial in ('move113','world117'):
        for s in json.loads((LAB/trial/'build.json').read_text())['samples']:
            p=ROOT/s['file']
            assert digest(p)==s['sha256']
            shots.append(p)
    # Reuse the captured-camera fixture and its mock destinations. Include
    # marker times and all play clocks in the observable stream as well.
    harness=(HERE/'check_deferred.cpp').read_text()
    harness=harness.replace('int main(int argc', 'extern "C" unsigned lerps,skins;\nint main(int argc')
    harness=harness.replace('mark(5);', '''log_bytes(p->player.trigger_times,sizeof p->player.trigger_times);
    log_bytes(p->player.modes,sizeof p->player.modes);
    for(int j=0;j<p->player.count;j++){
        const auto &play=p->player.plays[p->player.order[j]];
        log_bytes(&play.time,sizeof play.time);
        log_bytes(play.freeze,sizeof play.freeze);
    }
    mark(5);''')
    harness=harness.replace('assert(std::fclose(out)==0);', '''assert(std::fclose(out)==0);
    std::printf("%u interpolations, %u skin updates, %u orientation builds. ",lerps,skins,bases);''')
    harness=harness.replace('mark(6);', '''if(cycle==7){
        c.heading+=.1f;c.scale=1.25f;c.pitch=-.1f;c.pos[2]-=.35f;
    }else if(cycle==8)c.pitch=-0.f;
    mark(6);''')
    harness=harness.replace('mark(5);', 'log_bytes(p->world,64);mark(5);')
    data=XBOX/'dist/playtests/Build-05/EQOA/data'
    with tempfile.TemporaryDirectory() as folder:
        work=Path(folder)
        (work/'main.cpp').write_text(harness)
        flags=['-O2','-fno-fast-math','-ffp-contract=off','-I',ROOT/'include','-I',XBOX/'content']
        files=[]
        for unit in ['actions','player','set_animation','playback','skin']:
            file=ROOT/'src'/f'eqoa_{unit}.c'
            if unit in ('playback','skin'):
                counter,fn=('lerps','eqoa_interpolate') if unit=='playback' else ('skins','eqoa_skin_update')
                body=file.read_text()
                pos=body.index('{',body.index(fn+'('))+1
                file=work/file.name
                file.write_text('unsigned '+counter+';\n'+body[:pos]+'++'+counter+';'+body[pos:])
            files.append(file)
        subprocess.run([CC/'gcc.exe','-std=gnu11',*flags,'-c',*files],env=env,cwd=work,check=True)
        results=[]
        for name,src in [('14m',LAB/'fix14m/records/reviewed'),('14n',XBOX/'src')]:
            exe=work/'actor.exe'
            out=work/'observations.bin'
            for unit in ['actors.cpp','actor_bounds.hpp']:
                code=(src/unit).read_text()
                assert code.count('co=cosf(')==1
                code=code.replace('co=cosf(', 'co=(++bases,cosf(').replace(')*z,si=sinf(', '))*z,si=sinf(').replace(')*sc,si=sinf(', '))*sc,si=sinf(')
                (work/unit).write_text(('static unsigned bases;\n' if unit=='actors.cpp' else '')+code)
            subprocess.run([CC/'g++.exe','-std=gnu++17',*flags,'-I',work,'-I',src,work/'main.cpp',
                            *sorted(work.glob('*.o')),'-o',exe],env=env,cwd=work,check=True)
            trace=subprocess.check_output([exe,data,out,*shots],env=env,text=True)
            results.append(digest(out))
            print(name, trace.strip(),out.stat().st_size,results[-1],flush=True)
        assert results[0]==results[1]


if __name__=='__main__':
    run()
