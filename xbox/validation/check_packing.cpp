// Compare the complete Xbox geometry streams in two converter directories.
// The second may collapse identical packed vertices. Each referenced byte,
// triangle order, material and non-offset catalogue field must still agree.
#include "media.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <map>
#include <string>
#include <vector>

using Bytes=std::vector<uint8_t>;
struct Ref {uint32_t at,bytes;};
struct Pair {Ref old_file,new_file;bool seen=false;};
using Catalogue=std::map<uint32_t,Pair>;
static uint32_t word(const Bytes &b,size_t at){
    assert(at+4<=b.size());
    uint32_t v;
    std::memcpy(&v,b.data()+at,4);
    return v;
}
static FILE *open_file(const std::string &name){
    FILE *f=std::fopen(name.c_str(),"rb");
    if(!f){std::fprintf(stderr,"Cannot read %s\n",name.c_str());std::abort();}
    return f;
}
static Bytes read_all(const std::string &name){
    auto f=open_file(name);
    assert(!std::fseek(f,0,SEEK_END));
    long n=std::ftell(f);assert(n>0);
    Bytes b(n);std::rewind(f);
    assert(std::fread(b.data(),1,b.size(),f)==b.size());
    std::fclose(f);return b;
}
static void record(Catalogue &m,Bytes &a,const Bytes &b,size_t offset){
    Ref x{word(a,offset),word(a,offset+4)},y{word(b,offset),word(b,offset+4)};
    if(!x.bytes){assert(!y.bytes);return;}
    assert(y.bytes&&y.bytes<=x.bytes);
    auto [it,created]=m.emplace(x.at,Pair{x,y});
    if(!created){
        auto &prev=it->second;
        assert(prev.old_file.bytes==x.bytes&&prev.new_file.at==y.at&&prev.new_file.bytes==y.bytes);
    }
    // After checking this pair, normalize the old index in memory.
    std::memcpy(a.data()+offset,b.data()+offset,8);
}
static void catalogue(Catalogue &m,Bytes &a,const Bytes &b,bool actors,uint32_t old_max,uint32_t new_max){
    assert(a.size()==b.size());
    if(actors){
        assert(!std::memcmp(a.data(),"XA06",4));
        for(unsigned j=0;j<word(a,4);j++)record(m,a,b,16+j*200+8);
    }else{
        assert(!std::memcmp(a.data(),"XW04",4));
        assert(word(a,28)==old_max&&word(b,28)==new_max);
        std::memcpy(a.data()+28,b.data()+28,4);
        for(unsigned z=0;z<word(a,8);z++){
            size_t dir=32+word(a,12)+z*48;
            unsigned n=word(a,dir+44),terrain=word(a,dir+40);
            size_t end=word(a,dir+24)+word(a,dir+28);
            assert(n<=6144&&terrain<=n&&end<=a.size()&&end>=72*n);
            assert(word(a,dir+28)+24*(n-terrain)<=655360);
            for(size_t p=end-72*n;p<end;p+=72)record(m,a,b,p);
            for(unsigned k=0;k<n-terrain;k++){
                size_t p=end+24*k;
                record(m,a,b,p+8);record(m,a,b,p+16);
            }
        }
    }
    assert(a==b);
}
struct Stream {
    FILE *file;
    uint32_t cursor=0,max_bytes=0;
    Bytes bytes;
    const Mesh *next(){
        Mesh h{};
        size_t got=std::fread(&h,1,sizeof h,file);
        if(!got){assert(std::feof(file));return nullptr;}
        assert(got==sizeof h&&h.skinned<=1&&h.vertices<=65535&&h.indices<1000000&&h.passes<65536);
        size_t n=sizeof h+h.vertices*mesh_stride(&h)+h.passes*sizeof(Surface)+((h.indices*2+3)&~3u);
        assert(n<=4*1024*1024);
        bytes.resize(n);std::memcpy(bytes.data(),&h,sizeof h);
        assert(std::fread(bytes.data()+sizeof h,1,n-sizeof h,file)==n-sizeof h);
        if(n>max_bytes)max_bytes=uint32_t(n);
        cursor+=uint32_t(n);
        return reinterpret_cast<const Mesh*>(bytes.data());
    }
};
int main(int argc,char **argv){
    static_assert(sizeof(Surface)==72&&sizeof(Mesh)==16);
    assert(argc==3);
    uint64_t meshes=0,old_vertices=0,new_vertices=0,references=0,old_bytes=0,new_bytes=0,changed=0;
    for(const char *name:{"actors","w0","w1","w2","w3","w4","w5","w6"}){
        auto path=[&](int n,const char *ext){return std::string(argv[n])+"/"+name+ext;};
        Stream left{open_file(path(1,".geo"))},right{open_file(path(2,".geo"))};
        Catalogue emitted;
        for(;;){
            uint32_t x=left.cursor,y=right.cursor;
            const Mesh *a=left.next(),*b=right.next();
            if(!a||!b){assert(!a&&!b);break;}
            assert(a->vertices>=b->vertices&&a->skinned==b->skinned&&a->passes==b->passes&&a->indices==b->indices);
            assert(!std::memcmp(surfaces(a),surfaces(b),sizeof(Surface)*a->passes));
            for(unsigned i=0;i<a->indices;i++){
                unsigned v=mesh_indices(a)[i],w=mesh_indices(b)[i];
                assert(v<a->vertices&&w<b->vertices);
                assert(!std::memcmp(packed_at(a,v),packed_at(b,w),mesh_stride(a)));
                if(v!=w)changed++;
            }
            // All unique vertices are kept in first-occurrence order, including
            // corners used only for bind-space bounds.
            unsigned j=0;
            for(unsigned i=0;i<a->vertices&&j<b->vertices;i++)
                if(!std::memcmp(packed_at(a,i),packed_at(b,j),mesh_stride(a)))++j;
            assert(j==b->vertices);
            emitted.emplace(x,Pair{{x,left.cursor-x},{y,right.cursor-y}});
            meshes++;old_vertices+=a->vertices;new_vertices+=b->vertices;references+=a->indices;
        }
        std::fclose(left.file);std::fclose(right.file);
        Bytes a=read_all(path(1,".idx")),b=read_all(path(2,".idx"));
        Catalogue refs;
        catalogue(refs,a,b,std::string(name)=="actors",left.max_bytes,right.max_bytes);
        for(const auto &[key,ref]:refs){
            const Pair &e=emitted.at(key);
            assert(e.old_file.bytes==ref.old_file.bytes&&e.new_file.at==ref.new_file.at&&
                   e.new_file.bytes==ref.new_file.bytes);
        }
        std::printf("%s %zu meshes, %zu referenced, %u -> %u bytes\n",name,emitted.size(),refs.size(),left.cursor,right.cursor);
        old_bytes+=left.cursor;new_bytes+=right.cursor;
    }
    std::printf("total %llu meshes, %llu vertices -> %llu, %llu references, %llu remapped, %llu -> %llu bytes\n",
                meshes,old_vertices,new_vertices,references,changed,old_bytes,new_bytes);
    assert(meshes&&references&&changed&&new_bytes<old_bytes);
}
