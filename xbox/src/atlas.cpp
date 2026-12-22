// MAP2. Cells are sorted by (row, column), no padding for missing zones.
// Each zoom level has sixteen-scanline bands across each row of cells.
#include "atlas.h"
#include "world_ids.hpp"
#include "disk.hpp"
#include <cmath>
#include <cstdio>
#include <cstring>
namespace survey {
namespace {
constexpr int W=640,H=320;
struct Cell{int col,row;unsigned label;};
struct Header{char magic[4];unsigned count;};
client::File sheet;
Cell cells[256];int count;
int ox,oz,level,left,right,top,bottom;
unsigned current=~0u;
alignas(16) unsigned short cache[H][W],band[16*2048];
bool fill(int x,int z,int dim){
    level=0;
    ox=x-W/2;oz=z-H/2;
    memset(cache,0,sizeof cache);
    unsigned start=sizeof(Header)+count*sizeof(Cell);
    for(int d=512;d>dim;d/=2)start+=count*d*d*2;
    const unsigned cell=dim*dim*2,step=dim*16*2;
    for(int i=0,j;i<count;i=j){
        int y=cells[i].row*dim-oz;
        j=i+1;while(j<count&&cells[j].row==cells[i].row)j++;
        if(y>=H||y+dim<=0)continue;
        int first=i,last=j;
        while(first<j&&cells[first].col*dim+dim<=ox)first++;
        while(last>first&&cells[last-1].col*dim>=ox+W)last--;
        if(last<=first)continue;
        const unsigned bytes=(last-first)*step;
        if(bytes>sizeof band)return false;
        for(int v=0;v<dim;v+=16){
            int row=y+v;if(row+16<=0||row>=H)continue;
            unsigned at=start+cell*i+((v/16)*(j-i)+first-i)*step;
            if(!sheet.read(at,band,bytes))return false;
            for(int k=first;k<last;k++){
                int col=cells[k].col*dim-ox;
                int skip=col<0?-col:0,end=col+dim>W?W-col:dim;
                if(end<=skip)continue;
                for(int r=0;r<16;r++){
                    if((unsigned)(row+r)>=H)continue;
                    memcpy(&cache[row+r][col+skip],band+((k-first)*16+r)*dim+skip,(end-skip)*2);
                }
            }
        }
    }
    level=dim;return true;
}
}
void close(){sheet.close();current=~0u;count=level=0;}
bool open(unsigned world){
    if(!area_id::stream(world))return false;
    if(current==world)return count>0;
    close();
    Header h{};
    char name[24];snprintf(name,sizeof name,"data\\w%u.map",world);
    if(!sheet.open(name)||!sheet.read(0,&h,sizeof h)||memcmp(h.magic,"MAP2",4)!=0||
       !h.count||h.count>256||!sheet.read(sizeof h,cells,h.count*sizeof(Cell))){close();return false;}
    left=top=1000;right=bottom=-1000;
    for(unsigned i=0;i<h.count;i++){
        const auto &c=cells[i];
        if(c.col<-500||c.col>=500||c.row<-500||c.row>=500||
           (i&&(c.row<cells[i-1].row||(c.row==cells[i-1].row&&c.col<=cells[i-1].col)))){
            close();return false;
        }
        if(c.col<left)left=c.col;
        if(c.col+1>right)right=c.col+1;
        if(c.row<top)top=c.row;
        if(c.row+1>bottom)bottom=c.row+1;
    }
    current=world;count=h.count;return true;
}
void clamp(float &x,float &z){
    if(!count)return;
    x=fminf(right*2000.f-1,fmaxf(left*2000.f,x));
    z=fminf(bottom*2000.f-1,fmaxf(top*2000.f,z));
}
unsigned label(float x,float z){
    const int a=(int)floorf(x/2000),b=(int)floorf(z/2000);
    for(int i=0;i<count;i++)if(cells[i].col==a&&cells[i].row==b)return cells[i].label;
    return 641;
}
bool render(unsigned *pixels,unsigned pitch,float x,float z,int scale){
    if(!count||scale<16||scale>1024||(scale&(scale-1)))return false;
    const int repeat=scale>512?2:1,dim=scale/repeat;
    int a=(int)floorf(x*dim/2000),b=(int)floorf(z*dim/2000);
    int w=width/repeat,h=height/repeat;
    if(level!=dim||a-w/2<ox||a+w/2>ox+W||b-h/2<oz||b+h/2>oz+H){
        if(!fill(a,b,dim))return false;
    }
    int srcX=a-ox-w/2,srcY=b-oz-h/2;
    for(int j=0;j<height;j++){
        unsigned *dest=pixels+j*pitch;
        const unsigned short *src=cache[srcY+j/repeat]+srcX;
        for(int i=0;i<width;i++){
            unsigned p=src[i/repeat];
            dest[i]=p?0xff000000|((p&0xf800)<<8)|((p&0x07e0)<<5)|((p&31)<<3):0xff111f2e;
        }
    }
    return true;
}
}
