"""Compare the 14l command stream to the exact 14k placed-sprite path, CPU only."""
from pathlib import Path
import os, subprocess, tempfile
from check_shadow_stream import STUB, SRC, PBKIT
from emitters14l import DATA

OLD=SRC.parent/'validation/runs/boot-focus/fix14k/records/reviewed'
TRACE=r'''
#include <math.h>
_Static_assert(sizeof(Vertex)==36 && sizeof(Special)==256,"ABI");
static float m_view[16],near_plane=.125f;
static unsigned scene_stats[17],frame_index_words[768],gpu_next,vertex_limit=151;
static Vertex gpu[151],old_vertices[6*2000];
static struct {int valid;} bound;
static unsigned legacy,kind,z,used,cursor,packets,issued,starts,ends,binds,wraps;
static unsigned total,tests,inline_count;
static const Surface *wanted;
static void sprite_material(unsigned k,const Surface *s){
    CHECK(wanted==s && k==kind);
    ++binds;
}
static unsigned emit(const Vertex *v){
    CHECK((legacy||kind!=MEDIA_WORLD)&&gpu_next<vertex_limit);
    gpu[gpu_next]=*v;return gpu_next++;
}
static void wait_and_wrap(void){gpu_next=0;wraps++;}
static void vertex_stride(unsigned n){CHECK(n==36);}
static void submit(unsigned count){
    CHECK((legacy||kind!=MEDIA_WORLD)&&count<=768&&!(count%6));
    for(unsigned i=0;i<count;i++){
        CHECK(frame_index_words[i]<gpu_next);
        Vertex *v=gpu+frame_index_words[i];
        if(legacy){CHECK(used<12000);old_vertices[used++]=*v;}
        else{CHECK(cursor<used&&!memcmp(old_vertices+cursor,v,sizeof *v));cursor++;}
    }
}
static unsigned reservation;
static uint32_t *reserve(unsigned n){reservation=n;return field_begin(n);}
static void record(uint32_t *end){
    const uint32_t *p=command_next;
    unsigned n=end-p;
    CHECK(n<=reservation&&end<=block+128);
    if(n<=6){
        if(n!=4){
            CHECK(!legacy&&kind==MEDIA_WORLD);
            CHECK(p[0]==(NV097_BREAK_VERTEX_BUFFER_CACHE|(1u<<18))&&p[1]==0);
            p+=2;
            if(n==2){CHECK(starts==1&&cursor==used);ends++;}
            else starts++;
        }
        if(n>2){
            CHECK(!bound.valid&&p[0]==(NV097_SET_DEPTH_MASK|(1u<<18))&&p[1]==(z>>1));
            CHECK(p[2]==(NV097_SET_DEPTH_TEST_ENABLE|(1u<<18))&&p[3]==(z&1));
            issued++;
        }
    }else{
        CHECK(!legacy&&kind==MEDIA_WORLD&&starts==1&&!ends&&(n==59||n==113));
        CHECK(p[0]==(NV097_SET_BEGIN_END|(1u<<18))&&p[1]==TRIANGLES);
        CHECK(p[2]==(0x40000000u|NV097_INLINE_ARRAY|((n-5)<<18)));
        CHECK(end[-2]==p[0]&&end[-1]==NV097_SET_BEGIN_END_OP_END);
        unsigned count=(n-5)/9;
        CHECK(cursor+count<=used&&!memcmp(old_vertices+cursor,p+3,count*sizeof(Vertex)));
        cursor+=count;packets++;
    }
    field_end(end);
}
#define field_begin reserve
#define field_end record
'''
MAIN=r'''
static SpriteQuad cards[2000];
static void compare(const Surface *s,unsigned size){
    wanted=s;
    used=0;
    unsigned active=!!(size&&s&&s->bytes);
    for(int pass=0;pass<2;pass++){
        legacy=!pass;bound.valid=1;
        cursor=packets=issued=starts=ends=binds=0;
        gpu_next=150;command_limit=500;
        memset(scene_stats,0,sizeof scene_stats);
        if(legacy)indexed(kind,s,cards,size,z);else draw_quads(kind,s,cards,size,z);
        field_flush();
        CHECK(binds==active&&issued==active&&bound.valid!=active);
        if(!legacy){
            CHECK(cursor==used);
            if(kind==MEDIA_WORLD){
                CHECK(gpu_next==150&&starts==active&&ends==active&&packets==(used+11)/12);
                CHECK(scene_stats[12]==packets&&scene_stats[13]==used/3);
                inline_count+=packets;
            }else CHECK(!packets&&!starts&&!ends);
        }
    }
    total+=used;tests++;
}
int main(){
    FILE *evt=fopen("w0.evt","rb"),*pfx=fopen("w0.pfx","rb");
    CHECK(evt&&pfx);
    Surface blank={0};
    float def[165];
    for(unsigned entry=0;entry<2;entry++){
        Special fx;
        CHECK(!fseek(evt,(entry?11:28)*sizeof fx,SEEK_SET)&&fread(&fx,sizeof fx,1,evt)==1);
        CHECK(fx.extra[1]==660&&!fseek(pfx,fx.extra[0],SEEK_SET)&&fread(def,sizeof def,1,pfx)==1);
        for(unsigned i=0;i<2000;i++){
            SpriteQuad *q=cards+i;
            float u=(i%32)/31.f;
            q->pos[0]=13088.025f+u;q->pos[1]=(entry?78.f:54.f)+u;q->pos[2]=4294.831f;
            q->width=q->height=(def[11]+(def[13]-def[11])*u)*.5f;
            q->frame=(i%8)*4;memcpy(q->rgba,def+37+4*(i%32),16);
            if(i%23==7)q->pos[2]=1;
            if(i%37==6)q->height=0;
            if(i%47==4)q->width=0;
            if(i%13==3)q->rgba[3]=0;
        }
        const unsigned sizes[]={0,1,2,3,15,127,128,129,255,256,2000};
        const unsigned kinds[]={MEDIA_WORLD,MEDIA_ACTOR,MEDIA_SKY};
        for(unsigned j=0;j<3;j++)for(z=0;z<=3;z++)for(unsigned view=0;view<4;view++){
            kind=kinds[j];
            float a=.4f*view,c=cosf(a),s=sinf(a);
            m_view[0]=c;m_view[2]=s;m_view[5]=1;m_view[8]=-s;m_view[10]=c;
            m_view[14]=-(13055*s+4270*c);
            for(unsigned k=0;k<sizeof sizes/sizeof *sizes;k++)compare(&fx.surface,sizes[k]);
            compare(NULL,3);compare(&blank,3);
        }
    }
    CHECK(resets>0&&wraps>0&&inline_count>0&&total>0);
    printf("PASS %u cases, %u matching vertices, %u inline packets, largest block %u words, %u simulated resets\n",
           tests,total,inline_count,max_block,resets);
}
'''

