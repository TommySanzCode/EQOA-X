#include "backend.hpp"
#include <iostream>
namespace B=eqoa::ntgui_label_backend;
int main(){unsigned alignment,installed,present;while(std::cin>>alignment>>installed>>present){alignas(16)std::uint8_t header[128],output[192];for(auto& b:header){unsigned v;std::cin>>v;b=std::uint8_t(v);}for(unsigned i=0;i<192;++i)output[i]=std::uint8_t(i*37+11);B::Result result{};
 auto status=B::context_info({present?header:nullptr,present?sizeof(header):0},{output+16+alignment,sizeof(output)-16-alignment},result,installed!=0);
 std::cout<<unsigned(status)<<' '<<B::context_token()<<' '<<std::uint64_t(result.source_result)<<' '<<result.name_bytes;for(auto b:output)std::cout<<' '<<unsigned(b);std::cout<<'\n';}return 0;}
