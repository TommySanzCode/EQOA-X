// Run the production Xbox geometry code with controlled transforms and
// candidate triangles. The Python harness gets its reference from SUPPORT.
#include "shadow.hpp"
#include <cstdio>
#include <cstdlib>
using namespace shadow;
static_assert(sizeof(ShadowTriangle)==72&&sizeof(Point)==12&&sizeof(Box)==24);
int main(int argc,char **argv){
    if(argc!=3)return 1;
    auto in=std::fopen(argv[1],"rb"),out=std::fopen(argv[2],"wb");
    if(!in||!out)return 2;
    Point eye{0,0,0};
    if(!within({49.999f,0,0},eye)||within({0,0,50},eye)||within({40,30,0},eye))return 3;
    unsigned count=0;
    while(std::fread(&count,4,1,in)){
        Footprint f{};
        Point nodes[6];float m[16];
        if(!std::fread(m,64,1,in)||!std::fread(nodes,sizeof nodes,1,in)||!f.init(m,nodes))return 4;
        ShadowTriangle verts[max_triangles];
        unsigned n=0;
        for(unsigned i=0;i<count;i++){
            Point tri[3];if(!std::fread(tri,sizeof tri,1,in))return 5;
            if(n<max_triangles)n+=f.project(tri[0],tri[1],tri[2],verts+n,max_triangles-n);
            if(n>max_triangles)return 6;
        }
        if(!std::fwrite(&f.query,sizeof f.query,1,out)||!std::fwrite(&n,4,1,out))return 7;
        if(std::fwrite(verts,sizeof(ShadowTriangle),n,out)!=n)return 8;
    }
    return std::ferror(in)||std::fclose(out);
}
