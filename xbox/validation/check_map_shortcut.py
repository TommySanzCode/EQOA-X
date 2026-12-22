"""Exercise the Xbox map and compass code with generated MAP2 files, without a server.

Run with an EQOA installation directory containing the six converted data/w*.map
files. Build a temporary desktop executable and substitute memory for the console
save device, packet sender and UI text rasterizer.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import os
import subprocess

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'src'

PRELUDE = r'''
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <algorithm>
#include "port.h"
#include "session.h"
#include "hud_layout.hpp"
#include "atlas.h"
namespace client {
struct File {
    FILE *f=nullptr;
    void close(){if(f)fclose(f);f=nullptr;}
    bool open(const char *path){close();f=fopen(path,"rb");return f;}
    bool read(unsigned at,void *dest,unsigned bytes){
        return f&&!fseek(f,at,SEEK_SET)&&fread(dest,1,bytes,f)==bytes;
    }
};
}
'''

MOCKS = r'''
constexpr unsigned A=1,B=2,X=4,Y=8,start=16,back=32;
constexpr unsigned gold=1,green=2,ivory=3,sea=4,dim=5,ink=6,red=7,sand=8;
constexpr unsigned worlds[]={10,11,12,13,14,15};
const char *word(unsigned){return "Test";}
enum class Page {play,menu,journal,atlas,objectives,abandon,marker,share_pin};
struct {Page page;unsigned cursor,which;} l;
struct {
    field_hud::StartKey start_key;
    unsigned pressed,held,tick,attack,target;
} g;
unsigned pixels[640*480],pin_labels;
struct Canvas {
    unsigned *pixels;
    int pitch;
    void box(int x,int y,int w,int h,unsigned colour){
        assert(x>=0&&x+w<=640&&y>=0&&y+h<=480);
        for(int row=y;row<y+h;row++)
            std::fill_n(pixels+pitch*row+x,w,colour);
    }
    void dot(int x,int y,unsigned colour){box(x,y,1,1,colour);}
    int width(const char *p){return 6*int(strlen(p));}
    void center(int,const char *p,unsigned=0,int=320){if(!strcmp(p,"!")||!strcmp(p,"?"))++pin_labels;}
    void text(...){} void prompt(...){} void row(...){} void window(...){} void title(...){} void wrap(...){}
} c{pixels,640};
Link s; RwlFrame view;
unsigned filter_sent=999,attack_stops;
extern "C" int command(unsigned k,unsigned op,unsigned n){
    assert(k==GUIDE_ACTION&&op==0);filter_sent=n;return 1;
}
extern "C" int request(unsigned,const void*,unsigned){return 1;}
namespace notes {
    unsigned scope=10;
    struct {unsigned who=7;char quest[3][16];} data;
    void toggle(const char *){} bool watched(const char *){return false;}
}
namespace instance { bool running;bool skip(){return running;} }
namespace reports {bool send(unsigned,unsigned,unsigned,unsigned){return true;}}
namespace quest_display {void draw(Canvas&,bool){}}
void hint(const char *){}
bool hit(unsigned mask){return g.pressed&mask;}
void root(Page page){g.start_key={};l={page,0,0};}
void push(Page page){root(page);}
void pop(){root(l.page==Page::marker?Page::atlas:Page::play);}
void sound_ui(int){}
bool swing_request(int){++attack_stops;return true;}
int vertical(){return hit(PAD_DOWN)-hit(PAD_UP);}
int horizontal(){return hit(PAD_RIGHT)-hit(PAD_LEFT);}
void select(unsigned){}
unsigned cycle(unsigned p,int d,unsigned n){return n?(p+n+d)%n:0;}
const Entity *find(unsigned){return nullptr;}
unsigned char saved[64];char last_path[32];
int save_set(const char *p,const void *b,unsigned n){
    assert(n==sizeof saved&&strlen(p)<sizeof last_path);
    strcpy(last_path,p);memcpy(saved,b,n);return true;
}
int save_get(const char *p,void *b,unsigned n){
    if(strcmp(p,last_path)||n!=sizeof saved)return false;
    memcpy(b,saved,n);return true;
}
#include "navigation.inc"
'''

TESTS = r'''
void tap(unsigned key,unsigned held,unsigned now){
    g.pressed=key;g.held=held;g.tick=now;
    if(l.page==Page::play)controls();
    else guide_keys({});
}
int main(){
    using namespace field_hud;
    view.supported=true;view.walker[0]=16000;view.walker[2]=16000;
    guide_reset();root(Page::play);
    tap(start,start,100); assert(l.page==Page::menu);
    root(Page::play);s.live_flags=map_shortcut;g.attack=1;
    tap(start,start,200);tap(0,start,699);assert(l.page==Page::play&&g.attack);
    tap(0,0,699);assert(l.page==Page::menu&&!g.attack&&attack_stops==1);
    root(Page::play);tap(start,start,1000);tap(0,start,1500);assert(l.page==Page::atlas);
    tap(0,start,1700);tap(0,0,1701);assert(l.page==Page::atlas);
    tap(B,B,1710);assert(l.page==Page::play);
    tap(start,start,1900);instance::running=true;tap(0,start,2450);
    instance::running=false;tap(0,0,2451);assert(l.page==Page::play);
    tap(start,start,~0u-100);tap(0,0,420);assert(l.page==Page::atlas);
    s.live_flags=map_locked;guide_update();assert(l.page==Page::play);
    open_map();assert(l.page==Page::play);
    puts("PASS press, tap, long hold, release, interruption, tick wrap and map lock");
    s.live_flags=map_shortcut;
    for(unsigned world=0;world<6;world++){
        root(Page::play);s.player.world=world;
        assert(survey::open(world));
        // Read an actual cell centre on each disc map.
        const auto &cell=survey::cells[survey::count/2];
        view.walker[0]=cell.col*2000+1000;view.walker[2]=cell.row*2000+1000;
        tap(start,start,2000);tap(0,start,2501);assert(l.page==Page::atlas);
        for(int scale=16;scale<=1024;scale*=2){
            route::nav.scale=scale;
            assert(survey::render(pixels,640,route::nav.x,route::nav.z,scale));
            assert(std::any_of(pixels,pixels+640*survey::height,[](unsigned p){return (p&0xffffff)&&p!=0xff111f2e;}));
        }
        route::nav.scale=256;
        tap(PAD_RIGHT,PAD_RIGHT,2540);tap(A,A,2600);
        assert(route::visible(route::mine())&&route::mine().x>view.walker[0]+15);
        guide_draw(c);
    }
    guide_reset();guide_update();
    for(unsigned i=0;i<6;i++)assert(route::nav.personal[i].set);
    notes::data.who++;guide_reset();guide_update();assert(!route::mine().set);
    notes::data.who--;guide_reset();guide_update();assert(route::mine().set);
    puts("PASS 6 MAP2 regions, 7 zoom levels, 6 saved pins, character isolation");
    view.camera_direction[2]=-1;
    guide_hud(c);
    assert(pixels[70*640+64]==ivory&&pixels[70*640+63]==route::own);
    int x,y;
    assert(waypoint(0,-15000,view.camera_direction,25,x,y)&&x==39&&y==29);
    assert(waypoint(-100,0,view.camera_direction,25,x,y)&&x==14&&y==54);
    assert(waypoint(0,100,view.camera_direction,25,x,y)&&y==79);
    view.camera_direction[2]=0;view.camera_direction[0]=.6f;
    assert(waypoint(90,0,view.camera_direction,25,x,y)&&x==39&&y==29);
    assert(!waypoint(0,0,view.camera_direction,25,x,y));
    puts("PASS player-relative compass pixel, long range, all cardinal bearings and camera rotation");
    root(Page::play);open_map();tap(back,back,2700);
    assert(route::nav.x==route::mine().x);
    tap(A,A,2750);assert(!route::mine().set);
    auto &q=s.guide;q.world=s.player.world;q.markers=1;
    q.pins[0].x=view.walker[0]+200;q.pins[0].z=view.walker[2];q.pins[0].kind=1;
    strcpy(q.pins[0].name,"Test");
    guide_draw(c);assert(!pin_labels&&!route::count());
    q.offered=q.filters=1;guide_draw(c);assert(pin_labels==1&&route::count()==1);
    tap(PAD_BLACK,PAD_BLACK,2780);tap(Y,Y,2820);assert(l.page==Page::marker);
    tap(A,A,2850);assert(route::mine().x==q.pins[0].x&&l.page==Page::atlas);
    tap(PAD_R3,PAD_R3,2900);assert(filter_sent==1);q.filter=32;
    tap(PAD_R3,PAD_R3,2950);assert(filter_sent==255&&!route::count());q.filter=255;
    tap(PAD_R3,PAD_R3,3000);assert(filter_sent==0);q.filter=0;
    tap(Y,Y,3050);assert(l.page==Page::marker);
    q.offered=0;guide_update();assert(l.page==Page::atlas&&!route::count());
    q.offered=1;q.world=0;assert(!route::count());
    q.world=5;q.filter=255;route::nav.show_pins=false;
    root(Page::play);open_map("Test");assert(filter_sent==0&&route::nav.seek[0]);
    q.filter=0;++q.revision;tap(0,0,3100);
    assert(route::nav.x==q.pins[0].x&&!route::nav.seek[0]);
    q.filter=255;route::nav.show_pins=false;
    root(Page::play);open_map("Test");tap(PAD_LEFT,PAD_LEFT,3200);
    q.filter=0;++q.revision;tap(0,0,3300);
    assert(route::nav.x!=q.pins[0].x&&!route::nav.seek[0]);
    view.walker[0]=route::mine().x;guide_update();assert(!route::mine().set);
    puts("PASS marker permissions, filters, details, placement, revocation, arrival and removal");
    survey::close();
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game', type=Path)
    parser.add_argument('--compiler',type=Path,default=Path('C:/msys64/mingw64/bin/g++.exe'))
    args=parser.parse_args()
    env=dict(os.environ,PATH=str(args.compiler.parent)+os.pathsep+os.environ['PATH'])
    paths=[SRC,HERE.parent/'content',HERE.parent/'input',HERE.parents[1]/'include',
           HERE.parents[1]/'reverse_engineering/native_prototype/zone_walk_link']
    field=(SRC/'field.cpp').read_text()
    control=field[field.index('void controls(){'):field.index('    if((s.extras&(1u<<20))')]
    atlas=(SRC/'atlas.cpp').read_text().replace('#include "disk.hpp"','')
    with TemporaryDirectory() as td:
        program=Path(td)/'check.cpp'
        program.write_text(PRELUDE+atlas+MOCKS+control+'}\n'+TESTS)
        exe=program.with_suffix('.exe')
        subprocess.run([args.compiler,'-std=c++17','-O2',*['-I'+str(x) for x in paths],
                        program,'-o',exe],env=env,check=True)
        subprocess.run([exe],env=env,cwd=args.game,check=True)


if __name__=='__main__':
    main()
