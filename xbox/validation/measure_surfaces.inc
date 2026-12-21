// Resolve a recorded 32-bit camera through the current room, actor selection,
// mesh cache and visibility routines. Only copy model metadata on the second
// frame. This recorder never opens a real session or writes to game data.
#include <cstddef>
#include <cassert>
#ifdef TEST_STREAM_PROOF
extern "C" unsigned stream_view;
#endif
namespace surface_trace {
static FILE *sink;
static unsigned n;
void submit(const Draw &d){
    if(!sink||d.kind!=MEDIA_WORLD)return;
    static_assert(sizeof(Place)==72);
    unsigned off=d.geometry_offset;
    assert(fwrite(&off,4,1,sink)==1 && fwrite(d.place,sizeof(Place),1,sink)==1);
    n++;
}
int capture(const char *src,const char *file){
    FILE *in=fopen(src,"rb"),*out=fopen(file,"wb");
    assert(in&&out);
    alignas(16) unsigned char raw[22808];
    while(fread(raw,sizeof raw,1,in)){
        unsigned h[6],serial;
        float range;
        RwlFrame v{};
        static_assert(offsetof(RwlFrame,portrait)==300);
        memcpy(h,raw,24);
        memcpy(&serial,raw+sizeof(raw)-4,4);
        assert(h[0]==0x31464358&&h[1]==sizeof raw&&h[2]==serial&&h[4]<7);
        memcpy(&v,raw+24,304);
        memcpy(&range,raw+476,4);
        assert(v.near_value==.1f&&v.supported&&media_open_world(h[4],v.walker));
        camera_range(&v,h[4]);
        range=fminf(range,v.far_value);
#ifdef TEST_STREAM_PROOF
        ++stream_view;
#endif
        media_render(v.camera_origin,v.combined,range);
        long pos=ftell(out);
        n=0;
        assert(fwrite(&n,4,1,out)==1&&fwrite(v.combined,64,1,out)==1);
        sink=out;
#ifdef TEST_STREAM_PROOF
        ++stream_view;
#endif
        media_render(v.camera_origin,v.combined,range);
        sink=nullptr;
        assert(!fseek(out,pos,SEEK_SET)&&fwrite(&n,4,1,out)==1&&!fseek(out,0,SEEK_END));
    }
    assert(!ferror(in)&&!fclose(in)&&!fclose(out));
    return 0;
}
}
