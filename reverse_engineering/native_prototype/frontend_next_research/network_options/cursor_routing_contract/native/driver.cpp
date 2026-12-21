#include <iostream>
extern "C" void cursor_bridge(const unsigned*,unsigned*) noexcept;
int main(){unsigned input[12],output[8];while(std::cin>>input[0]){for(unsigned i=1;i<12;++i)if(!(std::cin>>input[i]))return 2;cursor_bridge(input,output);for(unsigned i=0;i<8;++i)std::cout<<(i?" ":"")<<output[i];std::cout<<'\n';}return 0;}
