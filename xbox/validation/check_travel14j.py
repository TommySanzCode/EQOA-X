"""Read-only replay of the six-world journeys through Xbox map controls.
Compiles actual route logic and disc tables with memory-backed save and chat.
"""
from pathlib import Path
import json,os,struct,subprocess,sys,tempfile,math
q=Path(__file__).resolve().parent
x=q.parent
src=x/'src'
lab=(q/'runs'/sys.argv[1]).resolve()
assert lab.parent==(q/'runs').resolve() and lab.name.startswith('local-eco13-')
record=json.loads((lab/'travel14j.json').read_text())
assert len(record)==6
withdata=[]
for n,row in enumerate(record):
    assert row['out']['world']==n and row['return']['world']==0
    assert math.dist(row['relogin'][:3],row['out']['position'][:3])<2
    assert math.dist(row['saved'],row['return']['position'][:3])<2
    for leg in ('out','return'):
        data=row[leg]
        assert data['frames']>0
        w=data['world']
        with (x/f'dist/playtests/Build-05/EQOA/data/w{w}.map').open('rb') as f:
            magic,count=struct.unpack('<4sI',f.read(8))
            assert magic==b'MAP2'
            cells={(a,b):name for a,b,name in struct.iter_unpack('<iiI',f.read(count*12))}
        a,_,b,_=data['position']
        name=cells[(int(a/2000),int(b/2000))]
        assert name!=641
        withdata.append('{%d,%d,%r,%r}'%(w,name,a,b))
code=r"""
#include <cassert>
#include <cmath>
#include <cstring>
#include <cstdio>
#include "port.h"
#include "session.h"
#include "media.h"
#include "ui_data.hpp"
using namespace disc_ui;
namespace ui {using namespace disc_ui;}
namespace field_display {unsigned length(const char *p){return strlen(p)*5;}}
namespace notes {unsigned scope=304;struct {unsigned who;} data{18};}
static unsigned label_id;
namespace survey {unsigned label(float,float){return label_id;} void clamp(float &,float &){}}
Link s;
struct {float walker[3];bool supported;} view;
struct {unsigned tick,target;} g;
enum class Page {atlas,share_pin,journal};
struct {Page page;}l;
extern "C" int request(unsigned k,const void *p,unsigned n);
char line[128],leaf[32];unsigned char data[64];
extern "C" int save_get(const char *file,void *p,unsigned len){
    assert(len==64);if(strcmp(file,leaf))return 0;memcpy(p,data,len);return 1;
}
extern "C" int save_set(const char *file,const void *p,unsigned len){
    assert(len==64);strcpy(leaf,file);memcpy(data,p,len);return 1;
}
extern "C" int request(unsigned k,const void *p,unsigned n){
    assert(k==CHAT&&n<128);memcpy(line,p,n);line[n]=0;return 1;
}
void hint(const char*){}
void push(Page page){l.page=page;}
void pop(){l.page=Page::atlas;}
Entity *find(unsigned id){return s.entity_count&&id==s.entities[0].id?&s.entities[0]:nullptr;}
#include "menu_location.hpp"
"""
nav=(src/'navigation.inc').read_text()
code=code.replace('float walker[3];','float walker[3],camera_origin[3];')
code+=nav[:nav.index('void filter(){')]+'}\n'+nav[nav.index('void guide_reset(){'):nav.index('bool guide_page()')]+nav[nav.index('void guide_update(){'):nav.index('void open_map(')]
code+=r"""
struct Landing{unsigned world,id;float x,z;};
Landing leg[]={LANDINGS};
int main(){
    using namespace route;
    s.player.who.id=500000001;s.members=1;view.supported=true;
    guide_reset();guide_update();
    for(auto &a:leg){
        s.player.world=a.world;
        const auto &grid=menu_location::grids[a.world];
        int col=int(a.x/2000),row=int(a.z/2000);
        assert(row>=1&&col>=1&&row<=grid.rows&&col<=grid.cols);
        assert(a.id==grid.labels[(row-1)*grid.cols+col-1]);
        label_id=a.id;
        g.tick+=5001;
        center(a.x,a.z);mark(true);
        assert(l.page==Page::share_pin);transmit();
        printf("%s\n",line);
        assert(strstr(line,word(worlds[a.world]))&&strstr(line," near ")&&strstr(line,word(a.id)));
        if(!mine().set)set(a.x,a.z);
    }
    guide_reset();guide_update();
    assert(!nav.group.set);
    for(unsigned w=0;w<6;w++){
        s.player.world=w;
        const auto &p=leg[w*2];
        assert(visible(mine())&&mine().x==p.x&&mine().z==p.z);
    }
    view.walker[0]=mine().x+15;view.walker[2]=mine().z;
    guide_update();assert(!mine().set);
    s.player.world=0;
    assert(mine().set);
    g.target=7;s.entity_count=1;s.entities[0].id=7;
    s.entities[0].pos[0]=2300;s.entities[0].pos[2]=2400;
    follow_player();mark(false);assert(mine().x==2300&&mine().z==2400);
    mark(false);assert(!mine().set);
    shared_point({true,0,3000,4000,s.player.who.id});
    view.walker[0]=3000;view.walker[2]=4000;guide_update();
    assert(nav.group.set&&!nav.armed);
    view.walker[0]+=16;guide_update();assert(nav.armed);
    view.walker[0]-=1;guide_update();assert(!nav.group.set);
    shared_point({true,0,3000,4000,s.player.who.id});
    center(3000,4000);mark(false);assert(!nav.group.set&&!mine().set);
    notes::data.who++;guide_reset();guide_update();
    for(const auto &p:nav.personal)assert(!p.set);
    notes::data.who--;data[0]^=1;guide_reset();guide_update();
    for(const auto &p:nav.personal)assert(!p.set);
    puts("PASS 12 map/ELF locations, scoped pins in six worlds, chat, targeting, dismissal and arrival");
}
""".replace('LANDINGS',','.join(withdata))
compiler=Path('C:/msys64/mingw64/bin/g++.exe')
env=dict(os.environ,PATH=str(compiler.parent)+os.pathsep+os.environ['PATH'])
paths=[src,x/'content',x/'input',x.parent/'include',x.parent/'reverse_engineering/native_prototype/zone_walk_link']
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    (d/'check.cpp').write_text(code)
    subprocess.run([compiler,'-std=c++17','-O2',*['-I'+str(i) for i in paths],d/'check.cpp','-o',d/'check.exe'],check=True,env=env)
    subprocess.run([d/'check.exe'],check=True,env=env)

