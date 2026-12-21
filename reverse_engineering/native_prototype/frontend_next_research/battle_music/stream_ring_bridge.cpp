#include "stream_ring.hpp"
#include <array>
#include <cstdio>
#include <cstring>
using namespace eqoa_frontend::battle_stream;
static std::array<std::uint8_t,stereo_chunk_bytes> chunk;
int main(){
    unsigned half,seed,n;
    while(std::scanf("%u %u %u",&half,&seed,&n)==3){
        for(std::size_t i=0;i<chunk.size();++i)chunk[i]=std::uint8_t(i*37+seed);
        State state;Transfer left;
        if(!begin(state,half,chunk.data(),chunk.size(),left))return 2;
        std::printf("B %u %u %u %zu %zu %zu",state.half,state.phase,left.channel,left.source_offset,left.ring_offset,left.bytes);
        for(std::size_t i=0;i<chunk.size();++i)if(chunk[i]!=std::uint8_t(i*37+seed))std::printf(" %zu:%u",i,unsigned(chunk[i]));
        std::puts("");
        for(unsigned i=0;i<n;++i){
            int completion;if(std::scanf("%d",&completion)!=1)return 3;
            Transfer right;const auto result=poll(state,completion,right);
            std::printf("P %u %u %u %zu %zu %zu\n",unsigned(result),state.phase,right.channel,right.source_offset,right.ring_offset,right.bytes);
        }
    }
    // Validation must not modify caller memory, state or pending descriptor.
    State state{1,2};Transfer transfer{9,8,7,6};const auto previous=chunk;
    if(begin(state,2,chunk.data(),chunk.size(),transfer)||begin(state,0,nullptr,chunk.size(),transfer)||
       begin(state,0,chunk.data(),chunk.size()-1,transfer))return 4;
    if(state.half!=1||state.phase!=2||transfer.channel!=9||transfer.source_offset!=8||
       transfer.ring_offset!=7||transfer.bytes!=6||chunk!=previous)return 5;
    for(State invalid: {State{2,0},State{0,3}})if(poll(invalid,1,transfer)!=Poll::InvalidState)return 6;
    State idle;Transfer no_transfer;if(poll(idle,-9,no_transfer)!=Poll::Ready)return 7;
    std::puts("VALIDATION_OK");
}
