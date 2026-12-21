#include "index.hpp"
using namespace eqoa_netcnf_profiles;
Result eqoa_index_normalize(Destination path){return normalize_index_path(path);}
Result eqoa_index_field(Text line,int ordinal,Destination out){return field(line,ordinal,out);}
Result eqoa_index_line(Text line){return next_line(line);}
Result eqoa_index_type(Text line,int type,Destination scratch){return matches_type(line,type,scratch);}
LoadedIndex eqoa_index_load(Word path,const eqoa_netcnf_files::FileServices& services,eqoa_netcnf_files::ReaderWork& work){return load_index(path,services,work);}
