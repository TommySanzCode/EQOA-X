// Lab only. Each arm occupies each position in a cycle and follows each
// other arm once within its four blocks. Charge the subsequent presentation
// wait to the work that filled the corresponding framebuffer.
volatile unsigned world_trial[1+4*16];
static unsigned arm,prev_arm,world_seq,arm_start,totals[4][16];
static void world_start(void){
    static const unsigned char order[]={0,1,3,2,1,2,0,3,2,3,1,0,3,0,2,1};
    unsigned now=GetTickCount();
    if(world_seq){
        totals[prev_arm][0]++;
        totals[prev_arm][1]+=now-arm_start;
        totals[prev_arm][2]+=frame_counts.command_ms;
        totals[prev_arm][3]+=frame_counts.vblank_ms;
    }
    arm=order[world_seq++&15];prev_arm=arm;
    arm_start=now;
}
static void world_end(void){
    unsigned *v=totals[arm];
    v[4]++;
    v[5]+=GetTickCount()-arm_start;
    v[6]+=scene_stats[4];
    v[7]+=scene_stats[5];
    v[8]+=measures[PROF_LIGHT_MS];
    v[9]+=measures[PROF_DRAW_MS];
    v[10]+=measures[PROF_CACHE_MS];
    v[11]+=measures[PROF_STATIC];
    v[12]+=measures[PROF_LOCAL];
    v[13]+=measures[PROF_NEW];
    v[14]+=scene_stats[13];
    v[15]+=measures[PROF_NEAR];
    world_trial[0]=0;
    for(unsigned k=0;k<4;k++)for(unsigned i=0;i<16;i++)
        world_trial[1+16*k+i]=totals[k][i];
    world_trial[0]=0x31544c57;
}
