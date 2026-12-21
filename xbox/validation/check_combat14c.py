"""Check the Xbox renderer and input handlers with an isolated actor and packet sink."""
import os,subprocess,tempfile
from pathlib import Path
q=Path(__file__).resolve().parent
src=q.parent/'src'
cpp=r'''
#include <cstdio>
#include <cstring>
#include <cassert>
#include "session.h"
#include "combat_view.hpp"
struct Canvas {
    unsigned *pixels,pitch;
    BLEND_SOURCE
};
struct {
    unsigned target,tick,attack;bool first_person;
    struct {bool auto_attack,damage_disabled;} options;
    struct {bool manual;} aim;
    struct {bool inside;} body;
} g;
constexpr unsigned none=~0u;
Link s{};
RwlFrame view{};
int actor_slot(unsigned id,int slot,float *m){
    assert(slot==4);m[12]=0;m[13]=1;m[14]=10;
    return id==17?2:0;
}
bool in_group(unsigned){return false;}
void hint(const char*){}
unsigned sent,last;
int command(unsigned op,unsigned key,unsigned arg){
    assert(op==ATTACK&&key==g.target);
    ++sent;last=arg;return 1;
}
int request(unsigned op,const void *p,unsigned len){
    assert(op==SWING_REQUEST&&len==12);
    auto *v=(const unsigned *)p;
    assert(v[0]==g.target&&v[2]==s.select_nonce);
    ++sent;last=v[1];return 1;
}
FIELD_CODE
#include "combat_display.inc"
unsigned pixels[480*640];
Canvas c{pixels,640};
int frame(unsigned k,bool visible=true){
    memset(pixels,0,sizeof pixels);
    g.tick=k;fight_ui::draw(c,visible);
    int n=0;for(auto p:pixels)n+=p!=0;
    return n;
}
// A deterministic color strip for the offline comparison report. Render
// straight to the fixture's 640-pixel canvas, with a black scene beneath.
void preview(const char *path){
    memset(pixels,0,sizeof pixels);
    for(unsigned i=0;i<6;i++){
        combat_view::Ring ring;
        for(int j=0;j<80;j++)ring.advance(21,i,.033f,false);
        ring.draw(c,{50.f+i*100.f,50.f},{86,86},2013);
    }
    auto out=fopen(path,"wb");assert(out);
    for(int y=0;y<100;++y)for(int x=0;x<600;++x){
        auto rgb=pixels[y*640+x];
        for(unsigned ch=0;ch<3;ch++)fputc(combat_view::channel(rgb,ch),out);
    }
    assert(fclose(out)==0);
}
int main(int argc,char **argv){
    if(argc>1)preview(argv[1]);
    using combat_view::consider;
    assert(consider(20,23)==0&&consider(20,21)==1&&consider(20,20)==2);
    assert(consider(20,19)==3&&consider(20,15)==4&&consider(20,14)==5);
    assert(consider(27,20)==4&&consider(5,2)==4&&consider(0,1)==-1);
    assert(combat_view::opacity(.25f)==1&&combat_view::opacity(.75f)==.5f);
    s.player.who.id=77;s.player.who.level=20;s.pet=none;
    s.entity_count=1;auto &e=s.entities[0];
    e.id=17;e.level=24;e.hp=255;e.model=1;e.pos[2]=10;
    g.target=none;attack();assert(!sent);
    g.target=17;e.flags=128;attack();assert(!sent);
    e.flags=1<<16;g.options.auto_attack=1;
    attack();assert(sent==1&&last&&g.attack);
    attack();assert(sent==2&&!last&&!g.attack);
    e.flags=2<<16;attack();assert(sent==3&&!last);
    e.flags=128;s.duel.enemy=e.id;s.duel.pet=none;s.duel.running=1;
    s.retail_caps=true;s.select_nonce=471;
    attack();assert(sent==4&&last);
    s.duel.running=0;g.attack=0;attack();assert(sent==4);
    s.duel.running=1;s.duel.enemy=33;s.duel.pet=e.id;
    attack();assert(sent==5&&last);
    s.duel={};g.attack=0;e.flags=2<<16;attack();assert(sent==6&&!last);
    g.target=none;
    view.combined[0]=view.projection[0]=1.345f;
    view.combined[5]=view.projection[5]=1.92f;
    view.combined[11]=1;view.camera_direction[2]=1;
    assert(!frame(0));g.target=17;s.target_info=true;
    assert(frame(33)>0);
    for(int i=2;i<61;i++)frame(i*33);
    int n=frame(2013);
    assert(n>100&&fight_ui::state.ring.fade==0);
    int left=640,right=0,top=480,bottom=0;unsigned r=0,b=0;
    for(int i=0;i<480*640;i++)if(auto p=pixels[i]){
        assert(!(p>>24)); int x=i%640,y=i/640;
        if(x<left)left=x;if(x>right)right=x;if(y<top)top=y;if(y>bottom)bottom=y;
        r+=(p>>16)&255;b+=p&255;
    }
    printf("Settled red ring at slot 4: %d..%d, %d..%d, %d pixels\n",left,right,top,bottom,n);
    assert(r>10*b&&left+right>=637&&left+right<=641&&top+bottom>=390&&top+bottom<=396);
    assert(!frame(2046,false));assert(frame(2079)>0);
    assert(fight_ui::state.ring.fade>.8f);
    view.combined[11]=-1;assert(!frame(2112));view.combined[11]=1;
    g.target=77;view.walker[2]=10;g.first_person=true;assert(!frame(2145));
    g.first_person=false;assert(frame(2178)>0);
    g.target=none;assert(!frame(2211));
    s.hits[s.hit_at++]={77,17,2211,-45};
    assert(frame(2491)>0);assert(!frame(3211));
    g.first_person=true;s.hits[s.hit_at++]={17,77,3211,-23};
    assert(!frame(3440));
    g.first_person=false;
    s.hits[s.hit_at++]={17,77,3440,-23};assert(frame(3640)>0);
    g.options.damage_disabled=true;assert(!frame(3680));
    puts("PASS target selection, self, clipping, flash, con colors, melee, corpse, digits, expiry and hidden state.");
}
'''
field=(src/'field.cpp').read_text()
ui=(src/'interface.hpp').read_text()
commands=field[field.index('bool swing_request(unsigned next){'):field.index('void target(unsigned id){')]
commands+=field[field.index('bool duel_enemy(unsigned id){'):field.index('bool targetable(')]
commands+=field[field.index('void attack(){'):field.index('bool player_target(')]
cpp=cpp.replace('FIELD_CODE',commands).replace('BLEND_SOURCE',ui[ui.index('void blend(int x,'):ui.index('void box(int x,')])
compiler=Path('C:/msys64/mingw64/bin/g++.exe')
env=dict(os.environ,PATH=str(compiler.parent)+os.pathsep+os.environ['PATH'])
with tempfile.TemporaryDirectory(dir=q/'runs') as folder:
    path=Path(folder)/'combat.cpp';path.write_text(cpp)
    exe=path.with_suffix('.exe')
    subprocess.run([compiler,'-std=c++17','-O2','-ffp-contract=off','-I',src,path,'-o',exe],env=env,check=True)
    subprocess.run([exe,q/'runs/rings14c.rgb'],env=env,check=True)
