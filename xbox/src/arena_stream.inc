// All file reads run on the game thread. Only the small audio ring and
// playback flag cross to the callback under the existing SDL audio lock.
struct ArenaStream {
    arena_media::Buffer *buffer;
    client::File movie;
    unsigned files,since;
    bool playing,requested;
    void stop(){
        if(playing){
            SDL_LockAudioDevice(device);playing=false;SDL_UnlockAudioDevice(device);
        }
        movie.close();
    }
    void close(){
        stop();
        std::free(buffer);buffer=nullptr;
        requested=false;files=0;
    }
    unsigned probe(){
        using namespace arena_media;
        close();
        if(!device)return 0;
        client::File f{};
        if(f.open(song)&&f.bytes==song_size)files=1;
        f.close();
        unsigned char h[24];
        if(f.open(ending)&&f.bytes==file_size&&f.read(0,h,sizeof h)&&valid(h)&&free_kib()>2048){
            if(void *p=std::malloc(sizeof(Buffer))){
                buffer=new(p)Buffer;
                files|=2;
            }
        }
        f.close();
        return files;
    }
    bool begin(unsigned now){
        using namespace arena_media;
        if(!buffer||playing||!movie.open(ending))return false;
        if(movie.bytes!=file_size||!movie.read(0,buffer->data,header)||!valid(buffer->data)){
            movie.close();return false;
        }
        buffer->start();since=now;
        return true;
    }
    bool frame(unsigned now,bool start){
        using namespace arena_media;
        if(start&&!playing){if(!begin(now))return false;}
        else if(!playing)return false;
        const unsigned elapsed=now-since;
        if(elapsed>=duration){stop();return false;}
        const unsigned index=elapsed*24/1000;
        if(index==buffer->shown)return true;
        // Grab only sound for any dropped picture that can still be heard.
        const unsigned limit=index>3?index-3:0;
        unsigned k=buffer->shown+1;
        if(k<limit)k=limit;
        for(;k<=index;++k){
            if(!movie.read(header+record*k,buffer->data,k==index?record:pcm)){
                stop();return false;
            }
            SDL_LockAudioDevice(device);
            if(k+3<frames)buffer->put(k+3,buffer->data);
            if(k==index){buffer->align(elapsed);playing=true;}
            SDL_UnlockAudioDevice(device);
        }
        buffer->shown=index;
        return true;
    }
} arena{};
