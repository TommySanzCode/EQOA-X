// Compare the exact source order and contents against the exhaustive path.
// Force the same overflow fallback that would run in a very dense region.
namespace region {
int check_selections(const char *path){
    check_visibility();
    static Triangle fast[32767],full[32767];
    unsigned world_id,worlds=0,views=0,casts=0,triangles=0;
    uint64_t all=0,filtered=0,display=0,possible=0;
    unsigned fallback=0,close_checks=0;
    float eye[3];
    FILE *in=fopen(path,"rb");
    assert(in);
    while(fread(&world_id,4,1,in)){
        assert(fread(eye,12,1,in));
        assert(media_open_world(world_id,eye));
        ++views;worlds|=1u<<world_id;
        for(int step=-5;step<=5;++step){
            float x=eye[0]+step*1.85f,y=eye[1],z=eye[2]+step*.69f;
            const float pos[]={x,y,z};
            const float far_plane=step==0?900.f:step<0?207.f:225.f;
            prepare_scenery(pos,far_plane);
            const auto *music=media_music(pos);
            bool prev=music_regions.overflow;
            music_regions.overflow=true;
            assert(music==media_music(pos));
            music_regions.overflow=prev;
            for(unsigned i=0;i<active_count;i++){
                const auto &part=*order[i];
                const auto &info=listing[part.zone];
                Selection subset=scenery.range(i,info.count);
                unsigned row=subset.first;
                possible+=info.count;display+=subset.end-subset.first;
                for(unsigned k=0;k<info.count;k++){
                    const Place &p=part.places[k];
                    bool candidate=row<subset.end&&subset.id(row)==k;
                    if(candidate)++row;
                    else assert(p.kind!=0xb100&&distance(part.objects[k].bounds,pos)>far_plane*far_plane);
                }
                assert(row==subset.end);
            }
            auto cast=[&](Triangle *out,size_t capacity){
                return select(x,y+2,z,x+1,y-4,z-.625f,.32f,out,capacity,step&1);
            };
            size_t n=cast(fast,32767);
            assert(n<=32767);
            ++casts;triangles+=unsigned(n);
            for(unsigned i=0;i<active_count;i++){
                unsigned count=listing[order[i]->zone].count;
                Selection subset=sweep.range(i,count);
                all+=count;filtered+=subset.end-subset.first;
            }
            bool overflow=sweep.overflow;
            if(overflow)++fallback;
            sweep.overflow=true;
            assert(n==cast(full,32767));
            sweep.overflow=overflow;
            for(unsigned j=0;j<n;j++){
                const auto &a=fast[j],&b=full[j];
                assert(!memcmp(&a.a,&b.a,sizeof a.a)&&!memcmp(&a.b,&b.b,sizeof a.b)&&!memcmp(&a.c,&b.c,sizeof a.c));
                assert(a.tag==b.tag&&a.ordinal==b.ordinal&&a.strip==b.strip);
            }
            if(n)assert(cast(fast,n-1)==~size_t(0));
            // Change the query within and just beyond the cached patch.
            // Interleave player and camera queries, including undersized
            // outputs, and compare each one to the full implementation.
            for(int q=0;q<10;q++){
                auto compare=[&](Triangle *out,size_t cap){
                    float dx=.231f*q,dy=(q%4)*.039f;
                    return select(x+dx,y+2+dy,z,x+dx+.75f,y-4+dy,z-.6f,.24f,out,cap,q&1);
                };
                size_t m=compare(fast,32767);
                assert(m<=32767);
                const bool saved=sweep.overflow;
                sweep.overflow=true;
                assert(m==compare(full,32767));
                sweep.overflow=saved;
                for(unsigned j=0;j<m;j++){
                    const auto &a=fast[j],&b=full[j];
                    assert(!memcmp(&a.a,&b.a,sizeof a.a)&&!memcmp(&a.b,&b.b,sizeof a.b)&&!memcmp(&a.c,&b.c,sizeof a.c));
                    assert(a.tag==b.tag&&a.ordinal==b.ordinal&&a.strip==b.strip);
                }
                ++close_checks;
            }
        }
        Nearby<1> small{};
        small.prepare(Bounds{},0,[](const Part&,unsigned,const Bounds&){return true;});
        if(small.overflow)assert(!small.range(0,listing[order[0]->zone].count).indices);
    }
    fclose(in);
    assert(views==251&&worlds==63&&triangles&&filtered<all&&display<possible);
    assert(close_checks==10*casts&&patch_hits&&patch_fills&&patch_saved>patch_visited);
    printf("%u nearby checks, %u patch hits, %u fills, %u overflow fallbacks, %zu bytes. Tested %llu of %llu face slots on hits.\n",
           close_checks,patch_hits,patch_fills,patch_overflows,sizeof patches,patch_visited,patch_saved);
    printf("%u cameras, %u casts, %u ordered triangles matched. %u oversized shortlists.\n",views,casts,triangles,fallback);
    printf("Placement visits before final checks, collision %llu/%llu, display %llu/%llu. Tables %zu bytes.\n",
           (unsigned long long)filtered,(unsigned long long)all,(unsigned long long)display,(unsigned long long)possible,
           sizeof scenery+sizeof sweep+sizeof music_regions);
    return 0;
}
}
