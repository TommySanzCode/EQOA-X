#include "runtime.hpp"
#include <cstring>
namespace eqoa::ntgui_scene_bitmap {
bool Runtime::tail(Word object) noexcept {
 auto&s=*storage_;const auto child=find(object);Word parent=0;std::memcpy(&parent,child.data+0x50,4);if(!parent)return true;
 const auto p=find(parent);if(p.bytes<0x868||s.list_count>128)return fail(Fault::InvalidStorage,0x14fa50,parent);
 const Word count=s.list_count+1;auto*nodes=s.link_scratch;nodes[0]={parent+0x840,{},true,true};std::memcpy(nodes[0].words,p.data+0x840,32);
 for(Word i=0;i<s.list_count;++i){nodes[i+1]={s.list_nodes[i].id,{},true,false};std::memcpy(nodes[i+1].words,s.list_nodes[i].data,32);}
 for(Word i=1;i<count;++i){auto current=nodes[i];Word j=i;while(j&&nodes[j-1].id>current.id){nodes[j]=nodes[j-1];--j;}nodes[j]=current;}
 Word selected=0;std::memcpy(&selected,p.data+0x864,4);ntgui_links::Parent parentImage{parent,parent+0x840,selected};ntgui_links::State state{ntgui_links::Status::Ok,false,1024};
 ntgui_links::Storage image{nodes,count,&parentImage,1,&state};const auto status=ntgui_links::tail_child(image,parent,object);
 for(Word i=0;i<count;++i)if(nodes[i].live){auto*dest=field(nodes[i].id,32);if(!dest)return fail(Fault::ComponentFailure,0x14fa50,parent);std::memcpy(dest,nodes[i].words,32);}
 std::memcpy(p.data+0x864,&parentImage.selected,4);return status==ntgui_links::Status::Ok||fail(Fault::ComponentFailure,0x14fa50,parent,Word(status));
}
}
