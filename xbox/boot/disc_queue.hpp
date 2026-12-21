#pragma once
#include <windows.h>
#include <cstring>
#include <cstdint>

// One reader for EQOA.PSS. No decoder or presentation state crosses threads.
// Every slot is owned by exactly one side until the corresponding semaphore
// is released. Data is read from a single sequential file handle.
namespace frontiers {
struct DiscQueue {
    static constexpr unsigned size=65536,slots=32,prime=12;
    using Read=int(*)(void*,std::uint8_t*,unsigned);
    HANDLE empty,full,ready,worker;
    volatile LONG closing;
    unsigned pos,head,read_count,blocked,max_read_ms;
    bool acquired;
    int count[slots];
    Read source;
    void* context;
    alignas(64) std::uint8_t bytes[slots][size];

    static DWORD WINAPI fill(void* data){
        auto& q=*static_cast<DiscQueue*>(data);
        unsigned tail=0;
        for(;;){
            if(WaitForSingleObject(q.empty,INFINITE)!=WAIT_OBJECT_0)break;
            if(InterlockedCompareExchange(&q.closing,0,0))break;
            const DWORD t=GetTickCount();
            int n=q.source(q.context,q.bytes[tail],size);
            unsigned elapsed=GetTickCount()-t;
            if(elapsed>q.max_read_ms)q.max_read_ms=elapsed;
            if(n>int(size))n=-1;
            q.count[tail]=n;
            ++q.read_count;
            if(!ReleaseSemaphore(q.full,1,nullptr))break;
            if(q.read_count==prime||n<=0)SetEvent(q.ready);
            if(n<=0)return 0;
            tail=(tail+1)%slots;
        }
        SetEvent(q.ready);
        return 0;
    }
    bool start(Read reader,void* opaque){
        if(worker || !reader)return false;
        source=reader;context=opaque;
        pos=head=read_count=blocked=max_read_ms=0;
        closing=0;
        acquired=false;
        // The extra empty token is reserved for a stop while the ring is full.
        empty=CreateSemaphore(nullptr,slots,slots+1,nullptr);
        full=CreateSemaphore(nullptr,0,slots,nullptr);
        ready=CreateEvent(nullptr,TRUE,FALSE,nullptr);
        if(empty&&full&&ready)worker=CreateThread(nullptr,65536,fill,this,0,nullptr);
        if(!worker){stop();return false;}
        WaitForSingleObject(ready,3000);
        return true;
    }
    int read(std::uint8_t* out,unsigned length){
        if(!length)return 0;
        if(!acquired){
            if(WaitForSingleObject(full,0)!=WAIT_OBJECT_0){
                ++blocked;
                if(WaitForSingleObject(full,10000)!=WAIT_OBJECT_0)return -1;
            }
            acquired=true;
            pos=0;
        }
        if(count[head]<=0)return count[head];
        const unsigned left=unsigned(count[head])-pos;
        const unsigned n=length<left?length:left;
        std::memcpy(out,bytes[head]+pos,n);
        pos+=n;
        if(n==left){
            acquired=false;
            head=(head+1)%slots;
            if(!ReleaseSemaphore(empty,1,nullptr))return -1;
        }
        return int(n);
    }
    void stop(){
        if(worker){
            InterlockedExchange(&closing,1);
            ReleaseSemaphore(empty,1,nullptr);
            // The file and reader context must outlive any pending ReadFile.
            WaitForSingleObject(worker,INFINITE);
            CloseHandle(worker);
            worker=nullptr;
        }
        if(ready)CloseHandle(ready);
        if(full)CloseHandle(full);
        if(empty)CloseHandle(empty);
        ready=full=empty=nullptr;
    }
};
}
