#include "../config_loader_native/loader.cpp"
#include "environment.hpp"
#include "../config_grammar_native/original_tables.hpp"
using namespace eqoa_netcnf_environment;
static_assert(sizeof(void*)==4,"Xbox ABI required");
// Original environment assembly bound to the pinned NET_CNF, ATTACH_CNF and DIAL_CNF tables.
static Tables pinned_tables(){return {eqoa_netcnf_grammar::original::net,eqoa_netcnf_grammar::original::attach,eqoa_netcnf_grammar::original::dial};}
Result eqoa_config_load_net(Environment& env,Arena arena,const eqoa_netcnf_loader::Services& files,const eqoa_netcnf_grammar::Services& grammar){Owner o{env,arena,files,grammar,pinned_tables()};return load_net(o);}
Result eqoa_config_load_attachment(Environment& env,Arena arena,const eqoa_netcnf_loader::Services& files,const eqoa_netcnf_grammar::Services& grammar){Owner o{env,arena,files,grammar,pinned_tables()};return load_attachment(o);}
Result eqoa_config_load_environment(Environment& env,Arena arena,const eqoa_netcnf_loader::Services& files,const eqoa_netcnf_grammar::Services& grammar){Owner o{env,arena,files,grammar,pinned_tables()};return load_environment(o);}
