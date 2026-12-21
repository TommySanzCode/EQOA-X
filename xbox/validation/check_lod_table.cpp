// Read the same mesh bytes and float sequence as the verified disc compiler.
#include "media.h"
#include "apply_lod.hpp"
#include "lod_limits.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>
#include <string>

int main(int argc, char **argv){
    assert(argc==3 && sizeof(Mesh)==16 && sizeof(Surface)==72);
    using namespace layer_lod;
    unsigned assigned=0,skipped=0;
    std::vector<unsigned> storage;
    for(unsigned w=0;w<count;w++){
        std::string file="/w"+std::to_string(w);
        auto *geo=fopen((argv[1]+file+".geo").c_str(),"rb");
        auto *src=fopen((argv[2]+file+".lod").c_str(),"rb");
        assert(geo&&src);
        Mesh h;
        unsigned at=0;
        while(fread(&h,1,sizeof h,geo)==sizeof h){
            unsigned n=sizeof h+mesh_stride(&h)*h.vertices+h.passes*72+((h.indices*2+3)&~3);
            assert(h.vertices<65536 && n<=geo_bytes[w]-at && n>=sizeof h);
            storage.resize(n/4);
            memcpy(storage.data(),&h,sizeof h);
            assert(fread(storage.data()+4,1,n-sizeof h,geo)==n-sizeof h);
            auto *m=reinterpret_cast<Mesh*>(storage.data());
            const auto *s=surfaces(m);
            if(!at){
                install(nullptr,w,geo_bytes[w],at,n);
                install(m,w,geo_bytes[w],at,sizeof(Mesh)-1);
                Mesh invalid{};
                invalid.vertices=~0u;invalid.passes=1;
                install(&invalid,w,geo_bytes[w],at,sizeof invalid);
                invalid.vertices=1;invalid.skinned=2;
                install(&invalid,w,geo_bytes[w],at,sizeof invalid);
                install(m,w,geo_bytes[w]-1,at,n);
                install(m,w+count,geo_bytes[w],at,n);
                install(m,w,geo_bytes[w],at,n-4-((h.indices*2+3)&~3));
                for(unsigned j=0;j<h.passes;j++)assert(!s[j].flags);
            }
            install(m,w,geo_bytes[w],at,n);
            for(unsigned j=0;j<h.passes;j++){
                float bias;
                assert(fread(&bias,4,1,src)==1);
                if(!s[j].bytes||!s[j].indices||s[j].mips<2){assert(!s[j].flags);skipped++;continue;}
                unsigned magnitude=unsigned(int(bias*127.f));
                assert(magnitude<128 && s[j].flags==(128|magnitude));
                assert(std::abs(std::log2(base_depth[magnitude])-magnitude/16.f)<1e-5);
                assigned++;
            }
            at+=n;
        }
        assert(at==geo_bytes[w]&&feof(geo)&&fgetc(src)==EOF&&feof(src));
        fclose(geo);fclose(src);
    }
    printf("%u material codes and depth thresholds match across %u worlds, %u unchanged.\n",assigned,count,skipped);
    assert(assigned==453245);
}
