#include "mesh.hpp"
#include "sample_math.hpp"
#include "../core_resources_native/resources.hpp"
#include <cstring>
using namespace eqoa::ntgui_pane_mesh;
extern "C" unsigned pane_mesh_run(const std::uint8_t*input,std::uint8_t*output){
 Word entry;std::memcpy(&entry,input,4);alignas(16)std::uint8_t image[0x5f00];std::memcpy(image,input+4,sizeof image);Word table[16385],guard=0;if(eqoa_core_resources::initialize(guard,table,16385)!=eqoa_core_resources::Result::Initialized)return 99;State state;const Resources resources{table,16385};const auto status=run(state,resources,entry,{0x2100000,image,sizeof image});const Word result[]={Word(status),state.failed_at};std::memcpy(output,result,sizeof result);std::memcpy(output+8,image,sizeof image);return Word(status);
}
extern "C" void pane_mesh_sample_products(std::int32_t first,std::int32_t last,Word word,std::int32_t*out){for(auto radius=first;radius<=last;++radius)*out++=detail::sample_product(radius,word);}
