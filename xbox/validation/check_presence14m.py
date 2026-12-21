"""Compare crowd interpolation, nameplate commands and sight tests with the 14l snapshot."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'src'
BASE = HERE / 'runs/boot-focus/fix14l/records/reviewed'


def version(path, namespace):
    code = (path / 'region.cpp').read_text()
    sight = code[code.index('int media_name_hidden('):].split('\n}', 1)[0] + '\n}'
    sight = sight.replace('segment.box(', '(++boxes,segment).box(')
    presence = (path / 'presence.inc').read_text()
    presence = presence.replace('if(a.id!=q.id', '++probes;if(a.id!=q.id')
    return ('namespace ' + namespace + ' {\nunsigned boxes,probes,queries;\n'
            + sight.replace('near_depth){', 'near_depth){++queries;') + '\n' + presence + '\n}\n')


STUBS = r'''
#include "session.h"
#include "sight.hpp"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <string>
Link s;
struct {unsigned tick,target;} g;
struct {float camera_origin[3],near_value;} view={{13046.39f,54.125f,4300.55f},.125f};
constexpr unsigned green=0xff00ff00;
struct Canvas {
    std::string log;
    int width(const char *name){return 6*strlen(name);}
    void text(int x,int y,const char *t,unsigned c){
        char msg[160];snprintf(msg,sizeof msg,"%d %d %x [%s]\n",x,y,c,t);log+=msg;
    }
    void center(int y,const char *t,unsigned c,int x){text(x,y,t,c);}
};
bool project(const float *p,float &x,float &y){
    auto d=sight::sub(sight::point(p),sight::point(view.camera_origin));
    if(d.z<view.near_value)return false;
    x=d.x/d.z;y=d.y/d.z;return true;
}
int actor_slot(unsigned id,int,float *m){
    if(id%3)return 0;
    for(unsigned j=0;j<s.entity_count;j++)if(s.entities[j].id==id){
        memset(m,0,16*sizeof(float));m[5]=1;memcpy(m+12,s.entities[j].pos,12);m[13]+=1.2f;return 2;
    }
    return 0;
}
struct Bounds {float lo[3],hi[3];};
struct Object {Bounds bounds;float sine,cosine;};
struct Wall {Mesh mesh;PackedVertex v[4];Surface surface;uint16_t ix[6];} wall;
struct Blocker {
    const Place *place;const Object *object;bool missing;
    const Mesh *cached()const{return missing?nullptr:&wall.mesh;}
} blockers[768];
Object objects[768];Place places[768];
unsigned blocker_count=768;
sight::Point forward={0,0,1};
'''

TEST = r'''
unsigned rng=2387;
float sample(float range){rng=rng*1664525u+1013904223u;return range*((rng>>8)/8388608.f-1.f);}
void scene(){
    wall.mesh={4,6,1,0};wall.surface.indices=6;
    unsigned short ix[]={0,1,2,0,2,3};memcpy(wall.ix,ix,sizeof ix);
    for(int i=0;i<4;i++){
        wall.v[i].p[0]=i>=2?1:-1;wall.v[i].p[1]=i==1||i==2?2:-2;
    }
    for(unsigned i=0;i<768;i++){
        auto &p=places[i];auto &o=objects[i];blockers[i]={&p,&o,i%7==0};p.scale=1;o.cosine=1;
        for(int k=0;k<3;k++){
            float width=k==2?.001f:k+1.f;
            p.pos[k]=view.camera_origin[k]+(k==2?34:0)+sample(k==1?5:32);
            o.bounds.lo[k]=p.pos[k]-width;o.bounds.hi[k]=p.pos[k]+width;
        }
    }
}
int main(){
    unsigned hidden=0,visible=0;
    for(unsigned i=0;i<4096;i++){
        if(i%128==0)scene();
        float p[3],head[3];
        for(int k=0;k<3;k++){
            p[k]=view.camera_origin[k]+sample(k==1?3:18);
            head[k]=p[k]+(k==1?2.f:0.f);
        }
        int a=before::media_name_hidden(view.camera_origin,head,p,view.near_value);
        int b=after::media_name_hidden(view.camera_origin,head,p,view.near_value);
        assert(a==b);if(a)++hidden;else ++visible;
    }
    assert(hidden&&visible);
    printf("Sight comparisons: %u hidden, %u visible\n",hidden,visible);
    // Reversed x endpoints look disjoint to a naive span check, but the
    // original exact slab swap still finds this wall at both heights.
    blocker_count=1;
    places[0].pos[0]=places[0].pos[1]=0;places[0].pos[2]=3;
    objects[0].bounds={{1,-2,2.99f},{-1,2,3.01f}};
    blockers[0].missing=false;
    const float eye[]={0,0,0},head[]={.2f,1,6},foot[]={.2f,-1,6};
    assert(before::media_name_hidden(eye,head,foot,.1f)==1);
    assert(after::media_name_hidden(eye,head,foot,.1f)==1);
    blocker_count=768;
    before::queries=after::queries=before::boxes=after::boxes=0;
    Entity raw[MAX_ENTITIES]={},result[MAX_ENTITIES];
    static_assert(sizeof(before::motion)==sizeof(after::motion));
    unsigned labels=0;
    g.tick=~0u-8000;
    for(unsigned frame=0;frame<512;frame++){
        if(frame%32==0)scene();
        if(!(frame%2)){
            ++s.entity_seq;
            s.entity_count=frame%126?MAX_ENTITIES:0;
            s.label_count=MAX_ENTITIES;s.members=2;s.extras=(frame&4)?2048:0;
            for(unsigned j=0;j<MAX_ENTITIES;j++){
                auto &e=raw[j];unsigned k=(j+frame/2)%MAX_ENTITIES;
                e.id=(k==17||k==20?16:k)+1;e.model=k==20?2:k==7?0:1;
                e.role=k%3;e.name_style=k%2;
                snprintf(e.name,sizeof e.name,"Player%02u",k);
                s.labels[j].id=e.id;s.labels[j].mark=k%3;
                snprintf(s.labels[j].surname,40,"Last%u",k);
                e.pos[0]=view.camera_origin[0]+(int(k%8)-4)*((frame&8)?1.35f:.24f);
                e.pos[1]=view.camera_origin[1]+(int(k/8)-3)*((frame&16)?1.4f:.16f);
                e.pos[2]=view.camera_origin[2]+(k==28?28.f:10.f)+((frame&32)?sample(3):0);
                e.pitch=k%4?0:sample(.2f);e.heading=k%5?0:sample(3.14f);
            }
            s.player.who.id=1;g.target=(frame/2)%48+1;s.group[0].id=6;s.group[1].id=12;
        }
        g.tick+=frame%86?47:470;
        memcpy(s.entities,raw,sizeof raw);before::smooth_actors();memcpy(result,s.entities,sizeof raw);
        Canvas a,b;before::names(a);
        memcpy(s.entities,raw,sizeof raw);after::smooth_actors();after::names(b);
        assert(!memcmp(result,s.entities,sizeof raw));
        assert(!memcmp(&before::motion,&after::motion,sizeof(before::motion)));
        assert(a.log==b.log);
        for(char c:a.log)labels+=c=='\n';
    }
    assert(labels&&after::boxes<before::boxes&&after::queries<before::queries&&after::probes<before::probes);
    printf("512 synthetic frames, %u identical label commands; previous pose probes %u -> %u; "
           "visibility queries %u -> %u; slab tests %u -> %u\n",labels,before::probes,after::probes,
           before::queries,after::queries,before::boxes,after::boxes);
}
'''

if __name__ == '__main__':
    compiler = Path(shutil.which('g++') or 'C:/msys64/mingw64/bin/g++.exe')
    env = dict(os.environ, PATH=str(compiler.parent) + os.pathsep + os.environ['PATH'])
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / 'presence.cpp'
        file.write_text(STUBS + version(BASE, 'before') + version(SRC, 'after') + TEST)
        exe = file.with_suffix('.exe')
        subprocess.run([compiler, '-std=gnu++17', '-O2', '-ffp-contract=off', '-I', SRC, file, '-o', exe],
                       env=env, check=True)
        subprocess.run([exe], env=env, check=True)
