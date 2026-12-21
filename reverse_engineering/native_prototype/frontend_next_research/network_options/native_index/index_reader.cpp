#include "index_reader.hpp"
#include <cstdlib>
#include <cstring>

namespace eqoa_frontend { namespace network_index {
namespace {
bool root_valid(const char* root,std::size_t& size){
    if(!root)return false;
    size=0;while(size<480&&root[size])++size;
    if(!size||size==480)return false;
    bool nt=size>=8;
    constexpr char nt_prefix[]="\\device\\";
    for(std::size_t i=0;nt&&i<8;++i){
        auto c=static_cast<unsigned char>(root[i]);if(c>='A'&&c<='Z')c+='a'-'A';
        nt=c==static_cast<unsigned char>(nt_prefix[i]);
    }
    const bool drive=size>=3&&((root[0]>='A'&&root[0]<='Z')||(root[0]>='a'&&root[0]<='z'))&&root[1]==':'&&(root[2]=='\\'||root[2]=='/');
    if(!nt&&!drive)return false;
    for(std::size_t start=0;start<size;){
        std::size_t end=start;while(end<size&&root[end]!='/'&&root[end]!='\\')++end;
        if((end-start==1&&root[start]=='.')||(end-start==2&&root[start]=='.'&&root[start+1]=='.'))return false;
        start=end+1;
    }
    return true;
}
}
Reader::Reader(const char* root,Platform platform):platform_(platform){
    std::size_t length=0;if(!root_valid(root,length))return;
    std::memcpy(path_,root,length);
    if(path_[length-1]!='\\'&&path_[length-1]!='/')path_[length++]='\\';
    constexpr char leaf[]="BWNETCNF\\BWNETCNF";
    static_assert(sizeof leaf+481<sizeof path_,"Path storage includes fixed index suffix");
    std::memcpy(path_+length,leaf,sizeof leaf);valid_=true;
}
Reader::~Reader(){if(!close())std::abort();}
bool Reader::close(){
    if(!handle_)return true;
    std::uint32_t error=0;
    if(!platform_.close||!platform_.close(handle_,error,platform_.context)){
        report_.close_error=error;return false;
    }
    handle_=nullptr;return true;
}
ReadReport Reader::query(){
    if(handle_){report_.boundary=ReadBoundary::UnreleasedHandle;report_.completed=false;return report_;}
    report_=ReadReport{};
    if(!valid_){report_.boundary=ReadBoundary::InvalidRoot;return report_;}
    if(!platform_.open||!platform_.size||!platform_.read||!platform_.close){report_.boundary=ReadBoundary::MissingPlatform;return report_;}
    report_.queried=true;
    const auto opened=platform_.open(path_,handle_,report_.error,platform_.context);
    if(opened==Open::Absent&&!handle_){report_.absent=true;report_.completed=true;return report_;}
    if(opened!=Open::Opened||!handle_){
        report_.boundary=ReadBoundary::OpenFailure;
        if(handle_&&!close())report_.boundary=ReadBoundary::CloseFailure;
        return report_;
    }
    std::uint8_t* buffer=nullptr;
    std::uint64_t size=0;
    if(!platform_.size(handle_,size,report_.error,platform_.context))report_.boundary=ReadBoundary::SizeFailure;
    else if(size>maximum_index_bytes)report_.boundary=ReadBoundary::IndexLimit;
    else if(size){
        buffer=static_cast<std::uint8_t*>(std::malloc(static_cast<std::size_t>(size)+1));
        if(!buffer)report_.boundary=ReadBoundary::AllocationFailure;
        else if(!platform_.read(handle_,buffer,static_cast<std::uint32_t>(size),report_.bytes,report_.error,platform_.context)||report_.bytes>size)
            report_.boundary=ReadBoundary::ReadFailure;
    }
    // ReadFile is synchronous: the buffer has no outstanding worker owner.
    // A failed close retains the actual handle for explicit retry.
    if(!close())report_.boundary=ReadBoundary::CloseFailure;
    if(report_.boundary==ReadBoundary::None){
        if(report_.bytes){
            buffer[report_.bytes]=0;
            const auto counted=count(buffer,static_cast<std::size_t>(report_.bytes)+1,0);
            report_.type0_count=counted.count;report_.count_boundary=counted.boundary;
            if(counted.boundary!=Boundary::None)report_.boundary=ReadBoundary::CountBoundary;
            else if(counted.count)report_.boundary=ReadBoundary::EnvironmentsUnavailable;
        }
        report_.completed=report_.boundary==ReadBoundary::None;
    }
    std::free(buffer);return report_;
}
}}
