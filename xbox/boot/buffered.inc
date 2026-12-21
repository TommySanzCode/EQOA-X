// Only one movie stream is active. Use static storage, not the kernel stack.
// Reset the cursor on the first read of every new playback, including replay.
int read_file(void* p,std::uint8_t* data,unsigned size) {
    alignas(64) static std::uint8_t cache[65536];
    static unsigned cursor,limit;
    const auto* c=static_cast<Context*>(p);
    if(!c->read_seen)cursor=limit=0;
    if(!size)return 0;
    if(cursor==limit){
        const int count=read_disc(p,cache,sizeof(cache));
        if(count<=0)return count;
        if(unsigned(count)>sizeof(cache))return -1;
        cursor=0;
        limit=unsigned(count);
    }
    const auto take=size<limit-cursor?size:limit-cursor;
    std::memcpy(data,cache+cursor,take);
    cursor+=take;
    return int(take);
}
