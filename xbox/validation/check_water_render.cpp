// Check the two Halas room passes on the actual stream. Record submitted
// triangle attributes rather than inferring correctness from draw counts.
#define main unused_walk_test_main
#include "walk_test.cpp"
#undef main
#define draw_model record_model
extern "C" void record_model(const Draw *);
#include "region.cpp"
#undef draw_model
#include <cassert>
#include <vector>
static bool late;
static unsigned shore_count[2],mixed;
static std::vector<unsigned char> actual;
static void append(std::vector<unsigned char>& v,const void *data,unsigned n){
    const unsigned char *p=static_cast<const unsigned char*>(data);
    v.insert(v.end(),p,p+n);
}
static void capture(std::vector<unsigned char>& v,const Draw &d,unsigned i){
    Surface s=surfaces(d.mesh)[i];
    const uint16_t *indices=mesh_indices(d.mesh)+s.first;
    s.first=0;
    append(v,d.place,sizeof(Place));append(v,&s,sizeof s);
    for(unsigned j=0;j<s.indices;j++)append(v,packed_at(d.mesh,indices[j]),sizeof(PackedVertex));
}
extern "C" void record_model(const Draw *d){
    if(d->kind!=MEDIA_WORLD||d->place->kind)return;
    if(d->deferred)++mixed;
    for(unsigned i=0;i<d->mesh->passes;i++){
        if(skip_pass(d,i))continue;
        const Surface &s=surfaces(d->mesh)[i];
        if(!late){assert(s.texture!=1137272653u);continue;}
        assert(!d->deferred);
        capture(actual,*d,i);
        if(s.texture==1137272653u){
            if(d->place->room==365)shore_count[0]++;
            if(d->place->room==367)shore_count[1]++;
        }
    }
}
int main(){
    using namespace region;
    const float at[]={13066,52,4354};
    assert(reserve_media()&&media_init()&&media_open_world(0,at));
    const Part *halas=nullptr;
    for(unsigned i=0;i<active_count;i++)if(order[i]->zone==13)halas=order[i];
    assert(halas);
    std::vector<unsigned char> expected;
    for(unsigned k:{212u,214u}){
        Place p=halas->places[k];
        assert(p.kind==0);
        const Mesh *mesh=media_mesh(MEDIA_WORLD,p.offset,p.bytes);
        assert(mesh&&mesh->passes==3);
        std::vector<unsigned char> scratch(p.bytes);
        memcpy(scratch.data(),mesh,p.bytes);
        Draw d{};d.mesh=reinterpret_cast<Mesh*>(scratch.data());d.place=&p;
        assert(!queue_water(d)&&d.deferred==4);
        assert(!skip_pass(&d,0)&&!skip_pass(&d,1)&&skip_pass(&d,2)&&!skip_pass(&d,66));
        assert(surfaces(mesh)[1].blend==4&&surfaces(mesh)[2].blend==3);
        capture(expected,d,2);
        record_model(&d);
        memset(&p,0,sizeof p);memset(scratch.data(),0,scratch.size());
    }
    late=true;
    media_render_water();media_render_water();
    assert(water_used==0&&actual==expected&&shore_count[0]==1&&shore_count[1]==1);
    // Capacity fallback keeps the pass in the first draw. No partial copy.
    Place p=halas->places[214];
    Draw d{};d.mesh=media_mesh(MEDIA_WORLD,p.offset,p.bytes);d.place=&p;
    water_used=sizeof water_data-16;
    assert(!queue_water(d)&&!d.deferred&&water_used==sizeof water_data-16);
    water_used=0;
    Mesh too_many{1,3,65,0};d.mesh=&too_many;
    assert(!queue_water(d)&&!d.deferred&&!water_used);
    d.deferred=uint64_t(1)<<63;
    assert(skip_pass(&d,63)&&!skip_pass(&d,64)&&!skip_pass(&d,31));
    printf("Both Halas shore tiles: %zu equivalent bytes after source eviction. Capacity fallback passed.\n",actual.size());
    assert(walker_enter(0,at,0));walker_style(3,1.68f);
    unsigned peak=0,wet=0,frames=0;
    shore_count[0]=shore_count[1]=mixed=0;
    for(unsigned i=0;i<200;i++){
        RwlFrame v{};RwlPad pad{1};
        if(i>=15&&i<140)pad.ly=-32767;
        if(i>=60&&i<95)pad.ry=27000;
        if(i>=95&&i<150)pad.ry=-27000;
        assert(!rwl_frame(&pad,33u*(i+1),&v)&&v.supported&&!v.failures);
        if(i%4)continue;
        sky_prepare(&v,0,33u*(i+1),13,0,nullptr);
        if(lighting.submerged){++wet;assert(lighting.far_z<=20);}
        late=false;
        media_render(v.camera_origin,v.combined,fminf(v.far_value,lighting.far_z));
        if(water_used>peak)peak=water_used;
        late=true;actual.clear();media_render_water();++frames;
    }
    assert(wet&&shore_count[0]&&shore_count[1]&&mixed&&peak<sizeof water_data);
    printf("%u camera samples (%u submerged): %u mixed rooms, %u / %u shore passes, %u peak queue bytes.\n",
           frames,wet,mixed,shore_count[0],shore_count[1],peak);
}
