#include "movie_audio.hpp"
#include <cmath>
#include <cstdio>
#include <fstream>
int main(int argc,char**argv){
    if(argc!=2)return 1;
    std::ofstream out(argv[1],std::ios::binary);if(!out)return 2;
    unsigned compared=0;int max_difference=0,previous=-32769;
    for(int value=-32768;value<=32767;++value){
        long double expected=value;
        for(int factor:{32767,32766,32767,32766})expected=std::floor(expected*factor/32768.0L);
        const auto got=eqoa_frontend::movie_audio::dry_pcm_sample(std::int16_t(value));
        if(got!=int(expected)||got<previous)return 3;
        int d=got-value;if(d<0)d=-d;if(d>max_difference)max_difference=d;
        previous=got;++compared;out.write(reinterpret_cast<const char*>(&got),sizeof(got));
    }
    if(!out||eqoa_frontend::movie_audio::dry_pcm_sample(0)!=0||max_difference!=6)return 4;
    std::printf("{\"status\":\"passed\",\"signed16_cases\":%u,\"maximum_difference_from_raw\":%d}\n",compared,max_difference);return 0;
}
