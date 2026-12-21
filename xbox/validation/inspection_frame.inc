// Only for the offline, still 3D fixture. Copy the completed field without
// the blank HUD before swapping targets. Sequence words guard half reads.
struct InspectionFrame {
    volatile unsigned begin;
    unsigned scene;
    uint32_t pixels[480][640];
    volatile unsigned end;
};
struct InspectionFrame inspection_pixels;
void inspect_frame(unsigned scene){
    video_wait();
    static unsigned revision;
    struct InspectionFrame *dest=&inspection_pixels;
    dest->begin=++revision;
    dest->scene=scene;
    const uint8_t *row=pb_back_buffer();
    unsigned pitch=pb_back_buffer_pitch();
    for(unsigned y=0;y<480;y++,row+=pitch)memcpy(dest->pixels[y],row,640*4);
    __asm__ __volatile__("" ::: "memory");
    dest->end=revision;
}
