// Exercise the real sky code with extracted meshes. Only the drawing and
// media wrappers are desktop substitutes. No timing comes from this test.
#include "sky.h"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>

namespace client {
bool path(char *out,unsigned n,const char *leaf,bool save){
    if(save||strstr(leaf,"..")||strchr(leaf,':'))return false;
    return snprintf(out,n,"%s",leaf)<int(n);
}
}
static unsigned room_flags,passes,checks;
static FILE *out;
static std::vector<unsigned char> geometry;
static float largest;
static unsigned channel(unsigned v,unsigned i){return (v>>(16-8*i))&255;}
static unsigned packed(const float *p){
    unsigned a=0xff;
    for(unsigned k=0;k<3;k++)a=(a<<8)|unsigned(std::clamp(p[k],0.f,1.f)*255.f+.5f);
    return a;
}
extern "C" {
int weather_sheltered(const float *,unsigned){return 0;}
int media_room(const float *,int *,uint32_t *flags){*flags=room_flags;return 0;}
int media_fetch(const char *path,unsigned off,void *dest,unsigned n){
    FILE *f=fopen(path,"rb");if(!f)return 0;
    bool ok=!fseek(f,off,SEEK_SET)&&fread(dest,1,n,f)==n;fclose(f);return ok;
}
int media_load(const char *p,void *dest,unsigned n){return media_fetch(p,0,dest,n);}
const Mesh *media_mesh(unsigned k,unsigned offset,unsigned n){
    assert(k==MEDIA_SKY&&offset+n<=geometry.size());
    return reinterpret_cast<const Mesh*>(geometry.data()+offset);
}
void draw_model(const Draw *d){
    unsigned slot=d->place->slot;
    assert(d->kind==MEDIA_SKY);
    for(unsigned i=0;i<d->mesh->passes;i++){
        Surface pass;
        const Surface *s=surfaces(d->mesh)+i;
        int visible=sky_pass(slot,s,&pass,0);
        // All material data except the dome pigment must be identical.
        if(slot<2)memset(pass.rgba,0,3);
        assert(fwrite(&pass,sizeof pass,1,out)==1&&fwrite(&visible,4,1,out)==1);
        passes++;
    }
#ifdef CHECK_GRADIENT
    if(slot>=2)return;
    const unsigned horizon=packed(lighting.fog);
    assert(sky_gradient==(lighting.tint!=horizon));
    if(!sky_gradient)return;
    for(unsigned j=0;j<d->mesh->vertices;j++){
        const float *p=packed_at(d->mesh,j)->p;
        double y=p[1],r=sqrt(double(p[0])*p[0]+y*y+double(p[2])*p[2]);
        double t=std::clamp((y/r-.34)/.23,0.,1.);
        t=t*t*(3.-2.*t);
        float rgb[3];sky_vertex_tint(p,rgb);
        for(unsigned k=0;k<3;k++){
            double goal=channel(horizon,k)*(1-t)+channel(lighting.tint,k)*t;
            float delta=fabs(rgb[k]*255.-goal);
            assert(delta<.0002f&&rgb[k]>=0&&rgb[k]<=1);
            largest=std::max(largest,delta);
        }
        checks++;
    }
#endif
}
}
struct Test { unsigned world;float eye[3],hour;unsigned expected; };
int main(int argc,char **argv){
    assert(argc==3&&sizeof(Test)==24);
    auto media=fopen("data\\sky.geo","rb");
    assert(media&&!fseek(media,0,SEEK_END));
    geometry.resize(ftell(media));rewind(media);
    assert(fread(geometry.data(),geometry.size(),1,media)==1&&!fclose(media));
    FILE *input=fopen(argv[1],"rb");out=fopen(argv[2],"wb");assert(input&&out);
    Test test;unsigned calls=0,ee=0,all=0;
    while(fread(&test,sizeof test,1,input)){
        RwlFrame view{};memcpy(view.camera_origin,test.eye,12);memcpy(view.walker,test.eye,12);
        Regional rain{};rain.world=test.world;rain.look=1;rain.rain=1;rain.far_z=200;rain.near_z=16;
        rain.color[0]=.42f;rain.color[1]=.47f;rain.color[2]=.50f;
        for(unsigned step=0;step<9;step++){
            Regional r=rain;
            room_flags=(step==8)?1:0;
            if(step==1)r.look=.28f;
            if(step==2){r.sky=r.snow=.5f;r.rain=0;}
            if(step==3){r.sky=r.sand=1;r.rain=0;}
            if(step==4){r.sky=r.whiteout=1;r.rain=0;}
            if(step==5){r.world+=10;}
            if(step==6)r.look=0;
            unsigned clear=sky_prepare(&view,test.world,400,test.hour,3,step==7?nullptr:&r);
            assert(lighting.flash==0&&lighting.storm==1);
            if(step<2||step>=5){ee+=lighting.tint==test.expected;all++;}
            if(step==3||step==4)assert(lighting.tint==packed(lighting.fog));
            SceneWeather backup=lighting;backup.tint=0;
            assert(fwrite(&clear,4,1,out)==1&&fwrite(&backup,sizeof backup,1,out)==1);
            unsigned prior=passes;
            sky_draw(&view);
            assert((passes==prior)==(room_flags!=0));
            calls++;
        }
    }
    assert(feof(input)&&!fclose(input)&&!fclose(out)&&passes);
#ifdef CHECK_GRADIENT
    assert(ee==all&&checks>5000);
#endif
    printf("%u %u %u %u %u %.8f\n",calls,ee,all,passes,checks,largest);
}
