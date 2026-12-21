#pragma once
#include "../config_enumeration_native/enumeration.hpp"
#include "../config_lookup_native/binding.hpp"
#include "../config_lookup_native/listing.hpp"
#include <array>
namespace eqoa_eznetcnf_files {
using Word=std::uint32_t;using eqoa_eznetcnf::Text;using eqoa_eznetcnf::Buffer;
using eqoa_netcnf_lookup::Memory;using eqoa_netcnf_parser::Environment;
enum class Fault:Word {None,OutstandingResource,IndexCount,IndexList,ProfileLookup,EnvironmentGraph,Allocation,Lock,Free,Classification,Publication,Diagnostic};
struct Services {void* user=nullptr;bool(*publish)(void*,Buffer,Word)=nullptr;bool(*diagnostic)(void*,eqoa_eznetcnf::Diagnostic,Word,Word)=nullptr;};
// Synchronous real-file owner. Names keep the recovered NETCNF global view;
// owned temporary descriptors use separate native virtual allocation domains.
// Memory must outlive this owner. The caller retains Work and calls rollback
// on a native stop before destruction. No connection success is supplied here.
class Owner {
public:
    Owner(Environment& env,Memory& memory,const char* root,eqoa_netcnf_files::Identity identity,const eqoa_netcnf_grammar::Services& grammar,eqoa_netcnf_lookup::Diagnostics diagnostics,Services services)
        :env_(env),memory_(memory),grammar_(grammar),services_(services),store_(env,memory.view(),root,identity),binding_(env,memory,store_,grammar,diagnostics){if(env_.valid())reset_environment();else fail(Fault::EnvironmentGraph);}
    ~Owner(){if(buffers_[0].data||buffers_[1].data||locked_)std::abort();}
    Owner(const Owner&)=delete;Owner& operator=(const Owner&)=delete;
    Fault fault()const{return fault_;}
    bool published()const{return published_;}
    const std::array<std::uint8_t,0x440>& publication()const{return publication_;}
    const eqoa_netcnf_lookup::ListingResult& listing_result()const{return listing_;}
    const eqoa_netcnf_lookup::Result& profile_result()const{return profile_;}
    const eqoa_netcnf_lookup::Binding& binding()const{return binding_;}
    const eqoa_netcnf_files::NativeStore& store()const{return store_;}
    eqoa_eznetcnf::Services services(){return {this,
        [](void* p,Text device,unsigned type,Word& value){return static_cast<Owner*>(p)->index(device,type,{},value,false);},
        [](void* p,Text device,unsigned type,Buffer rows,Word& value){return static_cast<Owner*>(p)->index(device,type,{rows.data,rows.capacity,rows.address},value,true);},
        [](void* p,Word& saved){auto& o=*static_cast<Owner*>(p);if(o.locked_)return o.fail(Fault::Lock);o.locked_=true;saved=1;return true;},
        [](void* p,Word size,Buffer& out){auto& o=*static_cast<Owner*>(p);if(!o.locked_||o.allocation_>=2||!size||size>1024*0x208)return o.fail(Fault::Allocation);const unsigned role=o.allocation_++;if(role&&size!=0x440)return o.fail(Fault::Allocation);
            auto* data=static_cast<std::uint8_t*>(std::malloc(size));if(!data){out={};return true;}out=o.buffers_[role]={data,size,role?0x21000000u:0x20000000u};return true;},
        [](void* p,Word saved){auto& o=*static_cast<Owner*>(p);if(!o.locked_||saved!=1)return o.fail(Fault::Lock);o.locked_=false;if(!o.buffers_[0].data&&!o.buffers_[1].data)o.allocation_=0;return true;},
        [](void* p,Buffer buffer){auto& o=*static_cast<Owner*>(p);if(!o.locked_)return o.fail(Fault::Lock);for(auto& owned:o.buffers_)if(owned.data==buffer.data&&owned.address==buffer.address&&owned.capacity==buffer.capacity&&owned.data){std::free(owned.data);owned={};return true;}return o.fail(Fault::Free);},
        [](void* p,int c,Word& flags){auto& o=*static_cast<Owner*>(p);return o.grammar_.classification&&o.grammar_.classification(o.grammar_.user,c,flags)?true:o.fail(Fault::Classification);},
        [](void* p,Text device,Text label,eqoa_eznetcnf::Profile& profile,Word& value){return static_cast<Owner*>(p)->load_profile(device,label,profile,value);},
        [](void* p,Buffer output,Word destination){auto& o=*static_cast<Owner*>(p);if(output.data!=o.buffers_[1].data||output.address!=o.buffers_[1].address||output.capacity!=0x440||!o.services_.publish)return o.fail(Fault::Publication);
            std::memcpy(o.publication_.data(),output.data,0x440);if(!o.services_.publish(o.services_.user,{o.publication_.data(),o.publication_.size(),0x22000000},destination))return o.fail(Fault::Publication);o.published_=true;return true;},
        [](void* p,eqoa_eznetcnf::Diagnostic kind,Word a,Word b){auto& o=*static_cast<Owner*>(p);return o.services_.diagnostic&&o.services_.diagnostic(o.services_.user,kind,a,b)?true:o.fail(Fault::Diagnostic);}};}
    bool rollback(eqoa_eznetcnf::Work& work){
        if(work.busy)return false;
        eqoa_netcnf_files::cleanup_reader(store_.services(),query_);
        if(query_.owns_file||query_.owns_buffer||query_.owns_lock)return false;
        if(!binding_.rollback(profile_work_))return false;
        return eqoa_eznetcnf::cleanup(services(),work)&&!buffers_[0].data&&!buffers_[1].data&&!locked_;
    }
private:
    bool fail(Fault fault){if(fault_==Fault::None)fault_=fault;return false;}
    void reset_environment(){std::memset(env_.bytes,0,0x870);env_.word(8,0xe000);env_.word(0xc,0xe000);env_.word(0x10,0xe800);}
    bool index(Text device,unsigned type,eqoa_netcnf_files::Destination records,Word& value,bool listing){
        if(!listing&&type==0)published_=false;
        if(!env_.valid())return fail(Fault::EnvironmentGraph);
        if(type>2||query_.owns_file||query_.owns_buffer||query_.owns_lock||store_.owns_file()||store_.owns_memory()||store_.owns_lock())return fail(Fault::OutstandingResource);
        query_={};listing_=eqoa_netcnf_lookup::list(memory_,device,static_cast<int>(type),records,store_.services(),query_);
        if(listing_.boundary!=eqoa_netcnf_lookup::Boundary::None)return fail(listing?Fault::IndexList:Fault::IndexCount);
        value=listing_.value;return true;
    }
    bool view(Word address,eqoa_netcnf_storage::View& out,std::size_t required){out=eqoa_netcnf_storage::resolve(env_,memory_.view(),address);return out.bytes&&out.capacity>=required;}
    bool reference(Word address,Text& out){eqoa_netcnf_storage::View value;if(!view(address,value,1))return false;out={value.bytes,value.capacity,address};std::size_t length;return eqoa_netcnf_files::text_size(out,length);}
    bool load_profile(Text device,Text label,eqoa_eznetcnf::Profile& profile,Word& value){
        if(store_.owns_file()||store_.owns_memory()||store_.owns_lock()||profile_work_.owns_index)return fail(Fault::OutstandingResource);
        reset_environment();profile_work_={};binding_.index_reader={};binding_.index_result={};binding_.loader.reader={};binding_.loader.native_stopped=false;binding_.environment_result={};
        profile_=eqoa_netcnf_lookup::select(env_,memory_,device,0,label,binding_.services(),profile_work_);
        if(profile_.boundary!=eqoa_netcnf_lookup::Boundary::None)return fail(Fault::ProfileLookup);
        value=profile_.value;if(eqoa_netcnf_files::negative(value))return true;
        profile.read_errors=env_.word(0x2c);eqoa_netcnf_storage::View root,node,attachment;
        if(!view(env_.word(0x18),root,4)||!view(eqoa_netcnf_storage::word(root),node,0x1c))return fail(Fault::EnvironmentGraph);
        profile.has_interface=true;
        const Word attached=eqoa_netcnf_storage::word(node,0x14);
        if(attached){if(!view(attached,attachment,0x12f))return fail(Fault::EnvironmentGraph);profile.has_attachment=true;profile.attachment_type=eqoa_netcnf_storage::word(attachment);profile.connect=attachment.bytes[0x12e];}
        if(!reference(eqoa_netcnf_storage::word(node,0xc),profile.device_reference)||!reference(eqoa_netcnf_storage::word(node,0x10),profile.network_reference))return fail(Fault::EnvironmentGraph);
        return true;
    }
    Environment& env_;Memory& memory_;const eqoa_netcnf_grammar::Services& grammar_;Services services_;
    eqoa_netcnf_files::NativeStore store_;eqoa_netcnf_lookup::Binding binding_;
    eqoa_netcnf_files::ReaderWork query_{};eqoa_netcnf_lookup::Work profile_work_{};
    eqoa_netcnf_lookup::ListingResult listing_{};eqoa_netcnf_lookup::Result profile_{};
    Buffer buffers_[2]{};unsigned allocation_=0;bool locked_=false,published_=false;Fault fault_=Fault::None;
    std::array<std::uint8_t,0x440> publication_{};
};
}
