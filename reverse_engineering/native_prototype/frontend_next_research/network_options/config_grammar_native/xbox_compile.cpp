#include "original_tables.hpp"
using namespace eqoa_netcnf_grammar;
static_assert(sizeof(void*)==4,"Xbox ABI required");
Result eqoa_config_field(Environment& env,Arena arena,const Table& table,unsigned object,unsigned queue,const Services& services){return field(env,arena,table,object,queue,services);}
Result eqoa_config_defaults(Environment& env,Arena arena,unsigned object){return defaults(env,arena,original::attach,object);}
Result eqoa_config_log_flags(Environment& env,Arena arena,int count,unsigned tokens,unsigned& output,const Services& services){return log_flags(env,arena,count,tokens,output,services);}
// Original parser modes 1/2/dial select the pinned NET_CNF, ATTACH_CNF and DIAL_CNF tables.
const Table& eqoa_config_table(unsigned mode){return mode==1?original::net:mode==2?original::attach:original::dial;}
