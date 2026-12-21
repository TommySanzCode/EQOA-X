#pragma once
#include "index.hpp"
namespace eqoa_netcnf_profiles {
enum class RecordBoundary:Word {None,Primitive,Storage,CountRange};
struct RecordResult {RecordBoundary boundary=RecordBoundary::None;Boundary primitive=Boundary::None;Word count=0,completed=0;};
// Original 2344 loop after successful index load. Count includes every matched
// row. Output advances only when fields 1/2/3 all succeeded, so an incomplete
// row's partial writes can be overwritten by the following matched row.
inline RecordResult scan_records(Text document,std::int32_t requested,Destination records,Destination scratch){
    std::size_t end;if(!eqoa_netcnf_files::text_size(document,end))return {RecordBoundary::Primitive,Boundary::MissingTerminator,0,0};
    if(!scratch.data||scratch.capacity<1)return {RecordBoundary::Storage,Boundary::None,0,0};
    if(records.data&&(!records.address||(records.address&3)||records.capacity>0xffffffffu||records.address>0xffffffffu-records.capacity||eqoa_netcnf_storage::overlap(records.address,records.capacity,document.address,end+1)||eqoa_netcnf_storage::overlap(records.address,records.capacity,scratch.address,scratch.capacity)))return {RecordBoundary::Storage,Boundary::None,0,0};
    RecordResult out;std::size_t at=0;
    while(at<end){
        Text line{document.data+at,document.capacity-at,document.address+static_cast<Word>(at)};
        auto match=matches_type(line,requested,scratch);
        if(match.boundary!=Boundary::None)return {RecordBoundary::Primitive,match.boundary,out.count,out.completed};
        if(match.value==1){
            if(out.count==0x7fffffffu)return {RecordBoundary::CountRange,Boundary::None,out.count,out.completed};
            ++out.count;
            if(records.data){
                const std::size_t offset=std::size_t(out.completed)*0x208;
                if(offset>records.capacity||0x208>records.capacity-offset)return {RecordBoundary::Storage,Boundary::None,out.count,out.completed};
                auto* record=records.data+offset;const Word type=static_cast<Word>(requested);std::memcpy(record,&type,4);
                const auto number=field(line,1,scratch);
                if(number.boundary!=Boundary::None)return {RecordBoundary::Primitive,number.boundary,out.count,out.completed};
                if(!number.value){
                    std::int32_t value=0;const auto length=std::strlen(reinterpret_cast<const char*>(scratch.data));
                    if(eqoa_frontend::network_index::decimal32(scratch.data,0,length,value)!=eqoa_frontend::network_index::Boundary::None)return {RecordBoundary::Primitive,Boundary::NumericRange,out.count,out.completed};
                    const Word raw=static_cast<Word>(value);std::memcpy(record+4,&raw,4);
                    const auto filename=field(line,2,{record+8,256,records.address+static_cast<Word>(offset)+8});
                    if(filename.boundary!=Boundary::None)return {RecordBoundary::Primitive,filename.boundary,out.count,out.completed};
                    if(!filename.value){
                        const auto label=field(line,3,{record+0x108,256,records.address+static_cast<Word>(offset)+0x108});
                        if(label.boundary!=Boundary::None)return {RecordBoundary::Primitive,label.boundary,out.count,out.completed};
                        if(!label.value)++out.completed;
                    }
                }
            }
        }
        const auto next=next_line(line);if(next.boundary!=Boundary::None)return {RecordBoundary::Primitive,next.boundary,out.count,out.completed};
        at=next.value-document.address;
    }
    return out;
}
}
