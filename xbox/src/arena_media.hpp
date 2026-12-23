#pragma once
#include <cstdint>
#include <cstring>

// Optional, locally prepared Icetomb media only. Fixed size and fixed names.
// The network can select an event but cannot choose a path, offset or codec.
namespace arena_media {
constexpr unsigned song_size=5505024;
constexpr char song[]="data\\ice.bgm",ending[]="data\\ice.fmv";
constexpr unsigned frames=44*24,header=24576,record=124928,samples=4000,pcm=2*samples;
constexpr unsigned duration=44000,file_size=header+record*frames;
static_assert(record>=pcm+640*360/2&&header>=24+3*pcm);
inline unsigned word(const unsigned char *p){
    unsigned v;std::memcpy(&v,p,4);return v;
}
inline bool valid(const unsigned char *p){
    return !std::memcmp(p,"EQXICE01",8)&&word(p+8)==640&&word(p+12)==360&&word(p+16)==24&&word(p+20)==frames;
}
inline unsigned rgb(unsigned color){
    const unsigned r=color>>11&31,g=color>>5&63,b=color&31;
    return 0xff000000u|((r*8+r/4)<<16)|((g*4+g/16)<<8)|(b*8+b/4);
}
inline unsigned blend(unsigned a,unsigned b,unsigned denominator){
    unsigned v=0xff000000u;
    for(unsigned k=0;k<24;k+=8){
        const unsigned x=(a>>k)&255,y=(b>>k)&255;
        v|=(((denominator-1)*x+y)/denominator)<<k;
    }
    return v;
}
// Decode row-major BC1 into the existing 4:3 framebuffer. The community
// film has a wider picture. Keep the whole picture centered at native width.
inline void render(const unsigned char *src,unsigned *pixels,unsigned stride){
    for(unsigned y=60;y<420;y+=4){
        for(unsigned x=0;x<640;x+=4,src+=8){
            const unsigned v=word(src),a=v&65535,b=v>>16;
            unsigned select=word(src+4),c[4]={rgb(a),rgb(b)};
            c[2]=blend(c[0],c[1],a>b?3:2);
            c[3]=a>b?blend(c[1],c[0],3):0xff000000u;
            for(unsigned r=0;r<4;++r){
                unsigned *row=pixels+(y+r)*stride+x;
                for(unsigned j=0;j<4;++j){row[j]=c[select&3];select>>=2;}
            }
        }
    }
}
struct Buffer {
    unsigned char data[record];
    int16_t blocks[8][samples];
    unsigned tag[8],next,shown;
    void put(unsigned id,const unsigned char *p){
        std::memcpy(blocks[id%8],p,pcm);
        tag[id%8]=id+1;
    }
    void start(){
        std::memset(tag,0,sizeof tag);
        next=0;shown=~0u;
        for(unsigned i=0;i<3;++i)put(i,data+24+i*pcm);
    }
    // Called by the mix callback while the regular mixer keeps advancing.
    // A late block contributes silence. Never seek or wait for a read here.
    void output(int16_t *to,unsigned n,unsigned level){
        while(n){
            const unsigned id=next/samples,k=id%8,offset=next%samples;
            unsigned length=samples-offset;if(length>n)length=n;
            if(id<frames&&tag[k]==id+1){
                for(unsigned j=0;j<length;++j)
                    to[j]=int(int32_t(blocks[k][offset+j])*int(level))/16383;
            }else std::memset(to,0,length*2);
            next+=length;n-=length;to+=length;
        }
    }
    void align(unsigned ms){
        const unsigned ideal=ms*96;
        if(next>ideal+96*300||ideal>next+96*300)next=ideal;
    }
};
static_assert(sizeof(Buffer)<192*1024);
}
