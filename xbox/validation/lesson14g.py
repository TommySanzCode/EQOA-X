"""Check the scroll lesson from the same clean seed used by the starter audit."""
from check_walking import HERE, XBOX, ENV, TOOLS
from pathlib import Path
import tempfile, subprocess, json, sqlite3
src=HERE/'runs/boot-focus/fix14g/records/reviewed'
db=XBOX/'dist/playtests/Build-13b/Frontiers-Host/initial.db'
if not db.exists():db=XBOX/'dist/playtests/Build-05/Frontiers-Host/initial.db'
with sqlite3.connect(db.resolve().as_uri()+'?mode=ro&immutable=1',uri=True) as c:
    lesson=next(option['says'] for row in c.execute("select choices from queststeps where questid=100559 and choices!=''") for option in json.loads(row[0])['options'] if '[Select]' in option['says'])
assert lesson.count('[X]')==2
dialog=(src/'dialog_display.inc').read_text()
hud=(src/'field_hud.inc').read_text()
cpp=r"""
#include <cassert>
#include <cstdio>
#include <cstring>
#include "session.h"
#include "interface.hpp"
using namespace ui;
"""+hud[:hud.index('struct Scroll {')]+hud[hud.index('int length(const char'):hud.index('// The texture covers')]+'}\nusing field_display::top;\n'
cpp+=dialog[dialog.index('struct Paragraph {'):dialog.index('// VIUIWindow type 1.')]
cpp+='const char *lesson='+json.dumps(lesson)+';\n'
cpp+=r"""
int main(){
    assert(Paragraph::scroll_lesson(lesson));
    assert(!Paragraph::scroll_lesson("Leave an [X] here"));
    for(int width:{360,460}){
        unsigned pixels[480][640]={};
        Canvas canvas{pixels[0],640};
        Paragraph body{lesson,width,false,true};
        int start=0,use=0,line=0;
        char buffer[160];
        for(auto p=lesson;*p;line++){
            auto prev=p;
            body.next(p,width,false,buffer);assert(p>prev);
            int size=0;
            for(char *ch=buffer;*ch;ch++){
                if(*ch==1)++start;
                if(*ch==2)++use;
                if(*ch==1||*ch==2){assert(size+PAD_ICON_SIZE<=width);size+=PAD_ICON_SIZE+1;}
                else size+=glyphs[(unsigned char)*ch].w+1;
            }
        }
        assert(start==1&&use==2&&line==body.lines());
        body.paint(canvas,80,56,0xffffffff,0,line);
        unsigned inked=0;
        for(int y=0;y<480;y++)for(int x=0;x<640;x++)if(pixels[y][x]){
            ++inked;assert(x>=80&&x<80+width);
        }
        assert(inked>200);
        printf("PASS 100559, width %d, %d lines, one Start and two A icons\n",width,line);
    }
}
"""
with tempfile.TemporaryDirectory(dir=HERE/'runs') as tmp:
    file=Path(tmp)/'lesson.cpp'
    file.write_text('#include <initializer_list>\n'+cpp)
    exe=file.with_suffix('.exe')
    includes=[src,XBOX/'input',XBOX/'content',XBOX.parent/'include',XBOX.parent/'reverse_engineering/native_prototype/main_menu/assets',XBOX.parent/'reverse_engineering/native_prototype/zone_walk_link']
    subprocess.run([TOOLS/'g++.exe','-std=c++17','-O2',*['-I'+str(p) for p in includes],file,'-o',exe],check=True,env=ENV)
    subprocess.run([exe],check=True,env=ENV)
