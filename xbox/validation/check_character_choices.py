"""Exercise Xbox class gating, creation and roster edits without a live server."""
from pathlib import Path
import os
import subprocess
import tempfile

x=Path(__file__).resolve().parents[1]
src=x/'src'
compiler=Path('C:/msys64/mingw64/bin/g++.exe')
env=dict(os.environ,PATH=str(compiler.parent)+os.pathsep+os.environ['PATH'])

def part(path,a,b):
    code=(src/path).read_text()
    i=code.index(a)
    return code[i:code.index(b,i)]

program=r"""
#include <cassert>
#include <initializer_list>
#include <cmath>
#include <cstdio>
#include <cstring>
#include "port.h"
#include "session.h"
#include "actors.h"
#include "media.h"
#include "ui_data.hpp"
using namespace disc_ui;
Link s;
constexpr unsigned none=~0u,A=1,B=2,X=4,Y=8,start=16,back=32;
enum class Page { connect, people };
struct {Page page;unsigned cursor,first,which;} l;
struct {unsigned pressed,held,tick,info_until,steps[8],race_index,roster_id,roster_row,roster_revision,roster_look[4],roster_steps[8];Create draft;} g;
bool hit(unsigned key){return g.pressed&key;}
void root(Page v){l.page=v;}
void hint(const char*){}
namespace notes { unsigned roster_id; void order(){} }
int dx=0,dy=0;
int vertical(){return dy;}
int horizontal(){return dx;}
unsigned cycle(unsigned i,int d,unsigned n){return(i+n+d)%n;}
unsigned tag,length,payload[64];
extern "C" int request(unsigned k,const void *data,unsigned n){
    tag=k;length=n;assert(n<=sizeof payload);memcpy(payload,data,n);return 1;
}
"""
program+=part('field.cpp','struct RaceRow {','unsigned points(){')
program+=part('creation.inc','namespace creation_ui {','void name_input(')+'}\n'
program+=part('roster_actions.inc','namespace roster_actions {','void draw(Canvas')+'}\n'
program+=r"""
int main(){
    using namespace creation_ui;
    s.roster_stamp=5;s.race_count=1;s.offered[0].id=11;s.offered[0].classes=1;
    choose_race(11,0);
    s.all_classes=1;
    assert(!available(15));
    s.totem.id=15;
    assert(!available(15));
    s.totem.allowed[0]=1u<<11;
    assert(available(15));
    g.draft.profession=15;
    assert(submit()&&tag==56&&length==120&&payload[3]==15);
    choose_race(0,1);
    assert(!available(15)&&g.draft.profession!=15&&submit()&&tag==3);
    s.original_count=4;
    for(unsigned i=0;i<4;i++){
        auto &o=s.original[i];o.race=6;o.sex=1;o.row=i/2;o.step=i%2;o.kind=2;
    }
    g.steps[0]=g.steps[1]=1;
    assert(submit()&&tag==56&&length==120&&payload[22]==1&&payload[23]==1);
    s.character_count=1;s.characters[0].id=7;s.characters[0].race=6;
    auto &r=s.saved[0];r.id=7;r.race=6;r.sex=1;s.saved_count=1;
    for(auto &v:r.steps)v=none;
    r.steps[0]=r.steps[1]=0;
    roster_actions::choose(roster_actions::custom);
    // The detail packet catches up while the menu is open.
    r.steps[0]=r.steps[1]=1;
    assert(LookRows(&r,g.roster_steps).current(1)->step==1);
    g.pressed=A;assert(roster_actions::handle(1));
    assert(tag==52&&length==24);
    l.cursor=0;roster_actions::choose(roster_actions::custom);
    g.roster_row=5;g.pressed=0;dx=1;assert(roster_actions::handle(1));
    dx=0;g.pressed=A;assert(roster_actions::handle(1));
    assert(tag==52&&length==56&&payload[6]==none&&payload[7]==0);
    for(unsigned i=8;i<14;i++)assert(payload[i]==none);
    puts("PASS: class offers, classic creation, skin and tattoo creation, late roster values, partial edits");
}
"""
with tempfile.TemporaryDirectory() as td:
    d=Path(td);(d/'test.cpp').write_text(program)
    paths=[src,x/'content',x/'input',x.parent/'include',x.parent/'reverse_engineering/native_prototype/zone_walk_link']
    subprocess.run([compiler,'-std=c++17','-O2',*['-I'+str(i) for i in paths],d/'test.cpp','-o',d/'test.exe'],check=True,env=env)
    subprocess.run([d/'test.exe'],check=True,env=env)
