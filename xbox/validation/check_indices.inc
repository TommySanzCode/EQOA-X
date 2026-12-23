// This test models a two-object ring with one queued draw. After a wrap,
// the second old entry is still valid. Insert another large object before
// submitting it. The last two indices of the *new* object are reversed.
static void queued_indices_for(const unsigned slot[4]){
    unsigned capacity=fixed_capacity,lights=lighting.lights;
    assert(fixed_data&&!schedule.enabled);
    lighting.lights=0;
    clear_scenery();
    const unsigned first=stream_first(sizeof(LitVertex));
    gpu_next=first;
    verify(slot[1]);
    uint32_t oracle[I];
    assert(writes==I);
    memcpy(oracle,data,sizeof oracle);
    unsigned bytes=fixed_cursor;
    assert(bytes>0&&bytes*2<=capacity);
    clear_scenery();
    fixed_capacity=2*bytes;
    for(unsigned i=0;i<3;++i){
        draw.place=positions+slot[i];
        assert(prepare_scenery(&draw,matrices[slot[i]]));
    }
    assert(fixed_generation==2&&fixed_cursor==bytes);
    draw.place=positions+slot[1];
    gpu_next=first;
    writes=materials=0;
    schedule.enabled=1;
    assert(draw_scenery(&draw,matrices[slot[1]]));
    assert(fixed_cursor==bytes&&writes==0&&schedule.pieces==2);
    uint16_t old=model.ix[I-1],other=model.ix[I-2];
    assert(old!=other);
    model.ix[I-1]=other;model.ix[I-2]=old;
    draw.place=positions+slot[3];
    assert(prepare_scenery(&draw,matrices[slot[3]]));
    assert(fixed_generation==2&&fixed_cursor==2*bytes);
    model.ix[I-1]=old;model.ix[I-2]=other;
    video_world_done();
    assert(writes==I);
    unsigned wrong=0;
    for(unsigned i=0;i<I;++i)wrong+=(oracle[i]!=data[i]);
#ifdef EXPECT_OLD_INDEX_BUG
    assert(wrong==2&&oracle[I-1]==data[I-2]&&oracle[I-2]==data[I-1]);
    printf("06f regression reproduced. %u queued indices overwritten out of %u.\n",wrong,I);
#else
    assert(!wrong);
    printf("All %u queued indices survived the second allocation after wrap.\n",I);
#endif
    schedule.enabled=0;
    lighting.lights=lights;
    fixed_capacity=capacity;
    clear_scenery();
}
static void verify_queued_indices(void){
    // The two-entry ring requires four equal-sized allocations. Keep
    // the terrain and transformed prop cases independent.
    const unsigned terrain[]={0,3,6,9},props[]={1,2,4,5};
    queued_indices_for(props);
    queued_indices_for(terrain);
}