if '--walk' in sys.argv:
    # Cross all six region files in a single CPU process, using the exact
    # arrival coordinates and headings sent through the paired listener.
    from check_walking import TOOLS,ENV
    native=x.parent/'reverse_engineering/native_prototype'
    prefix=(q/'walk_test.cpp').read_text().split('int main(')[0]
    runner=prefix+r"""
#include <cmath>
int main(int argc,char**argv){
    if(!reserve_media()||!media_init())return 1;
    auto file=fopen(argv[1],"rb");
    if(!file)return 2;
    unsigned world,count=0;
    while(fread(&world,4,1,file)){
        float pos[4];
        if(fread(pos,4,4,file)!=4||!walker_enter(world,pos,pos[3]))return 3;
        int zone=-1;media_room(pos,&zone,nullptr);
        if(zone<0)return 4;
        walker_style(2,1.68f);
        float drift=0,walk=0,settled=0;
        for(unsigned i=0;i<90;i++){
            RwlPad pad{1};
            if(i>=30&&i<55)pad.ly=22000;
            if(i>=55)pad.rx=18000;
            RwlFrame v{};
            if(rwl_frame(&pad,16+i*33,&v)||!v.supported||v.failures)return 5;
            for(int a=0;a<3;a++){
                if(!std::isfinite(v.walker[a])||!std::isfinite(v.camera_origin[a])||!std::isfinite(v.camera_direction[a]))return 6;
            }
            float dx=v.walker[0]-pos[0],dz=v.walker[2]-pos[2],d=sqrtf(dx*dx+dz*dz);
            if(i<30){drift=fmaxf(drift,d);settled=v.walker[1]-pos[1];}
            else walk=fmaxf(walk,d);
        }
        printf("%u %u %d %.3f %.3f %.3f\n",count++,world,zone,drift,settled,walk);
    }
    return count==12?0:7;
}
"""
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        (d/'walk.cpp').write_text(runner)
        (d/'points.bin').write_bytes(b''.join(struct.pack('<I4f',row[leg]['world'],*row[leg]['position']) for row in record for leg in ('out','return')))
        args=[TOOLS/'g++.exe','-std=gnu++17','-O2','-fno-fast-math','-ffp-contract=off','-DNOMINMAX',
              '-DWIN32_LEAN_AND_MEAN','-I',q,'-I',src,'-I',x/'input','-I',native/'zone_walk_link','-I',x.parent/'include',
              d/'walk.cpp',src/'region.cpp',src/'media.cpp',src/'walk_bridge.cpp',src/'sky.cpp','-o',d/'walk.exe']
        subprocess.run(args,env=ENV,check=True)
        r=subprocess.run([d/'walk.exe',d/'points.bin'],env=ENV,cwd=x/'dist/playtests/Build-05/EQOA',text=True,capture_output=True,timeout=120)
        print(r.stdout,r.stderr)
        r.check_returncode()
        trials=[l.split() for l in r.stdout.splitlines()]
        assert len(trials)==12
        results=[]
        for i,(index,w,zone,drift,y,walk) in enumerate(trials):
            row=record[i//2]
            leg='return' if i%2 else 'out'
            assert int(index)==i and int(w)==row[leg]['world'] and int(zone)>=0
            assert float(drift)<.05 and abs(float(y))<1 and float(walk)>.5
            results.append(dict(phase=leg,zone=int(zone),idle_xz=float(drift),settle_y=float(y),moved_xz=float(walk),
                                **{k:row[leg][k] for k in ('npc','chosen','world','position')},
                                restored=row['relogin'] if not i%2 else row['saved']))
        retry=' The Freeport dock is a separate retry to answer Done.' if lab.name=='local-eco13-j6h25m51' else ''
        from contextlib import closing
        import sqlite3
        save=lab/'Frontiers-Host'/'save'/'world.db'
        with closing(sqlite3.connect(save.as_uri()+'?mode=ro',uri=True)) as db:
            moved=db.execute("select count(*) from npcs where world=0 and npc_name='cyclops elite guard' and abs(x_coord-11330)<20 and abs(z_coord-21400)<4").fetchone()[0]
        if moved==2:
            retry+=' Two cyclops guards moved 90 units along negative X in the isolated camp/save fixture. Death tests keep the original spawns.'
        report=dict(scope='Private PC host, test clients and Xbox CPU replay, no physical console. Six staged starts, signed coach entries, memorized Return Home, late routes at level 60, community Teleporter enabled for Sky and Noroxus.'+retry,
                    frames_per_arrival=90,results=results)
        (lab/'travel14j-results.json').write_text(json.dumps(report,indent=2)+'\n')
        print('PASS 1080 walker frames including idle, walking and turning across 12 arrivals')

