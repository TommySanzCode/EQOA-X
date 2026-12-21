#include "parser.hpp"
using namespace eqoa_netcnf_parser;
Result eqoa_config_allocate(Environment& env,Arena arena,unsigned size,unsigned alignment){return allocate(env,arena,size,alignment);}
Result eqoa_config_integer(Environment& env,const std::uint8_t* token,unsigned capacity,unsigned& output,const Services& services){return integer(env,token,capacity,output,services);}
Result eqoa_config_tokenize(Environment& env,unsigned end,unsigned argument,const Services& services){return tokenize(env,end,argument,services);}
