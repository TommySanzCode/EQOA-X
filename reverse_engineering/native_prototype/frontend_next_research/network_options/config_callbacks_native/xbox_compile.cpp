#include "callbacks.hpp"
#include "../config_grammar_native/original_tables.hpp"
using namespace eqoa_netcnf_callbacks;
static_assert(sizeof(void*)==4,"Xbox ABI required");
// Original parser callbacks bound to the pinned NET_CNF, ATTACH_CNF and DIAL_CNF tables.
Result eqoa_config_net_statement(Environment& env,Arena arena,const Services& services){return net_statement(env,arena,eqoa_netcnf_grammar::original::net,services);}
Result eqoa_config_attach_statement(Environment& env,Arena arena,unsigned object,const Services& services){return attach_statement(env,arena,eqoa_netcnf_grammar::original::attach,object,services);}
Result eqoa_config_dial_statement(Environment& env,Arena arena,unsigned object,const Services& services){return dial_statement(env,arena,eqoa_netcnf_grammar::original::dial,object,services);}
Result eqoa_config_address(Environment& env,Arena arena,unsigned name,unsigned record,const Services& services){return address(env,arena,name,record,services);}
Result eqoa_config_inet_address(Environment& env,Arena arena,unsigned text,unsigned& output,const Services& services){return inet_address(env,arena,text,output,services);}
