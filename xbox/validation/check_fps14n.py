"""Exercise actual half-second meter and the saved slow-window totals."""
import os
import subprocess
import tempfile
from pathlib import Path
import check_fps14m as hud

SRC=hud.SRC
MAIN=r'''
unsigned scene_stats[17],now;
FrameCounts frame_counts;
unsigned scene_time_ms(){return now;}
unsigned free_kib(){return 6000;}
struct {unsigned tick;} g;
int main(){
    assert(!performance.show_fps);
    performance.show_fps=true;
    performance.reset_route();
    assert(performance.show_fps);
    performance.show_fps=false;
    char report[640];
    now=0xffffff00u;
    performance.reset_route();
    performance.present(true);
    assert(!performance.windows.format(report,sizeof report));
    auto advance=[](unsigned count,unsigned step){
        for(unsigned i=0;i<count;++i){
            now+=step;performance.present(true);
        }
    };
    advance(15,34);
    assert(!strcmp(performance.meter.label,"29.4 FPS"));
    frame_counts={1,2048,3,2,0,1,2};
    for(unsigned j=0;j<17;j++)scene_stats[j]=j;
    advance(10,50);
    assert(!strcmp(performance.meter.label,"20.0 FPS"));
    advance(3,80);
    performance.present(false);
    now+=20000;performance.present(true);
    advance(1200,25);
    auto &w=performance.windows;
    assert(w.total_ms==31010&&w.below_ms==1010);
    assert(w.worst.ms==500&&w.worst.frames==10&&w.worst.triangles==130);
    assert(w.worst.phase[4]==40&&w.worst.phase[5]==50&&w.worst.actors==140);
    assert(w.worst.read==30&&w.worst.wait==20&&w.worst.vblank==10&&w.worst.reset==20);
    assert(performance.recent.count==1024&&performance.route().rate10==400);
    assert(w.format(report,sizeof report)>0&&strstr(report,"Lowest 20.0 FPS"));
    assert(w.format(report,8)>8);
    performance.reset_route();
    assert(!performance.windows.worst.frames&&!performance.windows.total_ms);
    puts("PASS slow window retained across menus, timer wrap, 1024-interval rollover and cleared on entry.");
}
'''

def run():
    hud.run()
    code=(SRC/'connection.inc').read_text()
    check=('#include <cassert>\n#include "interface.hpp"\n#include "frame_history.hpp"\n#include "view_budget.hpp"\nusing namespace ui;\n'
           +MAIN.split('int main(){')[0]+code[code.index('struct MeterCosts'):code.index('unsigned others(')]
           +'int main(){'+MAIN.split('int main(){')[1])
    tools=Path('C:/msys64/mingw64/bin')
    env=dict(os.environ,PATH=str(tools)+os.pathsep+os.environ['PATH'])
    with tempfile.TemporaryDirectory() as td:
        d=Path(td)
        (d/'test.cpp').write_text(check)
        subprocess.run([tools/'g++.exe','-std=gnu++17','-O2','-I',SRC,'-I',hud.ROOT/'xbox/content',
                        '-I',hud.ROOT/'reverse_engineering/native_prototype/main_menu/assets',
                        d/'test.cpp','-o',d/'test.exe'],env=env,check=True)
        subprocess.run([d/'test.exe'],env=env,check=True)

if __name__=='__main__':
    run()
