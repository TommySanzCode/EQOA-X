"""Replay the Xbox menu and commerce handlers locally, with no player or host writes."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
SRC=HERE.parent/'src'

def run(cases,src=SRC):
    def part(file, start, end):
        text=(src/file).read_text()
        first=text.index(start)
        return text[first:text.index(end,first)]

    field='field.cpp'
    net='session.cpp'
    code=r'''
#include <cassert>
#include <cstdio>
#include <cstring>
#include <utility>
#include "session.h"
#include "loot_cursor.hpp"
constexpr unsigned none=~0u;
enum {A=1,B=2,X=4,Y=8,start=16,PAD_LT=32,PAD_RT=64,PAD_BLACK=128,
      PAD_UP=256,PAD_DOWN=512,PAD_LEFT=1024,PAD_RIGHT=2048};
Link s{},&state=s;
unsigned char tx[4096];
unsigned outgoing,opens;
struct {bool open;void advance(Link&){};} dialogue;
void sound_ui(unsigned n){if(n==15)++opens;}
void sound_settings(int*){}
void focus_menu(){}
void hint(const char*){}
const char *word(unsigned){return "";}
namespace squad {
    bool master(){return false;}
    void assign(const Gear&){}
    void ask(unsigned,unsigned,unsigned,const char*){}
    unsigned size(){return 0;}
    unsigned id(unsigned){return 0;}
    const char *name(unsigned){return "";}
}
unsigned guild_order(unsigned i){return i;}
'''+part(field,'enum class Page','struct Game {')+r'''
struct {
    unsigned operation,item_ref,quantity,maximum,quantity_step,asking_price,ref_index;
    unsigned tick,held,pressed,depth,rowskip,store_seen;
    bool inside;int options;
    Layer active,parents[12],bank_other;loot_cursor::State loot;
} g;
Layer &l=g.active;
'''+part(field,'unsigned cycle(','void hint(')+part(field,'void go(Page','void error(')+part(
    net,'unsigned number(','bool pending(')+part(net,'template<class T,unsigned N>bool rows','// VIClient::ShowDialog')+part(
    net,'extern "C" int request(','extern "C" void send_walk(')+r'''
bool decode(unsigned id,const void *data,unsigned n){
    auto *b=(const unsigned char *)data;
    switch(id){
'''+part(net,'    case INVENTORY:', '    case ROSTER:')+part(
    net,'    case SOUND_CUE:', '    case ABILITIES:')+r'''
    default:return false;
    }
    return true;
}
'''+part('field_actions.inc','struct FieldSelection','struct PendingSkill')+r'''
namespace auction {void open(){push(Page::auction);}}
#include "counter.inc"
#include "social_input.inc"
'''+part('contacts.inc','struct LetterDraft','void compose(')+part(
    'progress.inc','struct ProgressMenu','unsigned mastery_rows(')+r'''
void dispatch(){
'''+part(field,'    if(g.inside&&!s.dead&&g.store_seen!=','    if(g.inside){pending_skill')+r'''
}
void press(unsigned mask=0){
    g.pressed=g.held=mask;
    if(counter_active())counter_keys();
}
Gear pack[16],stock[16];
void header(unsigned kind,unsigned owner,const char *msg="Hello"){
    struct {unsigned kind,owner;char greeting[256];} q{kind,owner,{}};
    strcpy(q.greeting,msg);
    assert(decode(REFRESH_MENU,&q,sizeof q));
}
'''

    compiler=Path('C:/msys64/mingw64/bin/g++.exe')
    env=dict(os.environ,PATH=str(compiler.parent)+os.pathsep+os.environ['PATH'])
    with TemporaryDirectory(dir=HERE/'runs') as tmp:
        cpp=Path(tmp)/'counter.cpp'
        cpp.write_text(code+cases)
        exe=cpp.with_suffix('.exe')
        subprocess.run([compiler,'-std=c++17','-O2','-Wall','-I',src,cpp,'-o',exe],env=env,check=True)
        subprocess.run([exe],env=env,check=True)
