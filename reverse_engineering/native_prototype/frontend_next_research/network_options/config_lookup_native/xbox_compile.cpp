#include "lookup.hpp"
eqoa_netcnf_lookup::Result lookup_compile(eqoa_netcnf_lookup::Environment& env,eqoa_netcnf_lookup::Memory& memory,eqoa_netcnf_lookup::Text device,int type,eqoa_netcnf_lookup::Text name,const eqoa_netcnf_lookup::Services& services,eqoa_netcnf_lookup::Work& work){return eqoa_netcnf_lookup::select(env,memory,device,type,name,services,work);}
