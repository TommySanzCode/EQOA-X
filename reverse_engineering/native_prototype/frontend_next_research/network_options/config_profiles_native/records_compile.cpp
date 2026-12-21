#include "records.hpp"
eqoa_netcnf_profiles::RecordResult eqoa_profile_records(eqoa_netcnf_profiles::Text document,int type,eqoa_netcnf_profiles::Destination records,eqoa_netcnf_profiles::Destination scratch){return eqoa_netcnf_profiles::scan_records(document,type,records,scratch);}
