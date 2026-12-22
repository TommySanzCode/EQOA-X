"""Exercise the actual Xbox appearance code on a local converted DATA folder."""
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile

x=Path(__file__).resolve().parents[1]
src=x/'src'
compiler=Path('C:/msys64/mingw64/bin/g++.exe')
env=dict(os.environ,PATH=str(compiler.parent)+os.pathsep+os.environ['PATH'])
data=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else x/'dist/iso-builds/0.14.10-offline/EQOA/data'
inputs=(x/'server/local/eqoa-server/internal/entity/skinshades.go').read_text()
skin=[]
for body,entries in re.findall(r'\{(0x\w+), \[\]uint8\{([^}]+)\}',inputs):
    mask=sum(1<<int(v) for v in entries.split(','))
    skin.append('{%s,%s}'%(body,mask))
assert len(skin)==20
shades=['0']
for h,s,l in re.findall(r'Shade\((\d+), (\d+), (\d+)\)',inputs):
    shades.append(hex(0x03000000|(int(h)*256//360)<<16|((int(s)*255+50)//100)<<8|(int(l)*255+50)//100))
assert len(shades)==12
program=r"""
#include <cassert>
#include <cmath>
#include <cstring>
#include <cstdio>
#include "actors.h"
#include "media.h"
#include "paint.inc"
#include "wardrobe.hpp"
__REPLACE_FABRIC__
FILE *tex;
extern "C" int media_texture(unsigned kind,const Surface *s,void *target,unsigned n){
    return kind==MEDIA_ACTOR && s->bytes<=n && !fseek(tex,s->offset,SEEK_SET) && fread(target,1,s->bytes,tex)==s->bytes;
}
static const unsigned bodies[20][2]={__BODIES__};
static const unsigned shades[]={__SHADES__};
unsigned pixels[21761],raw[22784/4];
unsigned looks=0;
void check_cheeks(Surface s,unsigned body){
    assert(media_texture(MEDIA_ACTOR,&s,raw,sizeof raw));
    const auto *face=cheek_for(s.texture);
    assert(face&&face->w<=16&&face->h<=8&&face->x+face->w<=64&&face->y+face->h<=64);
    assert(face->paired==(body/2==0||body/2==8));
    // The full face and each half atlas have different eye and nose positions.
    if(face->paired)assert(face->x>=16&&face->x+face->w<=28&&face->y>=27&&face->y+face->h<=37);
    else if(body<6)assert(face->x>=30&&face->x+face->w<=49&&face->y>=28&&face->y+face->h<=38);
    else assert(face->x>=38&&face->x+face->w<=53&&face->y>=((body==7||body==9)?27:32)&&face->y+face->h<=40);
    for(auto shade:shades){
        BodyStyle style{};
        style.count=2;
        style.part[0]={1,0x04000000,2,0,0,0,{}};
        style.part[1]={1,shade,2,0,1,0,{}};
        auto off=style_surface(&style,3,&s);
        assert(!off.cloth&&off.first==shade);
        unsigned baseline[6400/4];
        if(shade)original_upload(baseline,raw,&s,off);
        else memcpy(baseline,raw,s.bytes);
        unsigned prior=0;
        for(unsigned pattern=1;pattern<=2;pattern++){
            style.part[0].value=0x04000000|(pattern<<16);
            auto ink=style_surface(&style,3,&s);
            assert(ink.cloth==2&&ink.second==shade);
            pixels[s.bytes-1024]=0xabcd;
            original_upload(pixels,raw,&s,ink);
            assert(pixels[s.bytes-1024]==0xabcd);
            unsigned at=0,hash=0;
            for(unsigned block=1;block<=4;block*=2){
                unsigned width=64/block,changed=0;
                for(unsigned y=0;y<width;y++)for(unsigned x=0;x<width;x++){
                    unsigned i=at+curve_index(x)+2*curve_index(y);
                    unsigned color=baseline[((unsigned char*)(raw+256))[i]];
                    if(pixels[i]==color)continue;
                    assert((pixels[i]>>24)==(color>>24));
                    unsigned u=(face->paired&&x>=width/2?width-1-x:x)*block;
                    assert(u+block>face->x&&u<unsigned(face->x+face->w));
                    assert(y*block+block>face->y&&y*block<unsigned(face->y+face->h));
                    changed++;
                    hash=hash*33u+pixels[i];
                }
                assert(changed>=(block==1?24:3));
                at+=width*width;
            }
            assert(hash!=prior);prior=hash;looks++;
        }
    }
}
int main(){
    FILE *idx=fopen("actors.idx","rb"),*geo=fopen("actors.geo","rb"),*ani=fopen("actors.ani","rb");
    tex=fopen("actors.tex","rb");assert(idx&&geo&&ani&&tex);
    const unsigned shade=0x03136b3b;
    BodyStyle style{};style.count=1;
    style.part[0]={1,shade,2,0,0,0,{}};
    unsigned seen=0,shaded=0,clothes=0,marks=0;
    ActorInfo a;fseek(idx,16,SEEK_SET);
    while(fread(&a,sizeof a,1,idx)){
        unsigned index=0;
        while(index<20&&bodies[index][0]!=a.id)index++;
        if(index==20)continue;
        seen++;
        int slot[2];
        fseek(ani,a.anim+40+7*8,SEEK_SET);
        assert(fread(slot,sizeof slot,1,ani)&&slot[0]>=0&&slot[0]<32&&slot[1]==0);
        style.part[0].entries=bodies[index][1];
        Mesh m;fseek(geo,a.offset,SEEK_SET);assert(fread(&m,sizeof m,1,geo));
        fseek(geo,m.vertices*mesh_stride(&m),SEEK_CUR);
        unsigned painted=0,faces=0;
        for(unsigned i=0;i<m.passes;i++){
            Surface s;assert(fread(&s,sizeof s,1,geo));
            if(s.lod!=0&&s.lod!=255)continue;
            int split=0;
            unsigned bits=select_parts(&style,s.material,&split);
            if(!bits)continue;
            auto old=s;
            if(index/2!=6){
                if(s.material==slot[0]&&!s.layer){
                    if(!faces++){
                        check_cheeks(s,index);
                        for(auto id:wardrobe::face[a.race][a.sex]){
                            auto alt=s;
                            assert(actor_texture_swap(&alt,id));
                            check_cheeks(alt,index);
                        }
                    }
                }else{
                    BodyStyle other=style;other.part[0].value=0x04010000;
                    auto skip=style_surface(&other,bits,&s);
                    assert(!skip.cloth&&!skip.first&&!memcmp(&old,&s,sizeof s));
                }
            }
            auto ink=style_surface(&style,bits,&s);
            if(s.layer){
                assert(!ink.first&&!memcmp(&old,&s,sizeof s));clothes++;
                if(index==12&&s.texture==BARE_CHEST){
                    BodyStyle chest=style;
                    chest.part[0].value=0x04000000;
                    auto remove=style_surface(&chest,bits,&s);
                    assert(remove.cloth==2&&media_texture(MEDIA_ACTOR,&s,raw,sizeof raw));
                    original_upload(pixels,raw,&s,remove);
                    for(unsigned p=0;p<128*128;p++)marks+=((pixels[p]>>24)==0);
                    assert(marks>0&&marks<128*128);
                }
                continue;
            }
            painted|=1u<<s.material;
            assert(ink.first==shade&&s.rgba[0]==255&&s.rgba[1]==255&&s.rgba[2]==255);
            assert(media_texture(MEDIA_ACTOR,&s,raw,sizeof raw));
            original_upload(pixels,raw,&s,ink);
            assert(memcmp(pixels,raw,1024));
            assert(!memcmp(pixels+256,raw+256,s.bytes-1024));
            for(int k=0;k<256;k++)assert(!((raw[k]^pixels[k])&0xff000000));
            shaded++;
        }
        assert(painted==bodies[index][1]);
        assert(faces||index/2==6);
    }
    assert(seen==20&&shaded>=90&&clothes&&marks);
    int changed=0;
    for(unsigned sex=0;sex<2;sex++)for(auto face:wardrobe::face[6][sex]){
        Surface s{};assert(actor_texture_swap(&s,face)&&media_texture(MEDIA_ACTOR,&s,raw,sizeof raw));
        for(unsigned p=0;p<3;p++){
            BodyStyle ink{};ink.count=1;ink.part[0]={1,0x04000000u+(p<<16),2,0,0,6,{}};
            auto dye=style_surface(&ink,1,&s);
            if(own_woad(face)==p){assert(!dye.cloth);continue;}
            assert(dye.cloth==2);
            pixels[s.bytes-1024]=0x133721;
            original_upload(pixels,raw,&s,dye);
            assert(pixels[s.bytes-1024]==0x133721);
            unsigned at=0;
            for(unsigned w=64;w>=16;w/=2){
                int diff=0;
                for(unsigned i=0;i<w*w;i++){
                    unsigned color=raw[((unsigned char*)(raw+256))[at+i]];
                    assert((pixels[at+i]>>24)==(color>>24));
                    if(pixels[at+i]!=color)diff++;
                }
                assert(diff>4&&diff<int(w*w/2));
                at+=w*w;
            }
            changed++;
        }
    }
    assert(changed==16);
    assert(looks==18*5*12*2);
    printf("PASS %u cheek variations on 18 bodies, each base face plus four swaps, 12 shades, 2 designs, 3 mips\n",looks);
    printf("PASS %u bodies, %u skin passes, %u clothing passes, %d face changes incl mips, chest off\n",
           seen,shaded,clothes,changed);
}
"""
actor=(src/'actors.cpp').read_text()
program=program.replace('__BODIES__',','.join(skin)).replace('__SHADES__',','.join(shades)).replace('__REPLACE_FABRIC__',
    actor[actor.index('void replace(CostumeLayer'):actor.index('void dress(')]+
    actor[actor.index('extern "C" int actor_texture_swap'):actor.index('extern "C" const FabricTrim')])
with tempfile.TemporaryDirectory() as td:
    d=Path(td);(d/'test.cpp').write_text(program)
    paths=[src,x/'content',x/'input',x.parent/'include',x.parent/'reverse_engineering/native_prototype/zone_walk_link']
    subprocess.run([compiler,'-std=c++17','-O2',*['-I'+str(i) for i in paths],d/'test.cpp','-o',d/'test.exe'],check=True,env=env)
    subprocess.run([d/'test.exe'],cwd=data,check=True,env=env)
