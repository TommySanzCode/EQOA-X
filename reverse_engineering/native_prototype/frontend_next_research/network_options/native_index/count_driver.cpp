#include "index_count.hpp"
#include <iostream>
#include <string>
#include <vector>

int main(){
    long long requested;std::string hex;
    while(std::cin>>requested>>hex){
        if(requested<INT32_MIN||requested>INT32_MAX||hex.size()%2)return 2;
        std::vector<std::uint8_t> bytes;
        auto nibble=[](char c)->int{return c>='0'&&c<='9'?c-'0':c>='a'&&c<='f'?c-'a'+10:c>='A'&&c<='F'?c-'A'+10:-1;};
        for(std::size_t i=0;i<hex.size();i+=2){
            const int high=nibble(hex[i]),low=nibble(hex[i+1]);if(high<0||low<0)return 2;
            bytes.push_back(static_cast<std::uint8_t>(high*16+low));
        }
        const auto result=eqoa_frontend::network_index::count(bytes.data(),bytes.size(),static_cast<std::int32_t>(requested));
        std::cout<<"{\"boundary\":"<<int(result.boundary)<<",\"count\":"<<result.count<<",\"offset\":"<<result.offset<<"}\n";
    }
}
