"""Exercise the production dialog renderer with the title's actual fonts and UI sheets."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
XBOX = HERE.parent

HARNESS = r'''
#include <cassert>
#include <cstdio>
#include <cstring>
#include "interface.hpp"
using namespace ui;
FILE *data;
extern "C" int media_fetch(const char *path,unsigned off,void *dst,unsigned size){
    assert(strcmp(path,"data\\ui.pix")==0);
    assert(!fseek(data,off,SEEK_SET));
    return fread(dst,1,size,data)==size;
}
struct {char text[2048],choices[12][128];unsigned choice_count,dialog_id;} s{};
struct {unsigned tick,rowskip;} g{};
struct {unsigned cursor,which,first;} l{};
enum {A=1,B=2,PAD_RT=4,PAD_LT=8,DOWN=16,UP=32,ANSWER=64};
unsigned buttons,last,popped;
void sound_ui(unsigned cue){assert(cue==9||cue==11);}
bool allow=true;
bool hit(unsigned mask){return buttons&mask;}
int vertical(){return hit(DOWN)-hit(UP);}
int command(unsigned type,unsigned id,unsigned n){
    assert(type==ANSWER&&id==s.dialog_id);last=n;return allow;
}
void pop(){++popped;}
#include "font.inc"
#include "dialog_display.inc"
void key(unsigned n){buttons=n;dialog_display::keys();}
constexpr unsigned size=640*480,guard=640;
unsigned pixels[size+2*guard];
Canvas c{pixels+guard,640};
void render(){
    for(auto &p:pixels)p=0xDEADBEEF;
    for(unsigned i=0;i<size;i++)c.pixels[i]=0;
    dialog_display::draw(c);g.tick+=34;
    for(unsigned i=0;i<guard;i++)
        assert(pixels[i]==0xDEADBEEF&&pixels[guard+size+i]==0xDEADBEEF);
    for(int i=0;i<16*640;i++)
        assert(!c.pixels[i]&&!c.pixels[size-1-i]);
}
void init(unsigned count){
    s={};l={};g={};last=999;popped=0;
    s.dialog_id=17;s.choice_count=count;
    strcpy(s.text,"Would you like your spirit bound to this location?");
    for(unsigned i=0;i<count;i++)sprintf(s.choices[i],"Reply %u",i);
}
int main(int argc,char **argv){
    using namespace dialog_display;
    assert(argc==2);data=fopen(argv[1],"rb");assert(data);
    init(1);strcpy(s.choices[0],"Yes, bind me here, please.");
    assert(Choices().count==2);
    for(int i=0;i<7;i++)render();
    assert(c.pixels[160*640+320]==0xbf000000);
    assert(c.pixels[156*640+320]==0 && c.pixels[276*640+320]==0);
    assert(c.pixels[210*640+79]==0 && c.pixels[210*640+560]==0);
    FILE *output=fopen("response.bgra","wb");
    assert(output&&fwrite(c.pixels,4,size,output)==size);fclose(output);
    key(UP);assert(l.cursor==0);key(DOWN);key(DOWN);assert(l.cursor==1);
    key(A);assert(popped==1&&last==255);
    init(2);strcpy(s.choices[1],"EXIT ");assert(Choices().count==2);
    key(DOWN);key(A);assert(last==1&&popped==1);
    init(0);render();key(A);assert(last==0&&popped==1);
    init(0);key(B);assert(last==255&&popped==1);
    for(unsigned count=1;count<=12;++count){
        for(unsigned i=0;i<count;++i){
            init(count);
            while(i>=l.first+3){
                for(int n=0;n<3;n++)key(DOWN);
                key(A);assert(!popped&&last==999);
            }
            for(unsigned j=0;j<i%3;j++)key(DOWN);
            render();key(A);assert(popped==1&&last==i);
        }
    }
    init(12);l.first=3;l.cursor=4;key(A);assert(!popped&&!l.first&&!l.cursor);
    allow=false;key(B);assert(!popped&&last==255);allow=true;
    memset(s.text,'W',sizeof s.text-1);
    for(auto &a:s.choices)memset(a,'W',sizeof a-1);
    l.first=3;l.cursor=2;
    for(int i=0;i<30;i++){key(PAD_RT);render();}
    assert(g.rowskip>5);
    for(int i=0;i<30;i++){key(PAD_LT);render();}
    assert(!g.rowskip);
    memset(s.text,'\n',sizeof s.text-1);
    l.cursor=l.first=g.rowskip=~0u;render();
    assert(l.cursor==0&&l.first==0&&g.rowskip<2048);
    fclose(data);
    puts("Dialog bounds, 78 server reply indexes, Exit, Done, Back, paging and scroll passed");
}
'''


def check(out=None):
    compiler=Path(shutil.which("g++") or "C:/msys64/mingw64/bin/g++.exe")
    src=XBOX/"src"
    with TemporaryDirectory() as tmp:
        work=Path(tmp)
        (work/"check.cpp").write_text(HARNESS)
        font=(src/"field_hud.inc").read_text().split("// The texture covers")[0]
        (work/"font.inc").write_text(font+"}\n")
        env=dict(os.environ, PATH=str(compiler.parent)+os.pathsep+os.environ["PATH"])
        subprocess.run([compiler,"-std=c++17","-O2","-Wall","-Wno-misleading-indentation",
                        "-I",src,"-I",XBOX/"content","-I",XBOX.parent/"reverse_engineering/native_prototype/main_menu/assets",
                        "check.cpp","-o","check.exe"],cwd=work,env=env,check=True)
        subprocess.run([work/"check.exe",XBOX/"dist/playtests/Build-05/EQOA/data/ui.pix"],
                       cwd=work,env=env,check=True)
        if out:
            from PIL import Image
            Image.frombytes("RGBA",(640,480),(work/"response.bgra").read_bytes(),"raw","BGRA").save(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path)
    check(parser.parse_args().out)
