int reserve_media();
}
#include <cassert>
#include "region.cpp"
#if __has_include("view_budget.hpp")
#include "view_budget.hpp"
#endif
#include <vector>
struct Record {unsigned at,size;uint64_t skip;Place p;};
static_assert(sizeof(Record)==88);
static std::vector<Record> list;
static unsigned checked_water;
static void check_deferred(const Draw &d){
    using namespace region;
    assert(checked_water<water_used);
    auto *r=reinterpret_cast<const WaterRecord*>(water_data+checked_water);
    assert(!memcmp(&r->place,d.place,sizeof r->place));
    checked_water+=water_size(r->mesh);
    assert(checked_water<=water_used);
    unsigned pass=0,n=0;
    for(unsigned i=0;i<d.mesh->passes;++i){
        if(!skip_pass(&d,i))continue;
        assert(pass<r->mesh.passes);
        Surface s=surfaces(d.mesh)[i];
        const unsigned first=s.first;
        s.first=n;
        assert(!memcmp(&s,surfaces(&r->mesh)+pass++,sizeof s));
        for(unsigned j=0;j<s.indices;j++){
            assert(n<r->mesh.indices);
            unsigned a=mesh_indices(d.mesh)[first+j],b=mesh_indices(&r->mesh)[n++];
            assert(a<d.mesh->vertices&&b<r->mesh.vertices);
            assert(!memcmp(packed_at(d.mesh,a),packed_at(&r->mesh,b),sizeof(PackedVertex)));
        }
    }
    assert(n==r->mesh.indices&&pass==r->mesh.passes);
}
extern "C" void draw_model(const Draw *d){
    auto m=d->mesh;
    auto bytes=(const char *)(mesh_indices(m)+m->indices)-(const char *)m;
    if(d->deferred)check_deferred(*d);
    list.push_back({d->geometry_offset,unsigned(bytes),0,*d->place});
}
int main(int argc,char **argv){
    assert(argc==3&&reserve_media()&&media_init());
    FILE *f=fopen(argv[1],"r"),*out=fopen(argv[2],"wb");
    assert(f&&out);
    unsigned world;
    char name[100];
    float eye[3],yaw,pitch,limit;
    int repeat;
    while(fscanf(f,"%99s %u %f %f %f %f %f %f %d",name,&world,eye,eye+1,eye+2,&yaw,&pitch,&limit,&repeat)==9){
        assert(media_open_world(world,eye));
        float forward[]={cosf(yaw),pitch,sinf(yaw)};
        RwlFrame v{};camera_look(&v,eye,forward,0);
        memcpy(v.walker,eye,12);camera_range(&v,world);
        sky_prepare(&v,world,12500,20,0,nullptr);
        float range=fminf(lighting.far_z,v.far_value);
#if __has_include("view_budget.hpp")
        view_budget::Range budget{};
        budget.cap=limit;
        lighting.clip_z=budget.apply(v.far_value,lighting.near_z,lighting.far_z,lighting.submerged!=0);
#endif
        for(int n=0;n<repeat;n++){
            checked_water=0;list.clear();media_render(eye,v.combined,range);
            assert(checked_water==region::water_used);
        }
        unsigned count=list.size();
        fwrite(&count,4,1,out);fwrite(eye,4,3,out);fwrite(v.view,4,16,out);fwrite(v.projection,4,16,out);fwrite(v.combined,4,16,out);
        fwrite(list.data(),sizeof(Record),count,out);
        media_render_water();
    }
    fclose(f);return fclose(out);
}
