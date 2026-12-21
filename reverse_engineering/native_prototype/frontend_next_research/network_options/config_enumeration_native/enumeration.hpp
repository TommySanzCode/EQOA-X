#pragma once
#include "../config_profiles_native/index.hpp"
namespace eqoa_eznetcnf {
using Word=std::uint32_t;using Text=eqoa_netcnf_files::Text;using Buffer=eqoa_netcnf_files::Buffer;
enum class Boundary:Word {None,AlreadyStarted,Reentrant,Storage,CountService,CountRange,LockService,AllocationService,ListService,ClassificationService,NumericRange,ProfileService,SlotRange,MissingInterface,MissingLabel,PublishService,DiagnosticService,CleanupService};
enum class Diagnostic:Word {Location=1,CountError,AllocationError,LengthLimit};
struct Result{Boundary boundary=Boundary::None;Word value=0;};
struct Profile {Word read_errors=0,attachment_type=0;bool has_interface=false,has_attachment=false;std::uint8_t connect=0;Text device_reference{},network_reference{};};
struct Services {
    void* user=nullptr;
    bool(*count)(void*,Text,unsigned,Word&)=nullptr;
    bool(*list)(void*,Text,unsigned,Buffer,Word&)=nullptr;
    bool(*acquire)(void*,Word&)=nullptr;
    bool(*allocate)(void*,Word,Buffer&)=nullptr;
    bool(*release)(void*,Word)=nullptr;
    bool(*free)(void*,Buffer)=nullptr;
    bool(*classification)(void*,int,Word&)=nullptr;
    bool(*profile)(void*,Text,Text,Profile&,Word&)=nullptr;
    bool(*publish)(void*,Buffer,Word)=nullptr;
    bool(*diagnostic)(void*,Diagnostic,Word,Word)=nullptr;
};
struct Work {bool started=false,busy=false,owns_records=false,owns_output=false,owns_lock=false,cleanup_pending=false;Word saved=0;Buffer records{},output{};Result result{};};
inline void word(Buffer b,std::size_t at,Word value){std::memcpy(b.data+at,&value,4);}
inline Word word(Buffer b,std::size_t at){Word value;std::memcpy(&value,b.data+at,4);return value;}
inline Result stop(Work& w,Boundary boundary){if(w.result.boundary==Boundary::None)w.result.boundary=boundary;w.busy=false;return w.result;}
inline bool acquire(const Services& s,Work& w){if(w.owns_lock)return true;if(!s.acquire||!s.acquire(s.user,w.saved)){stop(w,Boundary::LockService);return false;}w.owns_lock=true;return true;}
inline bool release(const Services& s,Work& w){if(!w.owns_lock)return true;if(!s.release||!s.release(s.user,w.saved)){stop(w,Boundary::LockService);return false;}w.owns_lock=false;return true;}
// Retry only retained operations, preserving the first stop and never publishing
// from cleanup. Caller retains Work until every owned allocation is released.
inline bool cleanup(const Services& s,Work& w){
    if(w.busy)return false;
    if(!w.cleanup_pending&&!w.owns_records&&!w.owns_output&&!w.owns_lock)return true;
    w.busy=true;
    if(!acquire(s,w)){w.busy=false;return false;}
    if(w.owns_records){if(!s.free||!s.free(s.user,w.records)){stop(w,Boundary::CleanupService);return false;}w.owns_records=false;}
    if(w.owns_output){if(!s.free||!s.free(s.user,w.output)){stop(w,Boundary::CleanupService);return false;}w.owns_output=false;}
    const bool done=release(s,w);if(done)w.cleanup_pending=false;w.busy=false;return done;
}
inline bool valid(Buffer b,std::size_t bytes){return b.data&&b.address&&!(b.address&3)&&b.capacity>=bytes&&b.capacity<=0xffffffffu&&b.address<=0xffffffffu-b.capacity;}
inline bool diagnostic(const Services& s,Work& w,Diagnostic kind,Word a=0,Word b=0){if(!s.diagnostic||!s.diagnostic(s.user,kind,a,b)){stop(w,Boundary::DiagnosticService);return false;}return true;}
inline bool copy31(Buffer output,std::size_t at,Text source){
    std::size_t bytes;if(!eqoa_netcnf_files::text_size(source,bytes))return false;
    const auto count=bytes<31?bytes:31;std::memcpy(output.data+at,source.data,count);if(count<31)std::memset(output.data+at+count,0,31-count);return true;
}
inline bool label(Buffer records,std::size_t at,Word count,Text reference,Text& found){
    std::size_t n;if(!eqoa_netcnf_files::text_size(reference,n))return false;
    for(Word i=0;i<count;++i){const std::size_t offset=at+std::size_t(i)*0x208;Text filename{records.data+offset+8,256,records.address+static_cast<Word>(offset)+8};std::size_t length;
        if(!eqoa_netcnf_files::text_size(filename,length))return false;
        if(n==length&&std::memcmp(filename.data,reference.data,n)==0){found={records.data+offset+0x108,256,records.address+static_cast<Word>(offset)+0x108};return true;}}
    return false;
}
// Original EZNETCNF 1c0. Counts/listing/profile/environment are recovered
// services; this coordinator preserves slot/default/descriptor and call order.
inline Result enumerate(Text device,Word destination,const Services& s,Work& w){
    if(w.busy)return {Boundary::Reentrant,0};
    if(w.started)return {Boundary::AlreadyStarted,0};
    w.started=true;w.busy=true;
    std::size_t size;if(!eqoa_netcnf_files::text_size(device,size))return stop(w,Boundary::Storage);
    Word counts[3]{};
    if(!s.count||!s.count(s.user,device,0,counts[0]))return stop(w,Boundary::CountService);
    if(eqoa_netcnf_files::negative(counts[0])||!counts[0]){
        w.result.value=counts[0];if(!diagnostic(s,w,Diagnostic::Location)||!diagnostic(s,w,Diagnostic::CountError,device.address,counts[0]))return w.result;w.busy=false;return w.result;}
    for(unsigned i=1;i<3;++i)if(!s.count(s.user,device,i,counts[i]))return stop(w,Boundary::CountService);
    std::uint64_t total=0;for(Word count:counts){if(eqoa_netcnf_files::negative(count))return stop(w,Boundary::CountRange);total+=count;}
    if(total>1024)return stop(w,Boundary::CountRange);
    const Word bytes=static_cast<Word>(total)*0x208;
    if(!acquire(s,w))return w.result;
    w.cleanup_pending=true;
    if(!s.allocate||!s.allocate(s.user,bytes,w.records))return stop(w,Boundary::AllocationService);
    w.owns_records=w.records.address!=0;
    if(!s.allocate(s.user,0x440,w.output))return stop(w,Boundary::AllocationService);
    w.owns_output=w.output.address!=0;
    if(!release(s,w))return w.result;
    if(!w.records.address||!w.output.address){w.result.value=0xfffffffeu;if(!diagnostic(s,w,Diagnostic::Location)||!diagnostic(s,w,Diagnostic::AllocationError))return w.result;w.busy=false;cleanup(s,w);return w.result;}
    if(!valid(w.records,bytes)||!valid(w.output,0x440)||eqoa_netcnf_storage::overlap(w.records.address,bytes,w.output.address,0x440)||eqoa_netcnf_storage::overlap(device.address,size+1,w.records.address,bytes)||eqoa_netcnf_storage::overlap(device.address,size+1,w.output.address,0x440))return stop(w,Boundary::Storage);
    std::memset(w.records.data,0,bytes);std::memset(w.output.data,0,0x440);
    Word offset=0;
    for(unsigned type=0;type<3;++type){Buffer rows{w.records.data+offset,counts[type]*0x208,w.records.address+offset};Word ignored=0;if(!s.list||!s.list(s.user,device,type,rows,ignored))return stop(w,Boundary::ListService);offset+=counts[type]*0x208;}
    for(Word i=0;i<counts[0];++i){
        const Word row=i*0x208;
        if(i==10){if(!diagnostic(s,w,Diagnostic::Location)||!diagnostic(s,w,Diagnostic::LengthLimit,w.records.address+row+8))return w.result;break;}
        Text combination{w.records.data+row+0x108,256,w.records.address+row+0x108};std::size_t length;
        if(!eqoa_netcnf_files::text_size(combination,length))return stop(w,Boundary::Storage);
        std::size_t at=0;for(;at<length;++at){Word flags=0;if(!s.classification||!s.classification(s.user,combination.data[at],flags))return stop(w,Boundary::ClassificationService);if(flags&4)break;}
        std::int32_t slot=0;if(at<length&&eqoa_frontend::network_index::decimal32(combination.data,at,length,slot)!=eqoa_frontend::network_index::Boundary::None)return stop(w,Boundary::NumericRange);
        if(slot<=0)continue;
        word(w.output,8+4*i,static_cast<Word>(slot));Profile profile;Word original=0;
        if(!s.profile||!s.profile(s.user,device,combination,profile,original))return stop(w,Boundary::ProfileService);
        if(eqoa_netcnf_files::negative(original)){w.result.value=original;w.busy=false;cleanup(s,w);return w.result;}
        if(slot>10)return stop(w,Boundary::SlotRange);
        const std::size_t descriptor=0x30+std::size_t(slot-1)*0x68;
        word(w.output,descriptor,profile.read_errors==0?1:0);
        Word kind=0;if(profile.has_attachment){if(profile.attachment_type==1||profile.attachment_type==3)kind=3;else if(profile.attachment_type==2)kind=profile.connect&&profile.connect!=255?2:1;}
        word(w.output,descriptor+4,kind);if(!copy31(w.output,descriptor+8,combination))return stop(w,Boundary::Storage);
        if(!profile.has_interface)return stop(w,Boundary::MissingInterface);
        Text device_label{},network_label{};
        if(!label(w.records,counts[0]*0x208,counts[1],profile.device_reference,device_label))return stop(w,Boundary::MissingLabel);
        if(!copy31(w.output,descriptor+0x28,device_label))return stop(w,Boundary::Storage);
        if(!label(w.records,(counts[0]+counts[1])*0x208,counts[2],profile.network_reference,network_label))return stop(w,Boundary::MissingLabel);
        if(!copy31(w.output,descriptor+0x48,network_label))return stop(w,Boundary::Storage);
    }
    word(w.output,4,word(w.output,8));const Word capacity=size>=2&&std::memcmp(device.data,"mc",2)==0?6:10;word(w.output,0,capacity);
    if(!s.publish||!s.publish(s.user,{w.output.data,0x440,w.output.address},destination))return stop(w,Boundary::PublishService);
    w.result.value=capacity;w.busy=false;cleanup(s,w);return w.result;
}
}