def part(s,start,end):
    i=s.index(start)
    return s[i:s.index(end,i)]

def run():
    old=(OLD/'video.c').read_text()
    now=(SRC.parent/'validation/runs/boot-focus/fix14l/records/reviewed/video.c').read_text()
    vertex=next(line for line in now.splitlines() if line.startswith('typedef struct Vertex '))
    camera=part(now,'static float camera_depth(', '\n}')
    assert vertex in old and camera in old
    def sprites(c):
        return part(c,'void draw_quads(', 'static void fans(')
    c='\n'.join([STUB,vertex,TRACE,camera+'\n}', '#define draw_quads indexed',sprites(old),
                 '#undef draw_quads',part(now,'static void inline_triangles(const Vertex *v,unsigned n){','void draw_shadows('),
                 sprites(now),MAIN])
    tools=Path('C:/msys64/mingw64/bin')
    with tempfile.TemporaryDirectory() as td:
        d=Path(td)
        (d/'pbkit').mkdir()
        (d/'pbkit/pbkit.h').touch()
        (d/'check.c').write_text(c)
        env=dict(os.environ,PATH=str(tools)+os.pathsep+os.environ['PATH'])
        subprocess.run([tools/'gcc.exe','-std=gnu11','-O2','-ffp-contract=off','-fno-fast-math','-I',d,'-I',SRC,
                        '-I',PBKIT,d/'check.c','-o',d/'check.exe'],env=env,check=True)
        subprocess.run([d/'check.exe'],env=env,cwd=DATA,check=True)

if __name__=='__main__':
    run()
