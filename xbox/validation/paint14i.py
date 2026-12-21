"""Run the shipping CPU routines against the Xbox actor files."""
from pathlib import Path
import os,subprocess,tempfile,sys
here=Path(__file__).resolve().parent
x=here.parent
src=x/'src'
compiler=Path('C:/msys64/mingw64/bin/g++.exe')
env=dict(os.environ,PATH=str(compiler.parent)+os.pathsep+os.environ['PATH'])
program=r"""
#include <cassert>
#include <cmath>
#include <cstring>
#include <cstdio>
#include "actors.h"
#include "media.h"
#include "eqoa_skin.h"
#include "paint.inc"
#include "cape_fit.inc"
#include "wardrobe.hpp"
__REPLACE_FABRIC__
int main(){
    FILE *idx=fopen("actors.idx","rb"), *ani=fopen("actors.ani","rb"), *geo=fopen("actors.geo","rb"), *tex=fopen("actors.tex","rb");
    assert(idx&&ani&&geo&&tex);
    assert((style_rgb(0x4e808080,0x0100ff80)&0xffff0000)==0x4eff0000);
    assert(style_rgb(0x4e347aad,0x02008080)==0x4e347aad);
    struct {Mesh m;PackedVertex vert[6];} model{{6,9,1,0},{}};
    for(unsigned i=0;i<6;i++)model.vert[i].uv[0]=i<3?.85f:.35f;
    Surface s{};s.indices=9;s.uv[0]=s.uv[3]=1;s.uv[4]=.25f;
    BodyStyle style{};style.count=2;
    style.part[0]={4,0x0100ff80,2,1,0,11,{{0,0,102,255}}};
    style.part[1]={4,0x02008080,2,0,1,11,{}};
    int split;unsigned mask=select_parts(&style,2,&split);
    const uint16_t tris[]={0,1,2,3,4,5,2,0,1};
    assert(mask==3&&split&&split_parts(&style,mask,&model.m,&s,tris)==2);
    assert(style_keys[0]==3&&style_keys[1]==2&&style_counts[3]==6&&style_counts[2]==3);
    assert(!memcmp(style_indices,tris,6)&&!memcmp(style_indices+3,tris+6,6)&&!memcmp(style_indices+6,tris+3,6));
    for(auto &layer:wardrobe::fabrics){
        Surface changed{};BodyStyle look{};
        look.count=1;look.part[0]={1,layer.id,3,0,0,0,{}};
        style_surface(&look,1,&changed);
        assert(changed.texture==layer.id&&changed.bytes==layer.size&&changed.offset==layer.at);
    }
    ActorInfo a;int fitted=0,layers=0;long long total=0;
    fseek(idx,16,SEEK_SET);
    while(fread(&a,sizeof a,1,idx)){
        if(!a.bytes)continue;
        Mesh m;fseek(geo,a.offset,SEEK_SET);
        assert(fread(&m,sizeof m,1,geo));
        fseek(geo,m.vertices*mesh_stride(&m),SEEK_CUR);
        for(unsigned j=0;j<m.passes;j++){
            Surface t;assert(fread(&t,sizeof t,1,geo));
            auto bits=cloth_bits(t.texture,t.bytes-1024);if(!bits)continue;
            unsigned src[5696],pixels[21760];assert(t.bytes<=sizeof src);
            fseek(tex,t.offset,SEEK_SET);assert(fread(src,t.bytes,1,tex));
            paint_mixed(pixels,src,t.bytes-1024,bits,{0xff0000ff,0x00ff00ff,1});
            for(unsigned i=0;i<t.bytes-1024;i++){
                auto px=src[reinterpret_cast<unsigned char*>(src+256)[i]];
                assert(pixels[i]==(px&(((bits[i/8]>>(i%8))&1)?0xffff0000:0xff00ff00)));
            }
            total+=t.bytes-1024;layers++;
        }
        for(auto &rig:cape_fit::fit_table)if(rig.model==a.id){
            EqoaSkinNode nodes[43]={};
            fseek(ani,a.anim,SEEK_SET);unsigned n;assert(fread(&n,4,1,ani)&&n==rig.bones);
            for(unsigned b=0;b<n;b++){
                fseek(ani,a.anim+432+66*52+52*b+8,SEEK_SET);
                assert(fread(nodes[b].bind.value,32,1,ani));
            }
            assert(!cape_fit::fit(a.id,0,nodes,n,0)&&!cape_fit::fit(a.id,1,nodes,n-1,0));
            for(unsigned i=1;i<=5;i++){
                auto c=cape_fit::fit(a.id,i,nodes,n,0xff0000ff);assert(c);
                auto src=reinterpret_cast<const Mesh*>(cape_fit::cuts[i-1].mesh);
                for(unsigned v=0;v<c->vertices;v++){
                    auto p=packed_at(c,v);auto b=reinterpret_cast<const unsigned char*>(p+1);
                    for(float x:p->p)assert(std::isfinite(x)&&fabsf(x)<5000);
                    for(int j=0;j<4;j++)assert(b[j]<n);
                }
                for(unsigned t=0;t<c->indices;t++)assert(mesh_indices(c)[t]<c->vertices);
                for(unsigned t=0;t<c->passes;t++){
                    auto &pass=surfaces(c)[t];auto old=surfaces(src)[t].rgba;
                    assert(pass.lod==255||!pass.lod);
                    assert(pass.first+pass.indices<=c->indices);
                    assert(pass.rgba[0]==old[0]&&!pass.rgba[1]&&!pass.rgba[2]&&pass.rgba[3]==old[3]);
                }
                fitted++;
            }
        }
    }
    printf("%d fits %d mixed layers %lld pixels incl mips, UV, palette, alpha\n",fitted,layers,total);
    assert(fitted==590&&layers==21);
}
"""
actor=(src/'actors.cpp').read_text()
program=program.replace('__REPLACE_FABRIC__',actor[actor.index('void replace(CostumeLayer'):actor.index('void dress(')]+actor[actor.index('extern "C" int actor_texture_swap'):actor.index('extern "C" const FabricTrim')])
with tempfile.TemporaryDirectory() as td:
    d=Path(td);(d/'test.cpp').write_text(program)
    paths=[src,x/'content',x/'input',x.parent/'include',x.parent/'reverse_engineering/native_prototype/zone_walk_link']
    subprocess.run([compiler,'-std=c++17','-O2',*['-I'+str(i) for i in paths],d/'test.cpp','-o',d/'test.exe'],check=True,env=env)
    subprocess.run([d/'test.exe'],cwd=x/'dist/playtests/Build-05/EQOA/data',check=True,env=env)
