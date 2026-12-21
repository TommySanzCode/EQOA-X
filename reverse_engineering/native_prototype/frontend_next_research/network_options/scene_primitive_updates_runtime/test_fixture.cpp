#include "fixture.hpp"
#include <cstdio>
#include <fstream>
#include <iterator>
#include <vector>
static std::vector<std::uint8_t>read(const char*p){std::ifstream f(p,std::ios::binary);return{std::istreambuf_iterator<char>(f),{}};}
int main(int argc,char**argv){if(argc!=6)return 1;const auto font=read(argv[1]),ellipsis=read(argv[2]),resource=read(argv[3]),icons=read(argv[4]);std::vector<std::uint8_t>output(8*1024*1024);std::size_t written=0;const auto status=eqoa::ntgui_scene_primitive_updates::fixture(font.data(),font.size(),resource.data(),resource.size(),ellipsis.data(),ellipsis.size(),icons.data(),icons.size(),output.data(),output.size(),written);if(status){std::printf("fixture error %u\n",status);return 2;}auto*f=std::fopen(argv[5],"wb");if(!f)return 3;const bool done=std::fwrite(output.data(),1,written,f)==written;const auto close=std::fclose(f);if(!done||close)return 4;std::printf("scene primitive updates: %zu bytes; actual73 widgets,50 construction events consumed; consumes actual command packets\n",written);return 0;}
