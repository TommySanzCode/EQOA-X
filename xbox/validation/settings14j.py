"""Offline 640x480 snapshots from the production menu with the Xbox glyphs."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse, os, shutil, subprocess, sys
from PIL import Image

here=Path(__file__).resolve().parent
x=here.parent
src=x/'src'
native=x.parent/'reverse_engineering/native_prototype'
sys.path.insert(0,str(x))
from boot import platform_text
program=r"""
#include <cassert>
#include <cstdio>
#include <cstring>
#include "session.h"
#include "interface.hpp"
static FILE *atlas;
extern "C" int media_fetch(const char *name,unsigned at,void *dest,unsigned bytes){
    assert(!strcmp(name,"data\\ui.pix"));
    return !fseek(atlas,at,SEEK_SET)&&fread(dest,1,bytes,atlas)==bytes;
}
extern "C" int save_get(const char*,void*,unsigned){return 0;}
extern "C" int save_set(const char*,const void*,unsigned){assert(false);return 0;}
extern "C" int save_preferences(const FrontLaunch*){return 0;}
extern "C" int command(unsigned,unsigned,unsigned){assert(false);return 0;}
using namespace ui;
struct {FrontLaunch options;unsigned tick;} g;
enum class Page {play,options};
enum : unsigned {A=1,B=2,start=4};
struct {Page page;unsigned cursor,which;} l;
void push(Page p){l={p,0,0};}
void pop(){l={};}
int horizontal(){return 0;}
int vertical(){return 0;}
unsigned cycle(unsigned i,int d,unsigned n){return (i+n+d)%n;}
bool hit(unsigned){return false;}
void pad_vibrate(unsigned,unsigned,unsigned){}
void sound_ui(unsigned){}
void sound_settings(const FrontLaunch*){}
Link s{};
#include "settings.inc"
#include "start_menu.hpp"
#include "paint.hpp"
#include "settings_display.inc"
bool decode(unsigned k,unsigned n,unsigned v){
    auto number=[](unsigned x){return x;};
    unsigned b=v;
    switch(k){
        __WIRE__
        default:return false;
    }
    return true;
}
static unsigned frame[480][640];
void snap(const char *name,unsigned page,unsigned line){
    l={Page::options,line,page};Canvas c{frame[0],640};
    c.box(0,0,640,480,0xff111722);settings_draw(c);
    auto *out=fopen(name,"wb");assert(out);
    assert(fwrite(frame,sizeof frame,1,out)==1&&fclose(out)==0);
}
int main(int argc,char**argv){
    assert(argc==2);atlas=fopen(argv[1],"rb");assert(atlas);
    g.options.auto_attack=1;g.options.third_person=1;g.options.battle_music=8;
    g.options.music_volume=.8f;g.options.fx_volume=.9f;g.options.vibration=1;g.options.sound_output=1;
    settings_begin();snap("menu.bgra",0,1);snap("game.bgra",1,0);
    assert(decode(214,4,0)&&!s.filter_state);snap("standard.bgra",2,4);
    assert(decode(214,4,2)&&s.filter_state==2);
    assert(!decode(214,0,1)&&!decode(214,8,1)&&!decode(214,4,4)&&s.filter_state==2);
    snap("interface.bgra",2,5);snap("sound.bgra",3,1);snap("save.bgra",4,1);
    snap("saving.bgra",5,0);snap("failed.bgra",6,0);
    option_ui::frames=4;l.which=option_ui::saving;
    for(int i=0;i<4;i++)settings_keys();
    assert(l.which==option_ui::failed);
    assert(fclose(atlas)==0);
}
"""
def run(folder):
    compiler=Path('C:/msys64/mingw64/bin/g++.exe')
    env=dict(os.environ,PATH=str(compiler.parent)+os.pathsep+os.environ['PATH'])
    with TemporaryDirectory(dir=here) as tmp:
        path=Path(tmp)
        hud=(src/'field_hud.inc').read_text()
        menu=(src/'start_menu.inc').read_text()
        raw=hud[:hud.index('// The texture covers')]+'}\n'
        raw+=menu[menu.index('namespace menu_display {'):menu.index('constexpr unsigned class_icon')]
        raw+=menu[menu.index('using field_display::text;'):menu.index('void reticle(')]
        raw+=menu[menu.index('struct Paint {'):menu.index('    void rail(')]
        raw+=menu[menu.index('    void outline('):menu.index('    void heading(')]+'};}\n'
        (path/'paint.hpp').write_text(raw)
        cpp=(src/'session.cpp').read_text()
        code=cpp[cpp.index('case FILTER_STATE:'):cpp.index('case PICKER_CONTEXT:')]
        (path/'test.cpp').write_text(program.replace('__WIRE__',code))
        shutil.copyfile(x/'content/ui_data.hpp',path/'ui_data.hpp')
        platform_text.stage_client_words(path/'ui_data.hpp')
        paths=[path,src,x/'input',x.parent/'include',native/'main_menu/assets',native/'zone_walk_link']
        exe=path/'test.exe'
        subprocess.run([compiler,'-std=c++17','-O2',*['-I'+str(i) for i in paths],path/'test.cpp','-o',exe],check=True,env=env)
        subprocess.run([exe,x/'dist/playtests/Build-05/EQOA/data/ui.pix'],check=True,env=env,cwd=path)
        if folder:
            folder.mkdir(parents=True,exist_ok=False)
            for frame in path.glob('*.bgra'):
                picture=Image.frombytes('RGB',(640,480),frame.read_bytes(),'raw','BGRX')
                picture.save(folder/(frame.stem+'.png'))
        print('PASS negotiated tiers, invalid state lengths, save failure and eight option frames')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path)
    run(parser.parse_args().out)
