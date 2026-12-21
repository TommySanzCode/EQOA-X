#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>
namespace eqoa_netcnf_files {
using Word=std::uint32_t;
enum class ReaderBoundary:Word {None,AlreadyStarted,MissingService,ServiceFailure,Storage,SizeLimit,ShortIdentityRead,CloseFailure,Reentrant};
enum class Action:Word {None,Identity,Open,SeekEnd,SeekStart,Acquire,Allocate,Release,Read,Free,Close};
struct Buffer {std::uint8_t* data=nullptr;std::size_t capacity=0;Word address=0;};
struct ReaderResult {ReaderBoundary boundary=ReaderBoundary::None;Action action=Action::None;Word value=0,output=0;};
struct FileServices {
    void* user=nullptr;
    // False means no completed effect. Original ordinary errors use negative
    // result words. Reads write only their reported successful byte count.
    bool(*identity)(void*,std::uint8_t*,Word& result,Word& status)=nullptr;
    bool(*open)(void*,Word path,Word flags,Word& result)=nullptr;
    bool(*seek)(void*,Word file,Word offset,Word origin,Word& result)=nullptr;
    bool(*acquire)(void*,Word& saved)=nullptr;
    bool(*allocate)(void*,Word bytes,Buffer&)=nullptr;
    bool(*release)(void*,Word saved)=nullptr;
    bool(*read)(void*,Word file,Buffer,Word offset,Word requested,Word& result)=nullptr;
    bool(*free)(void*,Buffer)=nullptr;
    // A negative close result leaves the native handle owned for explicit retry.
    bool(*close)(void*,Word file,Word& result)=nullptr;
};
struct ReaderWork {
    bool started=false,busy=false,finished=false,owns_file=false,owns_buffer=false,owns_lock=false;
    Word file=0,saved_lock=0,size=0,offset=0,rotation=0;
    Buffer buffer{};
    std::uint8_t identity_bytes[8]{},rotations[24]{};
    ReaderResult result{};
};
inline bool negative(Word value){return (value&0x80000000u)!=0;}
inline Word ordinary_error(Word value,Word fallback){return value==0xfffffffbu?0xffffffeeu:fallback;}
inline ReaderResult stop_reader(ReaderWork& w,ReaderBoundary boundary,Action action){
    if(w.result.boundary==ReaderBoundary::None){w.result.boundary=boundary;w.result.action=action;}
    return w.result;
}
namespace reader_detail {
inline bool acquire(const FileServices& s,ReaderWork& w){
    if(w.owns_lock)return true;
    if(!s.acquire){stop_reader(w,ReaderBoundary::MissingService,Action::Acquire);return false;}
    if(!s.acquire(s.user,w.saved_lock)){stop_reader(w,ReaderBoundary::ServiceFailure,Action::Acquire);return false;}
    w.owns_lock=true;return true;
}
inline bool release(const FileServices& s,ReaderWork& w){
    if(!w.owns_lock)return true;
    if(!s.release){stop_reader(w,ReaderBoundary::MissingService,Action::Release);return false;}
    if(!s.release(s.user,w.saved_lock)){stop_reader(w,ReaderBoundary::ServiceFailure,Action::Release);return false;}
    w.owns_lock=false;return true;
}
inline bool close(const FileServices& s,ReaderWork& w){
    if(!w.owns_file)return true;
    if(!s.close){stop_reader(w,ReaderBoundary::MissingService,Action::Close);return false;}
    Word returned=0;
    if(!s.close(s.user,w.file,returned)){stop_reader(w,ReaderBoundary::ServiceFailure,Action::Close);return false;}
    if(negative(returned)){stop_reader(w,ReaderBoundary::CloseFailure,Action::Close);return false;}
    w.owns_file=false;return true;
}
inline bool discard(const FileServices& s,ReaderWork& w){
    if(w.owns_buffer){
        if(!acquire(s,w))return false;
        if(!s.free){stop_reader(w,ReaderBoundary::MissingService,Action::Free);return false;}
        if(!s.free(s.user,w.buffer)){stop_reader(w,ReaderBoundary::ServiceFailure,Action::Free);return false;}
        w.owns_buffer=false;w.buffer.data=nullptr;w.buffer.capacity=0;
    }
    return release(s,w);
}
inline bool seek(const FileServices& s,ReaderWork& w,Word origin,Word& value){
    const Action action=origin?Action::SeekEnd:Action::SeekStart;
    if(!s.seek){stop_reader(w,ReaderBoundary::MissingService,action);return false;}
    if(!s.seek(s.user,w.file,0,origin,value)){stop_reader(w,ReaderBoundary::ServiceFailure,action);return false;}
    return true;
}
inline Word rotate(Word value,unsigned count,unsigned width){
    const Word mask=width==8?0xffu:0xffffu;value&=mask;count%=width;
    return count?((value>>count)|(value<<(width-count)))&mask:value;
}
}
// Native rollback retains the first failure and retries only unfinished owned
// operations. Call it before releasing the workspace after a native boundary.
inline ReaderResult cleanup_reader(const FileServices& s,ReaderWork& w){
    if(w.busy)return {ReaderBoundary::Reentrant,Action::None,w.result.value,w.result.output};
    w.busy=true;
    const bool done=reader_detail::discard(s,w)&&reader_detail::close(s,w);
    w.busy=false;if(done)w.finished=true;
    return w.result;
}
// Original 1118/1250 and cb0. The size cap and strict identity short-read stop
// are named native ownership boundaries, not recovered original error results.
inline ReaderResult read_file(Word path,bool identity,const FileServices& s,ReaderWork& w){
    if(w.busy)return {ReaderBoundary::Reentrant,Action::None,w.result.value,w.result.output};
    if(w.started)return {ReaderBoundary::AlreadyStarted,Action::None,w.result.value,w.result.output};
    w.started=true;w.busy=true;
    auto finish=[&]()->ReaderResult{w.busy=false;if(!w.owns_file&&!w.owns_lock)w.finished=true;return w.result;};
    if(identity){
        if(!s.identity){stop_reader(w,ReaderBoundary::MissingService,Action::Identity);return finish();}
        Word returned=0,status=0;
        if(!s.identity(s.user,w.identity_bytes,returned,status)){stop_reader(w,ReaderBoundary::ServiceFailure,Action::Identity);return finish();}
        if(returned!=1||status){w.result.value=0xfffffff3u;return finish();}
        for(unsigned i=0;i<8;++i){w.rotations[3*i]=static_cast<std::uint8_t>((w.identity_bytes[i]>>5)+1);w.rotations[3*i+1]=static_cast<std::uint8_t>(((w.identity_bytes[i]>>2)&7)+1);w.rotations[3*i+2]=static_cast<std::uint8_t>((w.identity_bytes[i]&3)+1);}
    }
    if(!s.open){stop_reader(w,ReaderBoundary::MissingService,Action::Open);return finish();}
    Word returned=0;
    if(!s.open(s.user,path,1,returned)){stop_reader(w,ReaderBoundary::ServiceFailure,Action::Open);return finish();}
    if(negative(returned)){w.result.value=ordinary_error(returned,0xfffffffdu);return finish();}
    w.file=returned;w.owns_file=true;
    if(!reader_detail::seek(s,w,2,returned))return finish();
    if(negative(returned)){w.result.value=ordinary_error(returned,0xfffffffau);reader_detail::close(s,w);return finish();}
    w.size=returned;
    if(!reader_detail::seek(s,w,0,returned))return finish();
    if(negative(returned)){w.result.value=ordinary_error(returned,0xfffffffau);reader_detail::close(s,w);return finish();}
    if(w.size>1024*1024){stop_reader(w,ReaderBoundary::SizeLimit,Action::Allocate);return finish();}
    if(!reader_detail::acquire(s,w))return finish();
    if(!s.allocate){stop_reader(w,ReaderBoundary::MissingService,Action::Allocate);return finish();}
    if(!s.allocate(s.user,w.size+1,w.buffer)){stop_reader(w,ReaderBoundary::ServiceFailure,Action::Allocate);return finish();}
    w.result.output=w.buffer.address;w.owns_buffer=w.buffer.address!=0;
    if(!reader_detail::release(s,w))return finish();
    if(!w.buffer.address){w.result.value=0xfffffffeu;reader_detail::close(s,w);return finish();}
    if(!w.buffer.data||w.buffer.capacity<w.size+1||w.buffer.capacity>0xffffffffu||w.buffer.address>0xffffffffu-w.buffer.capacity){stop_reader(w,ReaderBoundary::Storage,Action::Allocate);return finish();}
    if(!identity){
        if(!s.read){stop_reader(w,ReaderBoundary::MissingService,Action::Read);return finish();}
        if(!s.read(s.user,w.file,w.buffer,0,w.size,returned)){stop_reader(w,ReaderBoundary::ServiceFailure,Action::Read);return finish();}
        if(negative(returned)){w.result.value=ordinary_error(returned,0xfffffffcu);if(reader_detail::discard(s,w))reader_detail::close(s,w);return finish();}
        if(returned>w.size){stop_reader(w,ReaderBoundary::Storage,Action::Read);return finish();}
        w.offset=returned;w.buffer.data[returned]=0;w.result.value=returned;
    }else{
        while(w.offset<w.size){
            if(!s.read){stop_reader(w,ReaderBoundary::MissingService,Action::Read);return finish();}
            const Word wanted=w.size-w.offset>=2?2:1;
            if(!s.read(s.user,w.file,w.buffer,w.offset,wanted,returned)){stop_reader(w,ReaderBoundary::ServiceFailure,Action::Read);return finish();}
            if(negative(returned)){w.result.value=ordinary_error(returned,0xfffffffcu);if(reader_detail::discard(s,w))reader_detail::close(s,w);return finish();}
            if(returned!=wanted){stop_reader(w,returned<wanted?ReaderBoundary::ShortIdentityRead:ReaderBoundary::Storage,Action::Read);return finish();}
            if(wanted==2){Word value=Word(w.buffer.data[w.offset])|(Word(w.buffer.data[w.offset+1])<<8);value=reader_detail::rotate(~value,w.rotations[w.rotation],16);w.buffer.data[w.offset]=static_cast<std::uint8_t>(value);w.buffer.data[w.offset+1]=static_cast<std::uint8_t>(value>>8);}
            else w.buffer.data[w.offset]=static_cast<std::uint8_t>(reader_detail::rotate(~Word(w.buffer.data[w.offset]),w.rotations[w.rotation],8));
            w.rotation=(w.rotation+1)%24;w.offset+=wanted;
        }
        w.buffer.data[w.size]=0;w.result.value=w.size;
    }
    reader_detail::close(s,w);return finish();
}
inline bool take_buffer(ReaderWork& w,Buffer& out){
    if(!w.finished||w.result.boundary!=ReaderBoundary::None||negative(w.result.value)||!w.owns_buffer||w.owns_file||w.owns_lock)return false;
    out=w.buffer;w.owns_buffer=false;w.buffer={};return true;
}
}
