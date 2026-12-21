/* Orthographic slice of the actual terrain. Show the highest surface within
   six units of the current floor. Multiple floors can overlap in projection. */
#include <math.h>
void map_terrain(unsigned char *dest,int w,int h,float scale,const float *feet)
{
    memset(dest,0,w*h);
    for(unsigned i=0;i+2<EQOA_ZONE_INDEX_COUNT;i+=3) {
        const float *a=eqoa_zone_vertices[eqoa_zone_indices[i]].pos;
        const float *b=eqoa_zone_vertices[eqoa_zone_indices[i+1]].pos;
        const float *c=eqoa_zone_vertices[eqoa_zone_indices[i+2]].pos;
        const float ax=w*.5f+(a[0]-feet[0])*scale,ay=h*.5f-(a[2]-feet[2])*scale;
        const float bx=w*.5f+(b[0]-feet[0])*scale,by=h*.5f-(b[2]-feet[2])*scale;
        const float cx=w*.5f+(c[0]-feet[0])*scale,cy=h*.5f-(c[2]-feet[2])*scale;
        int x0=(int)fminf(ax,fminf(bx,cx)),x1=(int)fmaxf(ax,fmaxf(bx,cx));
        int y0=(int)fminf(ay,fminf(by,cy)),y1=(int)fmaxf(ay,fmaxf(by,cy));
        if(x0>=w||y0>=h||x1<0||y1<0)continue;
        if(x0<0)x0=0;
        if(y0<0)y0=0;
        if(x1>=w)x1=w-1;
        if(y1>=h)y1=h-1;
        float det=(bx-ax)*(cy-ay)-(cx-ax)*(by-ay);
        if(fabsf(det)<.01f)continue;
        for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++) {
            float u=((x-ax)*(cy-ay)-(y-ay)*(cx-ax))/det;
            float v=((y-ay)*(bx-ax)-(x-ax)*(by-ay))/det;
            if(u<0||v<0||u+v>1)continue;
            float dh=a[1]+u*(b[1]-a[1])+v*(c[1]-a[1])-feet[1];
            if(dh<-6||dh>6)continue;
            unsigned char shade=dh<-2?1:dh<-.25f?2:dh<1.5f?3:4;
            if(shade>dest[y*w+x])dest[y*w+x]=shade;
        }
    }
}
