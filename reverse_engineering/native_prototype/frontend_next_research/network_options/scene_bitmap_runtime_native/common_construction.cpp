#include "common_construction.hpp"
namespace eqoa::ntgui_scene_bitmap {namespace {
const std::uint8_t* resource(const Resource*spans,std::size_t count,Word id,std::size_t bytes){for(std::size_t i=0;i<count;++i){const auto&r=spans[i];if(id>=r.id&&id-r.id<=r.bytes&&bytes<=r.bytes-(id-r.id))return r.data+id-r.id;}return nullptr;}
bool name(const Resource*spans,std::size_t count,Word id,ntgui_bitmap_factory::Name&out){for(std::size_t n=0;n<64;++n){const auto*p=resource(spans,count,id+Word(n),1);if(!p)return false;if(!*p){out={resource(spans,count,id,n+1),n+1};return out.data!=nullptr;}}return false;}
}
Fault construct_common(Runtime&r,Word root,const Resource*spans,std::size_t count,Word(&handles)[4]) noexcept {
 if(!spans||!count||count>16||r.common_bound())return Fault::InvalidStorage;
 const unsigned char zero[16]{};
 for(unsigned side=0;side<2;++side){
  const Word x=side?0x231:0x37;const Word button_name=side?0x4f8a80:0x4f8a50,bitmap_name=side?0x4f8aa0:0x4f8a70,color=side?0x4f8a90:0x4f8a60,image=side?0x1b8e10:0x1b9450;
  ntgui_bitmap_factory::Name bn,bmn;if(!name(spans,count,button_name,bn)||!name(spans,count,bitmap_name,bmn))return Fault::MissingTextResource;const auto*rgba=resource(spans,count,color,16);if(!rgba||!resource(spans,count,image,1600))return Fault::ResourceFailure;
  ntgui_bitmap_factory::Property button[]={{8,x},{10,200},{0xd,20},{0xf,20},{0x63,0},{0x1a,1},{0x61,0,zero,16},{0x65,0,zero,16},{0x3b,0},{0x3d,0},{0x3f,0},{0x41,0},{0x66,0x4f7ee8},{0xc7,0x3dcccccc},{0xcd,1},{0x11,1}};
  Word id=0;if(r.construct({0x1c6400,root,bn,button,16},id)!=Fault::Ok)return r.failure().fault;handles[side*2]=id;Word result=0;
  if(r.register_event(id,0x58,0x109f18,side+1,result)!=Fault::Ok||r.register_event(id,0x55,0x109fb0,0,result)!=Fault::Ok||r.register_event(id,6,0x1387f0,0,result)!=Fault::Ok||r.execute(0x14b1a8,id,nullptr,0)!=Fault::Ok)return r.failure().fault;
  ntgui_bitmap_factory::Property bitmap[]={{8,x},{10,200},{0xd,20},{0xf,20},{0x8b,20},{0x8f,20},{0x93,1000},{0x97,0},{0x9b,image},{0xa4,0},{0xb8,0},{0x11,0},{0x12,color,rgba,16}};
  if(r.construct({0x1c59f0,root,bmn,bitmap,13},id)!=Fault::Ok)return r.failure().fault;handles[side*2+1]=id;if(r.execute(0x14b1a8,id,nullptr,0)!=Fault::Ok)return r.failure().fault;
 }
 return r.bind_common_helpers(handles);
}
}
