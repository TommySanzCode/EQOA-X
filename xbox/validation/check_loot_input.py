"""Drive the actual counter controller against synthetic Link data and a recorder."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'src'

SETUP = r'''
#include <cassert>
#include <cstdio>
#include <cstring>
#include "session.h"
#include "loot_cursor.hpp"
enum class Page {play,store,listing,quantity,bank_money,sale_confirm};
struct Layer {Page page;unsigned cursor,which,first;} l;
enum {A=1,B=2,X=4,Y=8,start=16,PAD_LT=32,PAD_RT=64,PAD_BLACK=128};
constexpr unsigned none=0xffffffff;
Link s{};
struct {
    unsigned operation,item_ref,quantity,maximum,quantity_step,asking_price,ref_index,held,tick;
    Layer bank_other;
    loot_cursor::State loot;
} g{};
unsigned mask,packets,op,arg,amount,errors,assignments,assigned,asks;
int dy;
bool ok=true,master=false;
int request(unsigned,const void*,unsigned){assert(false);return 0;}
int command(unsigned k,unsigned a,unsigned b){
    ++packets;op=k;arg=a;amount=b;return ok;
}
namespace squad {
    bool master(){return ::master;}
    void assign(const Gear &it){++assignments;assigned=it.id;}
    void ask(unsigned action,unsigned,unsigned,const char*){assert(action==4);++asks;}
}
namespace auction {void open(){assert(false);}}
void sound_ui(unsigned){}
void hint(const char*){++errors;}
void push(Page p,unsigned which=0){l={p,0,which,0};}
void root(Page p){push(p);}
void pop(){push(Page::store,s.store_kind);}
int vertical(){return dy;}
int horizontal(){return mask&256?1:0;}
bool hit(unsigned k){return k&mask;}
void select(unsigned n){l.cursor=cycle(l.cursor,dy,n);}
'''

TESTS = r'''
void press(unsigned k=0,int movement=0){
    mask=k;dy=movement;
    assert(counter_active());
    counter_keys();
}
void open_list(unsigned n){
    s.store_id=100;s.store_kind=LOOT;++s.store_seq;++s.stock_seq;s.stock_count=n;
    for(unsigned i=0;i<n;i++){
        Gear &it=s.stock[i];
        it={};it.id=i*11;it.icon=i+1;it.count=3;
        std::snprintf(it.name,sizeof it.name,"stack %u",i);
    }
    g.loot={};push(Page::store,LOOT);
    packets=errors=assignments=asks=0;
    press(X);assert(l.cursor==0&&!l.first&&!packets);
}
int main(){
    for(unsigned n=0;n<=MAX_GEAR;++n){
        open_list(n);
        const unsigned rows=n?n+2:1;
        for(unsigned i=0;i<rows;i++){
            assert(l.cursor==i&&l.first<=i&&i<l.first+6);
            assert(l.first==(i<6?0:i-5));
            if(i>0){
                press(A);assert(packets==i&&op==LOOT_ITEM&&!amount);
                assert(arg==(i==n+1?none:(i-1)*11));
                assert(s.stock_count==n&&s.stock[0].count==3);
                // Repeat while waiting must not duplicate the packet. Simulate a
                // refusal before navigating the same, unchanged stock again.
                press(A);assert(packets==i);
                ++s.refusal_seq;press();
            }
            press(0,1);
        }
        assert(!l.cursor&&!l.first);
        press(0,-1);assert(l.cursor==rows-1&&l.first==(rows>6?rows-6:0));
        press(0,1);press(X);assert(packets==(n?rows:0));
        press(A);assert(op==CLOSE_COUNTER&&l.page==Page::play);
    }
    open_list(10);press(PAD_RT);assert(l.cursor==6&&l.first==1);
    press(PAD_LT);assert(!l.cursor&&!l.first);
    press(A,1);assert(l.cursor==1&&!packets);
    press(A|X);assert(!packets);
    press(Y);press(PAD_BLACK);assert(!assignments&&!asks);
    master=true;press(Y);press(PAD_BLACK);
    assert(assignments==1&&!assigned&&asks==1&&!packets);
    press(0,-1);press(Y);press(0,-1);press(Y);assert(assignments==1);
    master=false;press(B);assert(op==CLOSE_COUNTER&&l.page==Page::play);
    open_list(2);press(start);assert(op==CLOSE_COUNTER&&l.page==Page::play);
    open_list(0);press(X);assert(!packets);
    s.stock_count=2;++s.stock_seq;press(X);assert(!packets&&!l.cursor);
    open_list(4);press(0,1);press(0,1);
    // A reorder keeps the original stack in focus. A coincident button
    // cannot send any action, including the Take All shortcut.
    auto held=s.stock[1];s.stock[1]=s.stock[3];s.stock[3]=held;
    ++s.stock_seq;press(X);assert(l.cursor==4&&!packets);
    press(A);assert(arg==11&&packets==1);
    --s.stock_count;++s.stock_seq;press(A);
    assert(!l.cursor&&packets==1&&l.page==Page::store);
    press(0,-1);assert(l.cursor==4);++s.stock_seq;press(A);
    assert(!l.cursor&&packets==1);
    press(0,1);s.stock[0].desc[0]='Z';++s.stock_seq;press(A);
    assert(!l.cursor&&packets==1);
    press(0,1);++s.store_seq;press(A);assert(!l.cursor&&packets==1);
    press(0,1);++s.store_id;press(X);assert(!l.cursor&&packets==1);
    open_list(3);press(0,1);ok=false;press(A);
    assert(errors==1&&packets==1&&s.stock_count==3);
    ok=true;press(A);assert(packets==2&&!arg);
    s.stock[0]=s.stock[1];s.stock[1]=s.stock[2];--s.stock_count;++s.stock_seq;
    press(A);assert(l.cursor==1&&packets==2);
    press(A);assert(packets==3&&arg==11);
    s.stock[0]=s.stock[1];s.stock[0].icon++;--s.stock_count;++s.stock_seq;
    press(A);assert(!l.cursor&&packets==3);
    s.stock[0].id=none;++s.stock_seq;press();press(0,1);press(A);assert(packets==3);
    // Shop and vault selections keep their original zero-based indexing.
    s.stock[0].id=9;s.stock[0].limit=16;s.stock[0].count=3;
    s.store_kind=SHOP;push(Page::store,SHOP);press(A);press(A);
    assert(l.page==Page::quantity&&g.operation==BUY_ITEM&&g.item_ref==0);
    press(A);assert(op==BUY_ITEM&&arg==0&&amount==1);
    unsigned sent=packets;
    press(A);assert(packets==sent&&l.page==Page::store);
    ++s.inventory_seq;press();
    s.store_kind=VAULT;++s.store_seq;push(Page::store,VAULT);press(0,1);press(A);press(256);press(A);
    assert(l.page==Page::quantity&&g.operation==WITHDRAW_ITEM);
    press(A);assert(op==WITHDRAW_ITEM&&arg==9&&amount==1);
    ++s.stock_seq;press();
    s.store_kind=SHOP;++s.store_seq;s.coin=15;s.stock[0].price=5;
    push(Page::store,SHOP);press(A);press(A);press(PAD_RT);assert(g.quantity==16);
    sent=packets;s.stock[0].price=6;press(A);assert(packets==sent);
    s.store_kind=VAULT;++s.store_seq;push(Page::store,VAULT);press(A);
    press(A);press(PAD_RT);assert(g.quantity==15);
    s.coin=3;press(A);assert(packets==sent);
    puts("Loot controls OK: 0..256 stacks, sentinels, scroll, master, stale input, recycled stock, shop and vault.");
}
'''

def run():
    source = (SRC / 'counter.inc').read_text()
    cycle = next(line for line in (SRC / 'field.cpp').read_text().splitlines()
                 if line.startswith('unsigned cycle('))
    controller = source.split('void counter_draw(')[0]
    compiler = Path('C:/msys64/mingw64/bin/g++.exe')
    env = dict(os.environ, PATH=str(compiler.parent) + os.pathsep + os.environ['PATH'])
    with TemporaryDirectory(dir=HERE) as directory:
        cpp = Path(directory) / 'test.cpp'
        exe = cpp.with_suffix('.exe')
        cpp.write_text(SETUP.replace('void select(', cycle + '\nvoid select(')
                       + controller + TESTS)
        subprocess.run([compiler, '-std=c++17', '-O2', '-Wall', '-I', SRC,
                        cpp, '-o', exe], check=True, env=env)
        subprocess.run([exe], check=True, env=env)

if __name__ == '__main__':
    run()
