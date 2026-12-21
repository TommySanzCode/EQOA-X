// Capture production HUD placement, using the atlas generated for the Xbox build.
#include "hud_layout.hpp"
#include "ui_data.hpp"
#include <cstdio>
#include <cassert>
using namespace field_hud;
struct Capture{
    int width(int k){return disc_ui::parts[k].w;}
    void part(int k,int x,int y,int w=-1,float a=1,int flags=0){
        assert(flags==(k==31?2:k==25&&x>100?1:k==27&&x>500?1:0));
        printf(" %d %d %d %d %.9g",k,x,y,w,a);
    }
    void compass(const Rose &r){
        for(int i=0;i<4;i++){
            float x,y;
            r.point((i&2)?22:-22,(i&1)?-22:22,x,y);
            printf(" %.9g %.9g %.9g %.9g",x,y,(r.u+((i&2)?43:0))/512.f,(r.v+((i&1)?0:43))/512.f);
        }
    }
    void tag(int id,int x,int y,float a){part(id,x,y,-1,a);}
    void target_name(int x,int y,float){assert(x==107&&y==385);}
    void ability_name(unsigned,int x,int y,float){assert(x==511&&y==35);}
    void ability(unsigned id,int x,int y,float a){part(300+id,x,y,22,a);}
};
int main(){
    Capture d;
    int hp,power,max,level,xp,region,active,present,disposition,selected,n;
    float x,y,z,alpha;
    while(scanf("%d%d%d%d%d%f%f%f%d%f%d%d%d%d%d",&hp,&power,&max,&level,&xp,&x,&y,&z,&region,
                &alpha,&active,&present,&disposition,&selected,&n)==15){
        float f=glow(alpha,active!=0);
        printf("%.9g %u",f,needed(level+1));
        player(d,hp,power,max,level,xp,atan2f(x,z),region);
        target(d,present,hp,disposition,f);
        ability_list(d,selected,n,f);
        puts("");
    }
}
