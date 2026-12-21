// Read the same XA06 and XW03/04 streams as the Xbox. Verify the remap for
// every referenced mesh in every world and the complete actor catalogue.
#include "mesh_share.hpp"
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <map>
#include <string>
#include <vector>

using Stream=std::vector<unsigned char>;
using Keys=std::map<unsigned,unsigned>;
static uint32_t u(const Stream& b,size_t i){
    uint32_t v;
    assert(i+4<=b.size());
    std::memcpy(&v,b.data()+i,4);
    return v;
}
static void add(Keys& m,unsigned at,unsigned n){
    if(!n)return;
    auto r=m.emplace(at,n);
    assert(r.first->second==n);
}
static FILE* source(const std::string& name){
    auto f=std::fopen(name.c_str(),"rb");
    assert(f);
    return f;
}
static Keys catalogue(const std::string& tag){
    FILE* f=source(tag+".idx");
    assert(!std::fseek(f,0,SEEK_END));
    long bytes=std::ftell(f);
    assert(bytes>16);
    Stream b(bytes);
    std::rewind(f);
    assert(std::fread(b.data(),1,b.size(),f)==b.size());
    std::fclose(f);
    Keys m;
    if(tag=="actors"){
        assert(!std::memcmp(b.data(),"XA06",4));
        for(unsigned j=0;j<u(b,4);j++){
            size_t i=16+j*200;
            add(m,u(b,i+8),u(b,i+12));
        }
    }else{
        bool detail=!std::memcmp(b.data(),"XW04",4);
        assert(detail||!std::memcmp(b.data(),"XW03",4));
        for(unsigned j=0;j<u(b,8);j++){
            size_t i=32+u(b,12)+j*48;
            unsigned n=u(b,i+44),end=u(b,i+24)+u(b,i+28);
            assert(end<=b.size()&&72ull*n<=end);
            for(size_t k=end-72*n;k<end;k+=72)add(m,u(b,k),u(b,k+4));
            if(detail){
                unsigned terrain=u(b,i+40);
                assert(n<=6144&&terrain<=n&&u(b,i+28)+24*(n-terrain)<=655360);
                for(unsigned k=0;k<n-terrain;k++){
                    size_t ref=end+24*k;
                    unsigned count=u(b,ref+4)>>16;
                    assert(count==1||count==3);
                    unsigned d0=u(b,ref)&65535,d1=u(b,ref)>>16,d2=u(b,ref+4)&65535;
                    assert(d0>0);
                    if(count==3){
                        assert(d0<d1&&d1<d2&&u(b,ref+12)&&u(b,ref+20));
                        add(m,u(b,ref+8),u(b,ref+12));add(m,u(b,ref+16),u(b,ref+20));
                    }else assert(!u(b,ref+12)&&!u(b,ref+20));
                }
            }
        }
    }
    assert(m.size());
    return m;
}
int main(){
    unsigned total=0,empty=0;
    uint64_t refs=0,changed=0,verts=0;
    uint64_t wraps[4]{},blend[5]{},masked=0,secondary=0,levels=0,passes=0,details=0;
    for(auto tag:{"actors","w0","w1","w2","w3","w4","w5","w6"}){
        auto meshes=catalogue(tag);
        FILE* f=source(std::string(tag)+".geo");
        for(auto [offset,n]:meshes){
            assert(!std::fseek(f,offset,SEEK_SET));
            Stream original(n);
            assert(std::fread(original.data(),1,n,f)==n);
            auto a=reinterpret_cast<const Mesh*>(original.data());
            assert(n>=16&&a->vertices<=65535&&a->skinned<=1);
            if(!a->vertices){
                assert(n==16&&!a->indices&&!a->passes);
                ++empty;
                continue;
            }
            unsigned stride=mesh_stride(a);
            size_t start=16+stride*a->vertices+sizeof(Surface)*a->passes;
            assert(start+2ull*a->indices<=n);
            auto layers=reinterpret_cast<const Surface*>(original.data()+16+stride*a->vertices);
            for(unsigned i=0;i<a->passes;i++){
                const auto &p=layers[i];
                assert(p.wrap<4 && p.blend<5 && uint64_t(p.first)+p.indices<=a->indices);
                ++wraps[p.wrap];++blend[p.blend];++passes;
                if(!p.blend&&p.alpha)++masked;
                if(p.flags&2)++secondary;
                if(p.mips>1)++levels;
                if(p.layer)++details;
            }
            Stream shared=original;
            auto b=reinterpret_cast<Mesh*>(shared.data());
            mesh_cache::share(b);
            assert(!std::memcmp(a,b,start));
            for(unsigned j=0;j<a->indices;j++){
                unsigned x=mesh_indices(a)[j],y=mesh_indices(b)[j];
                assert(x<a->vertices&&y<=x);
                assert(!std::memcmp(packed_at(a,x),packed_at(b,y),stride));
                if(x!=y)++changed;
            }
            ++total;
            refs+=a->indices;
            verts+=a->vertices;
        }
        std::fclose(f);
    }
    assert(total&&refs&&changed);
    std::printf("%llu passes. Wrap %llu %llu %llu %llu. Blend %llu %llu %llu %llu %llu. Masked %llu, secondary UV %llu, mip %llu, overlays %llu\n",
        passes,wraps[0],wraps[1],wraps[2],wraps[3],blend[0],blend[1],blend[2],blend[3],blend[4],masked,secondary,levels,details);
    std::printf("%u meshes, %u empty records, %llu vertices, %llu references checked, %llu remapped, no differing attributes\n",
        total,empty,(unsigned long long)verts,(unsigned long long)refs,(unsigned long long)changed);
}
