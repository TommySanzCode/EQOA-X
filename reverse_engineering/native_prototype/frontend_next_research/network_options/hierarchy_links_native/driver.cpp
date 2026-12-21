#include "links.hpp"
#include <iostream>
#include <vector>
namespace n=eqoa::ntgui_links;
constexpr unsigned Count=74;
struct Owner {
 n::Node nodes[Count]{};n::Parent parents[2]{};n::State state{};n::Storage storage{nodes,Count,parents,2,&state};n::Services service{this,allocate,release};
 std::vector<n::Word> trace;bool fail_alloc=false;
 explicit Owner(n::Word seed){for(unsigned i=0;i<Count;++i){auto&v=nodes[i];v.id=i<2?0x100840+i*0x2000:0x200000+(i-2)*32;v.live=v.sentinel=i<2;for(unsigned j=0;j<8;++j)v.words[j]=seed*0x9e3779b9U+i*0x1020304U+j*0x112233U;}for(unsigned i=0;i<2;++i)parents[i]={0x100000+i*0x2000,nodes[i].id,0};state.remaining=1000000;}
 static bool allocate(void*p,n::Word bytes,n::Id&result){auto&o=*static_cast<Owner*>(p);result=0;if(!o.fail_alloc)for(unsigned i=2;i<Count;++i)if(!o.nodes[i].live){result=o.nodes[i].id;break;}o.trace.insert(o.trace.end(),{1,bytes,result});return true;}
 static bool release(void*p,n::Id id){auto&o=*static_cast<Owner*>(p);o.trace.insert(o.trace.end(),{2,id,0});return true;}
 void run(n::Word op,n::Word a,n::Word b,n::Word c){fail_alloc=c!=0;n::Word result=0xdecafbad;
 switch(op){case 0:n::initialize(storage,nodes[a].id);break;case 1:n::add_child(storage,service,parents[a].id,b,result);break;case 2:n::remove_child(storage,service,parents[a].id,b);break;case 3:n::tail_child(storage,parents[a].id,b);break;case 4:n::insert_before(storage,service,b,nodes[a].id,result);break;case 5:n::erase_node(storage,service,nodes[a].id);break;case 6:n::move_before(storage,nodes[a].id,nodes[b].id);break;case 7:nodes[a].words[5]=b;break;case 8:parents[a].selected=b;break;default:std::exit(2);}
 if(state.status!=n::Status::Ok){std::cerr<<"native status "<<unsigned(state.status)<<" op "<<op<<'\n';std::exit(3);}
 std::cout<<result;for(auto&v:nodes){std::cout<<' '<<v.live;for(auto w:v.words)std::cout<<' '<<w;}for(auto&p:parents)std::cout<<' '<<p.selected;std::cout<<' '<<trace.size()/3;for(auto w:trace)std::cout<<' '<<w;std::cout<<'\n';
 }
};
#ifndef LINKS_NO_MAIN
int main(){n::Word seed,count;while(std::cin>>seed>>count){Owner owner(seed);while(count--){n::Word op,a,b,c;std::cin>>op>>a>>b>>c;owner.run(op,a,b,c);}}}
#endif
