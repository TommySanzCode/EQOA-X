#include "complete_fixture.hpp"
#include <cstdio>
#include <fstream>
#include <iterator>
#include <vector>
static std::vector<std::uint8_t> read(const char*p){std::ifstream f(p,std::ios::binary);return{std::istreambuf_iterator<char>(f),{}};}
int main(int argc,char**argv){
 if(argc!=6)return 1;const auto font=read(argv[1]),ellipsis=read(argv[2]),resources=read(argv[3]),icons=read(argv[4]);std::vector<std::uint8_t> output(2*1024*1024);std::size_t written=0;
 const auto result=eqoa::ntgui_scene_bitmap::complete_fixture(font.data(),font.size(),resources.data(),resources.size(),ellipsis.data(),ellipsis.size(),icons.data(),icons.size(),output.data(),output.size(),written);
 if(result){std::printf("fixture error %u\n",result);return 2;}auto*f=std::fopen(argv[5],"wb");if(!f)return 3;const auto okay=std::fwrite(output.data(),1,written,f)==written;const auto closed=std::fclose(f);if(!okay||closed)return 4;
 std::printf("complete retained scene fixture: %zu computed bytes;73 widgets and120 completed requests\n",written);return 0;
}
