// Read the identical world stream and advance the port's real camera and collision code.
#include "walk_bridge.hpp"
#include "region.hpp"
#include "media.h"
#include "sky.h"
#include "effects.h"
#include "sound.h"
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <cstring>
#include <initializer_list>
#include "sight_cases.hpp"
namespace client {
bool path(char *out,unsigned n,const char *leaf,bool save){
    if(save||strstr(leaf,"..")||strchr(leaf,':'))return false;
    return snprintf(out,n,"%s",leaf)<int(n);
}
}
static unsigned draws,indices;
#ifdef TEST_SURFACE_TRACE
#include "measure_surfaces.inc"
#endif
#ifdef TEST_SUBMISSIONS
#include "draw_mix.inc"
#endif
extern "C" {
int weather_sheltered(const float *,unsigned){return 0;}
int media_fetch(const char *file,unsigned off,void *dst,unsigned bytes){
    auto f=fopen(file,"rb");if(!f)return 0;
    bool ok=!fseek(f,off,SEEK_SET)&&fread(dst,1,bytes,f)==bytes;fclose(f);return ok;
}
int media_load(const char *file,void *dst,unsigned bytes){return media_fetch(file,0,dst,bytes);}
void sound_placed(unsigned,unsigned,const float*,float){}
void video_flush_textures(unsigned){}
void effects_open(unsigned){}
void effects_emit(const Place*, const Special*,unsigned,unsigned){}
void volumes_reset(){}
void volumes_add(const Place*,const Special*,unsigned,unsigned){}
#if defined(TEST_SURFACE_TRACE) && defined(TEST_STREAM_PROOF)
unsigned stream_view;
#endif
void draw_model(const Draw *d){
#if defined(TEST_SURFACE_TRACE) && defined(TEST_STREAM_PROOF)
    if(d->kind==MEDIA_WORLD){
        const unsigned char *bytes=reinterpret_cast<const unsigned char*>(d->place);
        unsigned hash=2166136261u;
        for(unsigned k=0;k<sizeof(Place);++k)hash=(hash^bytes[k])*16777619u;
        printf("D %u %u %u\n",stream_view,d->geometry_offset,hash);
        draws++;indices+=d->mesh->indices;
    }
#endif
#ifdef TEST_SURFACE_TRACE
    surface_trace::submit(*d);
#elif defined(TEST_SUBMISSIONS)
    mix::submit(*d);
#else
    draws++;indices+=d->mesh->indices;sight_test::record(*d);
#endif
}
int reserve_media();
}
static eqoa_sphere::Triangle tris[32767];
#ifdef TEST_REAL_WALK
#include "check_walking.inc"
#endif
#ifdef TEST_REGION_STORAGE
namespace region{int check_storage();int check_selections(const char *path);}
#endif
int main(int argc,char **argv){
#ifdef TEST_REGION_STORAGE
    if(argc==2&&!strcmp(argv[1],"--storage"))return region::check_storage();
#endif
    float start[]={13059.32324f,54.399433f,4289.5918f};
    unsigned world=0;
    if(argc>=5){
        world=atoi(argv[1]);
        for(int i=0;i<3;++i)start[i]=float(atof(argv[i+2]));
    }
    int mode=argc>5?atoi(argv[5]):2;
    if(!reserve_media()||!media_init()){puts("media error");return 1;}
#ifdef TEST_REGION_STORAGE
    if(argc==3&&!strcmp(argv[1],"--nearby"))return region::check_selections(argv[2]);
#endif
#ifdef TEST_ORBIT14H
    if(argc==3&&!strcmp(argv[1],"--orbit14h")){
        FILE *in=fopen(argv[2],"rb");
        if(!in)return 12;
        unsigned zone,n=0,worlds=0;
        while(fread(&world,4,1,in)){
            if(fread(&zone,4,1,in)!=1||fread(start,12,1,in)!=1)return 13;
            float y[2]{},vy=0;unsigned flags=0;
            for(unsigned trial=0;trial<2;++trial){
                if(!walker_enter(world,start,1.28187084f))return 14;
                RwlPad pad{1};
                for(unsigned frame=0;frame<110;frame++){
                    int camera=frame<70?3:frame<85?0:frame<96?2:3;
                    walker_style(camera,1.68f);
                    pad.rx=frame>=36&&frame<60?18500:0;
                    walker_guide(&pad,trial?WALK_INVERTED:0,nullptr);
                    if(frame==14)walker_jump(trial?10:0);
                    RwlFrame view{};
                    if(rwl_frame(&pad,16+frame*33,&view)||!view.supported||view.failures)return 15;
                    for(unsigned i=0;i<3;i++){
                        if(!std::isfinite(view.camera_origin[i])||!std::isfinite(view.camera_direction[i]))return 16;
                    }
                    if(frame==13){y[trial]=-view.walker[1];flags=view.walk_flags;vy=view.velocity[1];}
                    if(frame==18)y[trial]+=view.walker[1];
                }
            }
            if(y[0]>.1f&&y[1]>y[0]+.1f)n++;
            worlds|=1u<<world;
            printf("%u/%u human %.3f frog %.3f flags 0x%x vy %.3f\n",world,zone,y[0],y[1],flags,vy);
        }
        fclose(in);
        printf("Orbit worlds %u, distinct launches %u\n",worlds,n);
        return worlds==63&&n>0?0:17;
    }
#endif
#ifdef TEST_REAL_WALK
    if(argc==4&&!strcmp(argv[1],"--motion"))return replay_walk(argv[2],argv[3]);
#endif
#ifdef TEST_SUBMISSIONS
    if(argc==3&&!strcmp(argv[1],"--draws"))return mix::check(argv[2]);
#endif
    // Evaluate candidates through the console's own world and room selectors.
    // These are submission counts. The matching XBE sweep measures rendering.
#ifdef TEST_SURFACE_TRACE
    if(argc==4&&!strcmp(argv[1],"--surfaces"))return surface_trace::capture(argv[2],argv[3]);
#endif
    if(argc==4&&!strcmp(argv[1],"--survey")){
        auto in=fopen(argv[2],"rb"),out=fopen(argv[3],"wb");
        if(!in||!out)return 9;
        const float dir[][3]={{1,-.23f,0},{0,-.23f,1},{-1,-.23f,0},{0,-.23f,-1}};
        while(fread(&world,4,1,in)){
            int result[10]={-1,-1};
            if(fread(start,12,1,in)!=1)return 10;
            if(media_open_world(world,start)){
                result[1]=media_room(start,result,nullptr);
                for(unsigned j=0;j<4;j++){
                    RwlFrame v{};
                    camera_look(&v,start,dir[j],0);
                    memcpy(v.walker,start,12);
                    camera_range(&v,world);
                    sky_prepare(&v,world,12345,12,0,nullptr);
                    draws=indices=0;
#if defined(TEST_SURFACE_TRACE) && defined(TEST_STREAM_PROOF)
                    ++stream_view;
#endif
                    media_render(start,v.combined,fminf(v.far_value,lighting.far_z));
                    result[2+j*2]=draws;
                    result[3+j*2]=indices;
                }
            }
            if(fwrite(result,sizeof result,1,out)!=1)return 11;
        }
        return fclose(out)||ferror(in);
    }
    if(argc==4&&!strcmp(argv[1],"--skies")){
        auto in=fopen(argv[2],"rb"),out=fopen(argv[3],"wb");
        if(!in||!out)return 5;
        while(fread(&world,4,1,in)){
            RwlFrame f{};float h;
            if(fread(f.camera_origin,12,1,in)!=1||fread(&h,4,1,in)!=1)return 6;
            f.view[0]=f.view[5]=f.view[10]=f.view[15]=1;
            camera_range(&f,world);
            sky_prepare(&f,world,0,h,0,nullptr);
            if(fwrite(&lighting.profile,4,1,out)!=1||fwrite(&lighting.near_z,8,1,out)!=1||
               fwrite(&f.far_value,4,1,out)!=1||fwrite(&lighting.ambient,48,1,out)!=1)return 7;
        }
        return fclose(out)||ferror(in);
    }
    if(argc>=2&&!strcmp(argv[1],"--sight"))return sight_test::check(argc-2,argv+2);
    if(!walker_enter(world,start,1.28187084f)){puts("enter error");return 1;}
    int z;uint32_t flags=0;
    int room=media_room(start,&z,&flags);
    printf("zone %d room %d flags %x\n",z,room,flags);
    size_t count=region::select(start[0],start[1]+2,start[2],start[0],start[1]-10,start[2],.32f,tris,32767,false);
    printf("candidates %zu\n",count);
    if(count>32767)return 1;
    for(unsigned i=0;i<count&&i<4;++i){
        const auto &t=tris[i];
        printf("triangle %d",i);
        for(auto v:{t.a,t.b,t.c})printf(" (%.2f %.2f %.2f)",v.x,v.y,v.z);
        puts("");
    }
    RwlFrame v{};RwlPad pad{1};walker_style(mode,1.68f);
    for(unsigned i=0;i<90;i++){
        if(i==40)pad.ly=-19000;
        if(i==55)pad.ly=0;
        int err=rwl_frame(&pad,16+i*50,&v);
        if(err){printf("error %d\n",err);return 2;}
        // Paint over the entire shared work area between collision updates.
        memset(walker_canvas(),0xa5,640u*480u*4u);
        if(i<4||i%10==9){
            printf("frame %u ok %u pos %.3f %.3f %.3f eye %.2f %.2f %.2f floor %.2f flags %x checks %u failed %u %s\n",
                i,v.supported,v.walker[0],v.walker[1],v.walker[2],v.camera_origin[0],v.camera_origin[1],v.camera_origin[2],
                v.floor,v.walk_flags,v.query_calls,v.failures,v.boundary?v.boundary:"");
        }
    }
    if(v.supported)media_render(v.camera_origin,v.combined,v.far_value);
    printf("geometry submissions %u\n",draws);
    return v.supported&&draws>0&&fabsf(v.walker[1]-start[1])<10&&v.failures==0?0:3;
}
