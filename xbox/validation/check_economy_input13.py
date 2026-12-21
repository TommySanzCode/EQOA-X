"""Synthetic controller and response sequencing against the shipped input handlers."""
from tempfile import TemporaryDirectory
from pathlib import Path
import os,subprocess
q=Path(__file__).resolve().parent
src=q.parent/'src'
test=r'''
#include <cstdio>
#include <cassert>
#include <cstring>
#include "session.h"
enum class Page {play,store,auction,search_auction,market_list,sell_lot,lot_info,market_confirm,
                 recipes,recipe_info,experiment,craft_ask,craft_result};
struct Layer{ Page page;unsigned which,cursor,first=0; } l,parents[12];
Link s{};
struct {unsigned held,pressed,tick,rowskip,edit_kind;char entry[128];} g;
unsigned depth,last,words[36],sent;
enum {A=1,B=2,X=4,Y=8,back=16,start=32,PAD_WHITE=64,PAD_BLACK=128,PAD_LT=256,PAD_RT=512,
      PAD_UP=1024,PAD_DOWN=2048,LEFT=4096,RIGHT=8192};
void push(Page p,unsigned w=0){assert(depth<12);parents[depth++]=l;l={p,w,0};}
void pop(){assert(depth);l=parents[--depth];}
void root(Page p){depth=0;l={p,0,0};}
bool hit(unsigned mask){return g.pressed&mask;}
int horizontal(){return hit(RIGHT)-hit(LEFT);}
int vertical(){return hit(PAD_DOWN)-hit(PAD_UP);}
unsigned cycle(unsigned n,int d,unsigned count){return (n+count+d)%count;}
void select(unsigned n){l.cursor=n?cycle(l.cursor,vertical(),n):0;}
void hint(const char*){}
void sound_ui(unsigned){}
void edit_line(unsigned,unsigned,const char*,const char*){}
const char* word(unsigned){return "";}
int request(unsigned kind,const void *p,unsigned n){
 assert(n<=sizeof words);memcpy(words,p,n);sent++;last=kind;return 1;
}
void format_notice(char*,unsigned,unsigned,const char*,unsigned){}
#include "market.inc"
#include "workshop.inc"
void key(unsigned k){g.held=g.pressed=k;auction::keys();}
void craft(unsigned k){g.held=g.pressed=k;craft_input();}
int main(){
 root(Page::store);s.store_kind=VAULT;s.store_seq=1;s.deposit=1000;
 auto &m=s.market;m.bank=8;m.ready=1;
 s.stock_count=1;s.stock[0].count=4;s.stock[0].price=200;s.stock[0].id=90;
 auction::open();l.cursor=4;key(A);key(A);key(start);
 assert(l.page==Page::market_confirm&&auction::fee()==2);
 s.stock_seq++;auction::receive();
 assert(l.page==Page::sell_lot&&!l.which&&sent==0);
 key(B);assert(l.page==Page::auction);
 key(A);key(A);key(start);key(A);key(A);
 assert(sent==1&&last==42&&words[1]==2&&words[2]==90&&words[3]==8&&words[6]==4&&words[8]==12);
 m.id=words[0];m.result=1;++m.changed;auction::receive();
 assert(l.page==Page::sell_lot&&!l.which&&depth==2);
 key(B);assert(l.page==Page::auction&&depth==1);
 l.cursor=0;key(A);key(start);
 assert(words[1]==1);
 m.id=words[0];m.result=6;m.count=1;m.stamp=22;++m.changed;
 auto &a=m.lots[0];a.quantity=4;a.minutes=60;a.minimum=125;a.buyout=480;a.key=72;
 auction::receive();key(A);
 assert(auction::total(480)==480);
 key(back|Y);assert(l.page==Page::lot_info);
 key(Y);m.invalid=1;auction::receive();assert(sent==2&&l.page==Page::market_list);
 a.flags=1;m.invalid=0;key(A);key(PAD_DOWN);key(PAD_RT);
 assert(auction::total(480)==1920);key(Y);assert(l.page==Page::lot_info);
 key(PAD_LT);key(RIGHT);key(Y);key(A);
 assert(sent==3&&words[1]==4&&words[2]==72&&words[6]==2&&words[4]==480);
 // The bid reply invalidates its quote and refreshes the page exactly once.
 m.id=words[0];m.result=1;++m.changed;auction::receive();
 assert(l.page==Page::market_list&&m.invalid&&sent==4&&words[1]==1);
 key(A);assert(sent==4);
 auto results=[&](unsigned base,unsigned count){
    m.id=words[0];m.result=6;m.invalid=0;m.count=count;++m.stamp;++m.changed;
    for(unsigned i=0;i<count;i++)m.lots[i].key=base+i;
    auction::receive();
 };
 results(70,20);assert(l.cursor==2);
 key(PAD_RT);assert(words[3]==89&&words[4]==1);
 results(90,20);assert(!l.cursor&&auction::f.shown.page==1);
 l.cursor=9;key(X);assert(words[3]==89&&words[4]==1);
 results(92,20);assert(l.cursor==7&&auction::f.shown.page==1);
 key(X);results(93,3);assert(l.cursor==2);
 key(PAD_LT);assert(words[3]==93&&words[4]==2);
 results(73,20);l.cursor=17;key(X);assert(words[3]==93&&words[4]==2);
 results(73,20);assert(l.cursor==17);
 key(B);key(B);l.cursor=2;key(A);results(10,20);
 key(PAD_RT);assert(words[2]==2&&words[3]==20);results(30,2);l.cursor=1;
 key(X);assert(words[2]==2&&words[3]==20);results(30,2);assert(l.cursor==1);
 key(B);l.cursor=4;s.stock_count=4;for(unsigned j=1;j<4;j++)s.stock[j]=s.stock[0];
 key(A);l.cursor=3;key(A);key(B);
 assert(l.page==Page::sell_lot&&!l.which&&l.cursor==3);
 key(A);key(start);key(A);assert(words[1]==2);
 --s.stock_count;++s.stock_seq;m.id=words[0];m.result=1;++m.changed;auction::receive();
 key(A);assert(l.page==Page::sell_lot&&!l.which&&l.cursor==2);
 root(Page::experiment);auto &w=s.workshop;w.materials=1;w.items[0]={7,70,2,"Flour"};
 s.item_count=1;auto &it=s.items[0];it.id=7;it.count=2;it.equip=-1;strcpy(it.name,"Flour");
 craft(A);craft(A);craft(A);assert(workshop.used==2);craft(start);
 it.count=1;craft(A);assert(last==37&&words[0]==0&&workshop.used==0);
 w.inventory_rev++;craft_receive();it.count=2;
 craft(A);craft(A);craft(start);craft(A);assert(words[0]==4&&words[1]==2&&words[3]==7&&words[4]==70&&words[6]==70);
 puts("PASS auction confirmation, invalidation, unit limits, controller and ingredient counts");
}
'''
field=(src/'field.cpp').read_text()
move=field[field.index('bool social_move(unsigned count){'):field.index('#include "guild.inc"')]
test=test.replace('#include "market.inc"',move+'\n#include "market.inc"')
compiler=Path('C:/msys64/mingw64/bin/g++.exe')
env=dict(os.environ,PATH=str(compiler.parent)+os.pathsep+os.environ['PATH'])
with TemporaryDirectory(dir=q/'runs') as folder:
    cpp=Path(folder)/'market13.cpp'
    cpp.write_text(test)
    exe=cpp.with_suffix('.exe')
    subprocess.run([compiler,'-std=c++17','-Wall','-I',src,cpp,'-o',exe],env=env,check=True)
    subprocess.run([exe],env=env,check=True)
