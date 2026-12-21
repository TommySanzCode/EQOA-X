#define LINKS_NO_MAIN
#include "driver.cpp"
#include <cstring>
#include <stdexcept>
unsigned checks=0;
void check(bool v){++checks;if(!v)throw std::runtime_error("boundary check "+std::to_string(checks));}
void setup(Owner&o){check(n::initialize(o.storage,o.nodes[0].id)==n::Status::Ok);o.nodes[0].words[5]=0;}
bool recurse_alloc(void*p,n::Word,n::Id&r){auto&o=*static_cast<Owner*>(p);r=o.nodes[2].id;n::tail_child(o.storage,o.parents[0].id,1);return true;}
bool recurse_release(void*p,n::Id){auto&o=*static_cast<Owner*>(p);n::tail_child(o.storage,o.parents[0].id,1);return true;}
bool false_alloc(void*,n::Word,n::Id&){return false;}
bool false_release(void*,n::Id){return false;}
bool conflict(void*p,n::Word,n::Id&r){r=static_cast<Owner*>(p)->nodes[0].id;return true;}
bool missing(void*,n::Word,n::Id&r){r=0x7777;return true;}
int main(){
 {n::Storage s{};check(n::initialize(s,1)==n::Status::InvalidStorage);}
 {Owner o(1);o.storage.count=4097;check(n::initialize(o.storage,1)==n::Status::InvalidStorage);}
 {Owner o(1);o.nodes[1].id=o.nodes[0].id;check(n::initialize(o.storage,o.nodes[0].id)==n::Status::InvalidId);}
 {Owner o(1);o.storage.parents=reinterpret_cast<n::Parent*>(o.nodes);check(n::initialize(o.storage,o.nodes[0].id)==n::Status::InvalidStorage);}
 {Owner o(1);auto before=o.nodes[0];o.state.remaining=0;check(n::initialize(o.storage,o.nodes[0].id)==n::Status::BudgetExceeded);check(std::memcmp(&before,&o.nodes[0],sizeof before)==0);}
 {Owner o(1);setup(o);auto before=o.nodes[0];check(n::add_child(o.storage,o.service,o.parents[0].id,4,o.nodes[0].words[0])==n::Status::AliasedOutput);check(std::memcmp(&before,&o.nodes[0],sizeof before)==0);check(o.trace.empty());}
 {Owner o(1);setup(o);n::Word result=99;auto*s=reinterpret_cast<n::Services*>(o.nodes);check(n::add_child(o.storage,*s,o.parents[0].id,4,result)==n::Status::InvalidStorage);check(result==99);}
 {Owner o(1);setup(o);auto before=o.nodes[0];n::Word result=99;o.service.allocate=nullptr;check(n::add_child(o.storage,o.service,o.parents[0].id,4,result)==n::Status::InvalidService);check(result==99&&o.trace.empty());check(std::memcmp(&before,&o.nodes[0],sizeof before)==0);}
 for(auto callback:{false_alloc,conflict,missing,recurse_alloc}){Owner o(1);setup(o);auto before=o.nodes[0];n::Word result=99;o.service.allocate=callback;n::Status expected=callback==false_alloc?n::Status::ServiceFailure:callback==conflict?n::Status::ResourceConflict:callback==missing?n::Status::InvalidId:n::Status::Reentrant;check(n::add_child(o.storage,o.service,o.parents[0].id,4,result)==expected);check(result==99&&!o.state.busy);check(std::memcmp(&before,&o.nodes[0],sizeof before)==0);check(o.nodes[2].live==(callback==recurse_alloc));check(n::initialize(o.storage,o.nodes[0].id)==expected);}
 for(auto callback:{false_release,recurse_release}){Owner o(1);setup(o);n::Word result=0;check(n::add_child(o.storage,o.service,o.parents[0].id,4,result)==n::Status::Ok&&result==1);o.parents[0].selected=4;o.service.release=callback;check(n::remove_child(o.storage,o.service,o.parents[0].id,4)==(callback==false_release?n::Status::ServiceFailure:n::Status::Reentrant));check(o.nodes[0].words[2]==o.nodes[0].id&&o.nodes[0].words[3]==o.nodes[0].id);check(o.nodes[0].words[5]==1&&o.nodes[2].live==(callback==false_release));check(o.parents[0].selected==0&&!o.state.busy);}
 {Owner o(1);setup(o);o.nodes[0].words[2]=0x5555;n::Word result=99;check(n::add_child(o.storage,o.service,o.parents[0].id,4,result)==n::Status::InvalidId);check(result==99&&o.trace.empty());}
 {Owner o(1);setup(o);n::Word result=0;check(n::add_child(o.storage,o.service,o.parents[0].id,4,result)==n::Status::Ok);o.nodes[2].words[2]=o.nodes[2].id;o.state.remaining=3;check(n::tail_child(o.storage,o.parents[0].id,9)==n::Status::BudgetExceeded);check(!o.state.busy);}
 {Owner o(1);setup(o);check(n::erase_node(o.storage,o.service,o.nodes[0].id)==n::Status::ResourceConflict);check(o.trace.empty());}
 {Owner o(1);setup(o);n::Word result=99;check(n::add_child(o.storage,o.service,o.parents[0].id,0,result)==n::Status::Ok&&result==0);check(o.trace.empty());o.parents[0].selected=55;check(n::remove_child(o.storage,o.service,o.parents[0].id,55)==n::Status::Ok&&o.parents[0].selected==0);}
 std::cout<<checks<<'\n';
}
