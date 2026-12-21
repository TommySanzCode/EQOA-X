"""Drive the actual journal controller with a local command recorder, never a real save."""
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
SRC=HERE.parent/'src'
PRE=r'''
#include <cassert>
#include <cstdio>
#include <cstring>
enum class Page {journal,abandon,objectives,play,share_pin,marker,atlas};
struct Layer {Page page=Page::journal;unsigned cursor=0,which=0,first=0;} l,parent;
enum {A=1,B=2,X=4,Y=8,start=16,GUIDE_ACTION};
using RwlPad=int;
unsigned mask,packets,maps;
int dx,dy;
bool sent=true;
bool hit(unsigned k){return mask&k;}
int horizontal(){return dx;}
int vertical(){return dy;}
void go(Page p){l={p};}
void root(Page p){go(p);}
void pop(){l=parent;}
void push(Page p){parent=l;go(p);}
void hint(const char*){}
void open_map(const char * = nullptr){++maps;}
void select(unsigned){}
unsigned cycle(unsigned,int,unsigned){return 0;}
struct {unsigned quest_count;char quests[8][256];
    struct {unsigned stamp,steps;struct {char name[128];unsigned count;} journal[8];} guide;} s;
namespace route {
    struct {Removal abandon;struct {int x,z;} card;char tracked[128];} nav;
    void transmit(){assert(false);}
    void move(RwlPad){assert(false);}
    void set(int,int){assert(false);}
    void share(int,int){assert(false);}
    bool request(int type,const Removal *data,unsigned bytes){
        ++packets;
        assert(type==GUIDE_ACTION&&bytes==268&&data->op==1&&data->index==1);
        assert(data->stamp==9&&!strcmp(data->text,"second"));
        return sent;
    }
}
'''
POST=r'''
void press(unsigned key,int x=0,int y=0){dx=x;dy=y;mask=key;guide_keys(0);}
int main(){
    press(A);press(Y);assert(!packets&&!maps&&l.page==Page::journal);
    s.quest_count=2;s.guide.stamp=9;
    strcpy(s.quests[0],"first");strcpy(s.quests[1],"second");
    press(0,0,-1);assert(l.cursor==0);
    press(0,0,1);press(0,0,1);assert(l.cursor==1);
    press(Y);assert(maps==1);
    press(A);assert(l.page==Page::abandon&&l.cursor==1);
    press(A);assert(!packets&&l.page==Page::journal&&l.cursor==1);
    press(A);press(0,-1);press(B);assert(!packets);
    press(A);press(0,-1);press(0,1);press(A);assert(!packets);
    press(A);++s.guide.stamp;press(A,-1);--s.guide.stamp;assert(!packets);
    press(A);s.quests[1][0]='S';press(A,-1);s.quests[1][0]='s';assert(!packets);
    press(A);s.quest_count=1;press(A,-1);s.quest_count=2;assert(!packets);
    press(A);sent=false;press(A,-1);assert(packets==1&&l.page==Page::abandon);
    sent=true;press(A);assert(packets==2&&l.page==Page::journal&&s.quest_count==2);
    press(X);assert(l.page==Page::objectives);
    press(X);assert(l.page==Page::journal&&l.cursor==1);
    puts("Journal bounds, map, objectives, default No, cancel, stale replies, send failure and submission path OK.");
}
'''

def run():
    content=(SRC/'navigation.inc').read_text()
    body=content[content.index('void guide_keys('):content.index('namespace route {\nbool locate(')]
    removal=next(line for line in content.splitlines() if line.startswith('struct Removal{'))
    compiler=Path('C:/msys64/mingw64/bin/g++.exe')
    env=dict(os.environ,PATH=str(compiler.parent)+os.pathsep+os.environ['PATH'])
    with TemporaryDirectory(dir=HERE) as t:
        src=Path(t)/'test.cpp'
        exe=Path(t)/'test.exe'
        src.write_text(removal+'\n'+PRE+body+POST)
        subprocess.run([compiler,'-std=c++17','-O2','-Wall',src,'-o',exe],check=True,env=env)
        subprocess.run([exe],check=True,env=env)

if __name__=='__main__':
    run()
