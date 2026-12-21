#pragma once
#include "paths.hpp"
#include "readers.hpp"
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <cstdlib>
#ifdef XBOX
#include <xboxkrnl/xboxkrnl.h>
#endif
namespace eqoa_netcnf_files {
enum class IdentityKind:Word {Unspecified,NewXboxProfile,ImportedPs2};
struct Identity {IdentityKind kind=IdentityKind::Unspecified;bool supplied=false;std::uint8_t bytes[8]{};};
inline Identity new_xbox_identity(){
    Identity id;id.kind=IdentityKind::NewXboxProfile;id.supplied=true;
    const std::uint8_t marker[]={'E','Q','O','A','X','B','X','1'};std::memcpy(id.bytes,marker,8);return id;
}
// Inverse of the recovered decoder, used only to author new native profiles or
// test images. Imported PS2 profiles require their own explicit source identity.
inline bool encode_attachment(const std::uint8_t* plain,std::size_t bytes,const Identity& id,std::uint8_t* encoded,std::size_t capacity){
    if(!plain||!encoded||bytes>capacity||!id.supplied||id.kind==IdentityKind::Unspecified)return false;
    unsigned rotation=0;
    for(std::size_t at=0;at<bytes;){
        const auto value=id.bytes[rotation/3];const unsigned count=rotation%3==0?(value>>5)+1:rotation%3==1?((value>>2)&7)+1:(value&3)+1;
        const unsigned width=bytes-at>=2?16:8;const Word mask=width==16?0xffff:0xff;
        Word word=plain[at];if(width==16)word|=Word(plain[at+1])<<8;
        const auto shift=count%width;word=~(shift?((word<<shift)|(word>>(width-shift))):word)&mask;
        encoded[at]=static_cast<std::uint8_t>(word);if(width==16)encoded[at+1]=static_cast<std::uint8_t>(word>>8);
        at+=width/8;rotation=(rotation+1)%24;
    }
    return true;
}
enum class StoreFault:Word {None,InvalidRoot,UnsupportedDevice,InvalidPath,MissingIdentity,UnreleasedResource,InvalidHandle,NativeFailure,AddressRange};
class NativeStore {
public:
    NativeStore(Environment& env,Arena arena,const char* card_root,Identity identity,Lookup borrowed={},Word allocation_address=0x30000000)
        :env_(env),arena_(arena),identity_(identity),borrowed_(borrowed),allocation_address_(allocation_address){
        if(!card_root)return;
        std::size_t n=0;while(n<480&&card_root[n])++n;if(!n||n==480)return;
        bool nt=n>=8;const char prefix[]="\\device\\";
        for(unsigned i=0;nt&&i<8;++i){char c=card_root[i];if(c>='A'&&c<='Z')c=static_cast<char>(c+'a'-'A');nt=c==prefix[i];}
        const bool drive=n>=3&&((card_root[0]>='A'&&card_root[0]<='Z')||(card_root[0]>='a'&&card_root[0]<='z'))&&card_root[1]==':'&&(card_root[2]=='/'||card_root[2]=='\\');
        if(!nt&&!drive)return;
        for(std::size_t at=0;at<n;){std::size_t end=at;while(end<n&&card_root[end]!='/'&&card_root[end]!='\\')++end;if((end-at==1&&card_root[at]=='.')||(end-at==2&&card_root[at]=='.'&&card_root[at+1]=='.'))return;at=end+1;}
        std::memcpy(root_,card_root,n);root_[n]=0;valid_=true;
    }
    ~NativeStore(){if(file_open_||memory_.data||locked_)std::abort();}
    NativeStore(const NativeStore&)=delete;NativeStore& operator=(const NativeStore&)=delete;
    StoreFault fault()const{return fault_;}Word native_error()const{return error_;}
    bool owns_file()const{return file_open_;}bool owns_memory()const{return memory_.data!=nullptr;}bool owns_lock()const{return locked_;}
    Buffer held_buffer(Word address)const{return memory_.address==address?memory_:Buffer{};}
    bool native_path(Word address,char* out,std::size_t capacity){
        if(!valid_)return fail(StoreFault::InvalidRoot);
        Text text;if(!lookup(env_,arena_,address,borrowed_,text))return fail(StoreFault::InvalidPath);
        std::size_t size;if(!text_size(text,size))return fail(StoreFault::InvalidPath);
        if(size<4||std::memcmp(text.data,"mc0:",4)!=0)return fail(StoreFault::UnsupportedDevice);
        std::size_t at=4;while(at<size&&(text.data[at]=='/'||text.data[at]=='\\'))++at;
        if(at==size)return fail(StoreFault::InvalidPath);
        for(std::size_t start=at;start<size;){
            std::size_t end=start;while(end<size&&text.data[end]!='/'&&text.data[end]!='\\')++end;
            if(! (end-start)||end-start>42||(end-start==1&&text.data[start]=='.')||(end-start==2&&text.data[start]=='.'&&text.data[start+1]=='.'))return fail(StoreFault::InvalidPath);
            for(std::size_t i=start;i<end;++i)if(text.data[i]<0x20||text.data[i]==':'||text.data[i]=='"'||text.data[i]=='*'||text.data[i]=='?'||text.data[i]=='<'||text.data[i]=='>'||text.data[i]=='|')return fail(StoreFault::InvalidPath);
            start=end+1;
        }
        const auto root_size=std::strlen(root_);if(!out||root_size+1+size-at+1>capacity)return fail(StoreFault::InvalidPath);
        std::memcpy(out,root_,root_size);std::size_t pos=root_size;if(pos&&out[pos-1]!='/'&&out[pos-1]!='\\')out[pos++]='\\';
        for(;at<size;++at)out[pos++]=text.data[at]=='/'?'\\':static_cast<char>(text.data[at]);
        out[pos]=0;return true;
    }
    FileServices services(){
        FileServices s;s.user=this;
        s.identity=[](void* p,std::uint8_t* out,Word& result,Word& status){auto& n=*static_cast<NativeStore*>(p);if(!n.identity_.supplied||n.identity_.kind==IdentityKind::Unspecified)return n.fail(StoreFault::MissingIdentity);std::memcpy(out,n.identity_.bytes,8);result=1;status=0;return true;};
        s.open=[](void* p,Word path,Word flags,Word& result){auto& n=*static_cast<NativeStore*>(p);if(n.file_open_)return n.fail(StoreFault::UnreleasedResource);if(flags!=1)return n.fail(StoreFault::InvalidPath);char native[1536];if(!n.native_path(path,native,sizeof(native)))return false;
#ifdef XBOX
            ANSI_STRING name{};OBJECT_ATTRIBUTES attributes{};IO_STATUS_BLOCK io{};RtlInitAnsiString(&name,native);InitializeObjectAttributes(&attributes,&name,OBJ_CASE_INSENSITIVE,nullptr,nullptr);
            const auto status=NtCreateFile(&n.file_,GENERIC_READ|FILE_READ_ATTRIBUTES|SYNCHRONIZE,&attributes,&io,nullptr,FILE_ATTRIBUTE_NORMAL,FILE_SHARE_READ,FILE_OPEN,FILE_NON_DIRECTORY_FILE|FILE_SYNCHRONOUS_IO_NONALERT);
            if(!NT_SUCCESS(status)){n.error_=RtlNtStatusToDosError(status);n.file_=INVALID_HANDLE_VALUE;result=0xffffffffu;n.fault_=StoreFault::NativeFailure;return true;}
#else
            n.file_=CreateFileA(native,GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
            if(n.file_==INVALID_HANDLE_VALUE){n.error_=GetLastError();result=0xffffffffu;n.fault_=StoreFault::NativeFailure;return true;}
#endif
            n.file_open_=true;result=1;return true;};
        s.seek=[](void* p,Word file,Word offset,Word origin,Word& result){auto& n=*static_cast<NativeStore*>(p);if(file!=1||!n.file_open_||offset||!(origin==0||origin==2))return n.fail(StoreFault::InvalidHandle);LONG high=0;SetLastError(0);const auto value=SetFilePointer(n.file_,0,&high,origin==2?FILE_END:FILE_BEGIN);const auto error=GetLastError();if(value==INVALID_SET_FILE_POINTER&&error){n.error_=error;result=0xffffffffu;n.fault_=StoreFault::NativeFailure;return true;}if(high||value&0x80000000u)return n.fail(StoreFault::AddressRange);result=value;return true;};
        s.acquire=[](void* p,Word& saved){auto& n=*static_cast<NativeStore*>(p);if(n.locked_)return n.fail(StoreFault::UnreleasedResource);n.locked_=true;saved=1;return true;};
        s.allocate=[](void* p,Word size,Buffer& out){auto& n=*static_cast<NativeStore*>(p);if(!n.locked_||n.memory_.data)return n.fail(StoreFault::UnreleasedResource);if(!size||size>1024*1024+1||n.allocation_address_>0xffffffffu-size)return n.fail(StoreFault::AddressRange);auto* data=static_cast<std::uint8_t*>(std::malloc(size));if(!data){out={};n.error_=ERROR_NOT_ENOUGH_MEMORY;return true;}out=n.memory_={data,size,n.allocation_address_};return true;};
        s.release=[](void* p,Word saved){auto& n=*static_cast<NativeStore*>(p);if(!n.locked_||saved!=1)return n.fail(StoreFault::UnreleasedResource);n.locked_=false;return true;};
        s.read=[](void* p,Word file,Buffer out,Word offset,Word wanted,Word& result){auto& n=*static_cast<NativeStore*>(p);if(!n.file_open_||file!=1||out.data!=n.memory_.data||out.address!=n.memory_.address||offset>n.memory_.capacity||wanted>n.memory_.capacity-offset)return n.fail(StoreFault::InvalidHandle);DWORD got=0;if(!ReadFile(n.file_,out.data+offset,wanted,&got,nullptr)){n.error_=GetLastError();n.fault_=StoreFault::NativeFailure;result=0xffffffffu;return true;}result=got;return true;};
        s.free=[](void* p,Buffer out){auto& n=*static_cast<NativeStore*>(p);if(!n.locked_||!n.memory_.data||out.data!=n.memory_.data||out.address!=n.memory_.address)return n.fail(StoreFault::UnreleasedResource);std::free(n.memory_.data);n.memory_={};return true;};
        s.close=[](void* p,Word file,Word& result){auto& n=*static_cast<NativeStore*>(p);if(file!=1||!n.file_open_)return n.fail(StoreFault::InvalidHandle);if(!CloseHandle(n.file_)){n.error_=GetLastError();n.fault_=StoreFault::NativeFailure;result=0xffffffffu;return true;}n.file_=INVALID_HANDLE_VALUE;n.file_open_=false;result=0;return true;};
        return s;
    }
private:
    bool fail(StoreFault fault){if(fault_==StoreFault::None)fault_=fault;return false;}
    Environment& env_;Arena arena_;Identity identity_;Lookup borrowed_;Word allocation_address_;
    char root_[512]{};bool valid_=false,file_open_=false,locked_=false;HANDLE file_=INVALID_HANDLE_VALUE;Buffer memory_{};StoreFault fault_=StoreFault::None;Word error_=0;
};
}
