"""Derive a local resource harness copy, without changing its frozen source."""
from pathlib import Path
HERE=Path(__file__).resolve().parent
source=HERE.parent/'label_lifecycle_contract/driver.cpp'
s=source.read_text()
def change(old,new):
 global s
 assert s.count(old)==1,(old,s.count(old));s=s.replace(old,new)
change('#include "../label_lifecycle_native/label.hpp"','#include "../label_property_native/property.hpp"')
change('using W=l::Word;','namespace p=eqoa::ntgui_label_property;\nusing W=l::Word;')
change('struct Context {','constexpr W DESIRED=0x25a0000,PREVIOUS=0x25b0000;\nstruct Context {\n std::array<unsigned char,2528> desired{},previous{};\n W selected_desired=DESIRED,selected_previous=PREVIOUS;\n std::uint64_t inherited_result=0x8123456789abcdefULL,return_value=0x1122334455667788ULL;')
change('cf.user=this;','desired=image;previous=image;cf.user=this;')
change('unsigned char* address(W at,std::size_t n){','unsigned char* address(W at,std::size_t n){if(at>=DESIRED&&std::uint64_t(at)+n<=DESIRED+desired.size())return desired.data()+at-DESIRED;if(at>=PREVIOUS&&std::uint64_t(at)+n<=PREVIOUS+previous.size())return previous.data()+at-PREVIOUS;')
change(' void configure(){',' static bool inherited(void*p,l::Object cur,l::Object wanted,l::Object old,std::uint64_t&result){auto&x=ctx(p);x.events.push_back({6,cur.id,wanted.id,old.id});result=x.inherited_result;x.mutate();return true;}\n void configure(){')
change("std::cout<<'\\n';}","words(desired.data(),desired.size());words(previous.data(),previous.size());words(&return_value,sizeof(return_value));std::cout<<'\\n';}")
change("else if(command=='R'){std::cin>>a;l::run(x.state,x.services,a,{OBJ,x.image.data(),x.image.size()});x.output();}","else if(command=='I'){std::cin>>x.inherited_result;}else if(command=='A'){std::cin>>x.selected_desired>>x.selected_previous;}else if(command=='R'){std::cin>>a;if(a!=0x1547b4)return 7;p::Services services{&x,Context::inherited,&x.services};p::update(x.state,services,{OBJ,x.image.data(),x.image.size()},{x.selected_desired,x.address(x.selected_desired,2528),2528},{x.selected_previous,x.address(x.selected_previous,2528),2528},x.return_value);x.output();}")
(HERE/'driver.cpp').write_text('// Local harness derived by generate_driver.py; frozen parent remains unchanged.\n'+s)
