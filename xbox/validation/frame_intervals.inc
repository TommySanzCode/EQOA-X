// Emulator validation only. Count every completed client frame between
// observations, so a single pause cannot vanish in the 310 ms polling gap.
// No identities, addresses, user input, network payloads or locations.
enum { frame_slots=128, frame_words=29, media_slots=1024, media_words=7 };
volatile struct {
    unsigned magic,capacity,width,complete;
    unsigned rows[frame_slots][frame_words];
    unsigned read_count,media[media_slots][media_words];
} frame_intervals={0x31544658,frame_slots,frame_words,0,{{0}},0,{{0}}};
// Only game asset offsets and timings. Publish reads after the containing
// frame finishes. Kind + 4 identifies a texture file.
void note_media(unsigned kind,unsigned world,unsigned offset,unsigned bytes,unsigned ms){
    unsigned seq=frame_intervals.read_count+1;
    volatile unsigned *row=frame_intervals.media[(seq-1)%media_slots];
    row[0]=seq;row[1]=frontiers_stage[5]+1;
    row[2]=kind;row[3]=world;row[4]=offset;row[5]=bytes;row[6]=ms;
    __asm__ __volatile__("":::"memory");
    frame_intervals.read_count=seq;
}
static void note_frame(void){
    static unsigned last;
    unsigned seq=frontiers_stage[5],tick=GetTickCount();
    volatile unsigned *row=frame_intervals.rows[(seq-1)%frame_slots];
    row[0]=seq;
    row[1]=frontiers_stage[6];
    row[2]=tick;row[3]=last?tick-last:0;last=tick;
    row[4]=frontiers_cost[7];row[5]=frame_counts.reads;
    row[6]=frame_counts.read_bytes;row[7]=frame_counts.read_ms;
    row[8]=frame_counts.gpu_wait_ms;row[9]=frame_counts.errors;
    for(unsigned i=0;i<17;i++)row[10+i]=scene_stats[i];
    row[27]=frame_counts.vblank_ms;row[28]=frame_counts.command_ms;
    __asm__ __volatile__("":::"memory");
    frame_intervals.complete=seq;
}
