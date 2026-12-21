// The worker owns the sequential disc handle while active. No call to the
// logger, decoder, audio device, or UI runs from this thread.
frontiers::DiscQueue disc_queue{};
int read_worker(void* p,std::uint8_t* data,unsigned size) {
    DWORD n=0;
    if(!ReadFile(static_cast<Context*>(p)->file,data,size,&n,nullptr))return -1;
    return int(n);
}
int read_file(void* p,std::uint8_t* data,unsigned size) {
    if(!disc_queue.worker)return read_sync(p,data,size);
    return disc_queue.read(data,size);
}
