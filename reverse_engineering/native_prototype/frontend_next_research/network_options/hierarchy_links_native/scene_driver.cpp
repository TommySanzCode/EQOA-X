#include "links.hpp"
#include <iostream>
#include <vector>
namespace n=eqoa::ntgui_links;
struct Owner {
 std::vector<n::Node> nodes;std::vector<n::Parent> parents;std::vector<n::Word> trace;n::State state{n::Status::Ok,false,1000000};n::Storage storage;n::Services services{this,allocate,release};
 Owner(const std::vector<n::Id>&ids):nodes(ids.size()+72),parents(ids.size()),storage{nodes.data(),n::Word(nodes.size()),parents.data(),n::Word(parents.size()),&state}{for(unsigned i=0;i<nodes.size();++i){auto&v=nodes[i];v.id=i<ids.size()?ids[i]+0x840:0x4000000+(i-ids.size())*32;v.live=v.sentinel=i<ids.size();for(unsigned j=0;j<8;++j)v.words[j]=0x9e3779b9U+i*0x1020304U+j*0x112233U;}for(unsigned i=0;i<ids.size();++i)parents[i]={ids[i],nodes[i].id,0};for(unsigned i=0;i<ids.size();++i){n::initialize(storage,nodes[i].id);nodes[i].words[5]=0;}}
 static bool allocate(void*p,n::Word bytes,n::Id&r){auto&o=*static_cast<Owner*>(p);r=0;for(auto&v:o.nodes)if(!v.live){r=v.id;break;}o.trace.insert(o.trace.end(),{1,bytes,r});return true;}
 static bool release(void*p,n::Id id){auto&o=*static_cast<Owner*>(p);o.trace.insert(o.trace.end(),{2,id,0});return true;}
 void emit(n::Word result){if(state.status!=n::Status::Ok)std::exit(3);std::cout<<result;for(auto&v:nodes){std::cout<<' '<<v.live;for(auto w:v.words)std::cout<<' '<<w;}for(auto&p:parents)std::cout<<' '<<p.selected;std::cout<<' '<<trace.size()/3;for(auto w:trace)std::cout<<' '<<w;std::cout<<'\n';}
};
int main(){unsigned count;std::cin>>count;std::vector<n::Id> parents(count);for(auto&v:parents)std::cin>>v;Owner o(parents);std::cin>>count;while(count--){unsigned op,p,id;std::cin>>op>>p>>id;n::Word result=0xdecafbad;if(op==1)n::add_child(o.storage,o.services,p,id,result);else if(op==3)n::tail_child(o.storage,p,id);else if(op==2)n::remove_child(o.storage,o.services,p,id);else std::exit(2);o.emit(result);}}
