// Offline only. Keep cameras, draw order and textures fixed. Evict only
// world geometry immediately before the visible submission on each frame.
// Cycle the two read APIs and the two window policies in balanced blocks.
#include "frame_counts.h"
extern "C" {
extern unsigned scene_stats[17];
void trial_empty_world();
unsigned read_variant,read_total;
struct TransferRow {
    unsigned camera,variant,interval,world,reads,bytes,io,errors;
    unsigned triangles,scenery,batches,vertices,texture_loads;
};
struct TransferLog {
    unsigned magic,capacity,stride,done;
    TransferRow rows[14*32];
};
volatile TransferLog disk_trial={0x31545344,14*32,sizeof(TransferRow),0};
}
namespace transfer_test {
constexpr unsigned warm=3,measured=32;
static unsigned seq,begin;
static FrameCounts start;
static unsigned before[17];
static const unsigned char order[]={0,1,3,2,1,2,0,3,2,3,1,0,3,0,2,1};
static void open(){
    if(read_total==14*measured)return;
    read_variant=seq<warm?0:order[(seq-warm)%16];
    trial_empty_world();
    start=frame_counts;
    memcpy(before,scene_stats,sizeof before);
    begin=scene_time_ms();
}
static void close(unsigned camera){
    if(read_total==14*measured)return;
    unsigned elapsed=scene_time_ms()-begin;
    if(seq>=warm){
        auto &r=disk_trial.rows[read_total];
        r.camera=camera;
        r.variant=read_variant;
        r.interval=seq-warm;
        r.world=elapsed;
        r.reads=frame_counts.reads-start.reads;
        r.bytes=frame_counts.read_bytes-start.read_bytes;
        r.io=frame_counts.read_ms-start.read_ms;
        r.errors=frame_counts.errors;
        r.triangles=scene_stats[13]-before[13];
        r.scenery=scene_stats[15]-before[15];
        r.batches=scene_stats[12]-before[12];
        r.vertices=scene_stats[16]-before[16];
        r.texture_loads=scene_stats[10]-before[10];
        disk_trial.done=++read_total;
    }
    read_variant=0;
}
static void advance(unsigned &camera,bool &loaded){
    if(read_total>=14*measured)return;
    if(++seq==warm+measured){seq=0;camera++;loaded=false;}
}
}
