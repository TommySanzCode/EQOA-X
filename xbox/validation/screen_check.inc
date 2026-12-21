// Diagnostic only. Never read the write-combined frame buffer during play.
// Compare 640 x 480 RGB, excluding unused alpha. The screen fingerprint and
// count of pixels differing from (0,0) diagnose blank or changed images.
unsigned survey_failures[3];
unsigned screen_check(unsigned *variation){
    // Commit even a partial 128-word batch before checking the GPU.
    // Normal play does this in video_end, after this test-only readback.
    field_flush();
    while(pb_busy()){}
    const uint32_t *p=pb_back_buffer();
    unsigned stride=pb_back_buffer_pitch()/4;
    uint32_t h=2166136261u,first=p[0]&0xffffff,n=0;
    for(unsigned y=0;y<480;y++,p+=stride){
        for(unsigned x=0;x<640;x++){
            uint32_t value=p[x]&0xffffff;
            n+=value!=first;
            h=(h^value)*16777619u;
        }
    }
    *variation=n;
    return h;
}
