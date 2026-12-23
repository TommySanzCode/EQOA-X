"""Probe the gameplay FPS meter with a synthetic end-of-frame clock and real HUD font."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'xbox/src'
PROBE = r'''
static unsigned pixels[640*480];
static unsigned touched[HUD_ROWS];
int main(){
    Canvas c{pixels,640,touched};
    LiveFps meter{};
    unsigned now=0xffffff00u;
    meter.present(true,now);
    for(unsigned i=1;i<30;i++)meter.present(true,now+(i*500)/30);
    assert(!*meter.label);
    meter.present(true,now+=500);
    assert(!strcmp(meter.label,"60.0 FPS"));
    for(unsigned i=1;i<=15;i++)meter.present(true,now+i*500/15);
    now+=500;
    assert(!strcmp(meter.label,"30.0 FPS"));
    // Include a real hitch, then exclude a long trip through the menus.
    for(unsigned i=1;i<=10;i++)meter.present(true,now+i*30);
    meter.present(true,now+=500);
    assert(!strcmp(meter.label,"22.0 FPS"));
    meter.present(false,now+30);
    meter.present(true,now+=17000);
    assert(!*meter.label);
    for(unsigned i=1;i<=14;i++)meter.present(true,now+i*37);
    now+=518;
    assert(!strcmp(meter.label,"27.0 FPS"));
    meter.draw(c,false,900);
    assert(c.width("Auto 900")<=86&&c.width("Fixed 900")<=86);
    unsigned lit=0;
    for(unsigned i=0;i<640*480;i++)if(pixels[i]){
        assert(i%640>=111&&i%640<197&&i/640>=343&&i/640<387);
        if(pixels[i]==ivory)lit++;
    }
    assert(lit>30);
    assert(c.width("99.9 FPS")<=86);
    for(auto label:{"Black  Range auto 900    X  Report    Y  Community","Black  Range fixed 900    X  Report    Y  Community"}){
        printf("Range control width %d\n",c.legend(label,0,0,ivory,false));
        assert(c.legend(label,0,0,ivory,false)<=490);
    }
    assert(c.legend("White  Show FPS     A  Camp     B  Back",0,0,ivory,false)<=490);
    assert(c.legend("White  Hide FPS     A  Camp     B  Back",0,0,ivory,false)<=490);
    unsigned right=22;
    for(auto p="Target";*p;p++)right+=glyphs[(unsigned)*p].w+1;
    assert(right<=111);
    printf("PASS interval timing, wrap, hitch, menu reset, status prompts and FPS bounds. Target ends by x%u, meter x111-196 y343-386.\n",right);
}
'''

def run():
    c=(SRC/'connection.inc').read_text()
    f=(SRC/'field.cpp').read_text()
    assert 'bool show_fps;' in c and '!performance.show_fps?"White  Show FPS' in c
    assert 'meter.present(playing,recent.last);' in c
    assert 'if(draw&&performance.show_fps)performance.meter.draw(c,performance.range.fixed,unsigned(performance.range.shown));' in f
    assert 'if(hit(PAD_WHITE))performance.show_fps=!performance.show_fps;' in f
    assert f.index('video_end();')<f.index('performance.present(draw&&!s.dead&&l.page==Page::play);')
    code=('#include <cassert>\n#include <initializer_list>\n#include "interface.hpp"\nusing namespace ui;\n'
          +c[c.index('struct LiveFps {'):c.index('struct Performance {')]+PROBE)
    tools=Path('C:/msys64/mingw64/bin')
    env=dict(os.environ,PATH=str(tools)+os.pathsep+os.environ['PATH'])
    with tempfile.TemporaryDirectory() as td:
        d=Path(td)
        (d/'check.cpp').write_text(code)
        subprocess.run([tools/'g++.exe','-std=gnu++17','-O2','-I',SRC,'-I',ROOT/'xbox/content',
                        '-I',ROOT/'reverse_engineering/native_prototype/main_menu/assets',
                        d/'check.cpp','-o',d/'check.exe'],env=env,check=True)
        subprocess.run([d/'check.exe'],env=env,check=True)
if __name__=='__main__':
    run()
