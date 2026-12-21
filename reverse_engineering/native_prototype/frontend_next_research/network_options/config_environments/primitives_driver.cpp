#include "primitives.hpp"
#include <iostream>
#include <string>
#include <iomanip>
#include <sstream>

static std::string unhex(const std::string& text) {
    if(text=="-")return {};
    std::string bytes;
    for(std::size_t i=0;i<text.size();i+=2)bytes.push_back(static_cast<char>(std::stoul(text.substr(i,2),nullptr,16)));
    return bytes;
}
template<class T>static void hex(const T& values) {
    for(auto v:values)std::cout<<std::hex<<std::setw(2)<<std::setfill('0')<<static_cast<unsigned>(v);
    std::cout<<std::dec;
}
int main() {
    using namespace eqoa_netcnf_research;
    char mode;
    while(std::cin>>mode) {
        if(mode=='c') {
            std::string a,b;std::cin>>a>>b;const auto input=unhex(b);
            if(input.size()!=256)return 2;
            std::array<std::uint8_t,256> name{};
            for(unsigned i=0;i<256;++i)name[i]=static_cast<std::uint8_t>(input[i]);
            const auto r=canonicalize(unhex(a),name);
            std::cout<<static_cast<int>(r.boundary)<<' '<<r.original_result<<' ';hex(name);std::cout<<'\n';
        } else if(mode=='k') {
            std::string a;std::cin>>a;const auto input=unhex(a);if(input.size()!=8)return 3;
            std::array<std::uint8_t,8> id{};for(unsigned i=0;i<8;++i)id[i]=static_cast<std::uint8_t>(input[i]);
            hex(identity_rotation_counts(id));std::cout<<'\n';
        } else if(mode=='r') {
            unsigned width,count;std::uint32_t value;std::cin>>width>>value>>count;
            if((width!=8&&width!=16)||count>8)return 4;
            std::cout<<rotate_right(value,count,width)<<'\n';
        } else return 5;
    }
}
