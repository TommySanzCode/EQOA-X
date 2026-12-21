#include "storage.hpp"
using namespace eqoa_netcnf_storage;
Result eqoa_config_duplicate(Environment& env,Arena arena,unsigned address){return duplicate(env,arena,address);}
Result eqoa_config_decoded_duplicate(Environment& env,Arena arena,unsigned address,const eqoa_netcnf_strings::Services& services){return decoded_duplicate(env,arena,address,services);}
Result eqoa_config_unknown(Environment& env,Arena arena,unsigned queue){return unknown_statement(env,arena,queue);}
