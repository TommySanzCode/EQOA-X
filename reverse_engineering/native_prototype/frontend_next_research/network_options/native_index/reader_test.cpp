#include "index_reader.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
using namespace eqoa_frontend::network_index;
namespace {
unsigned checks=0;
void check(bool value,int line){++checks;if(!value){std::fprintf(stderr,"failed line%d\n",line);std::exit(1);}}
#define CHECK(value) check((value),__LINE__)
struct Mock {
    std::vector<std::uint8_t> bytes={'1',',','x','\n'};
    Open opened=Open::Opened;bool size_ok=true,read_ok=true,close_ok=true;
    bool oversize=false,overread=false;int short_bytes=-1;
    unsigned opens=0,reads=0,closes=0,live=0;
    Platform platform(){
        Platform p;p.context=this;
        p.open=[](const char*path,Handle&h,std::uint32_t&e,void*c){auto&m=*static_cast<Mock*>(c);++m.opens;
            CHECK(std::strstr(path,"\\BWNETCNF\\BWNETCNF")!=nullptr);
            if(m.opened!=Open::Opened){e=m.opened==Open::Absent?2:5;h=nullptr;return m.opened;}
            CHECK(!m.live);m.live=1;h=&m;return Open::Opened;};
        p.size=[](Handle h,std::uint64_t&n,std::uint32_t&e,void*c){auto&m=*static_cast<Mock*>(c);CHECK(h==&m&&m.live==1);
            if(!m.size_ok){e=41;return false;}n=m.oversize?Reader::maximum_index_bytes+1:m.bytes.size();return true;};
        p.read=[](Handle h,void*b,std::uint32_t n,std::uint32_t&got,std::uint32_t&e,void*c){auto&m=*static_cast<Mock*>(c);
            CHECK(h==&m&&m.live==1);++m.reads;if(!m.read_ok){e=42;return false;}
            got=m.short_bytes<0?n:static_cast<std::uint32_t>(m.short_bytes);CHECK(got<=n);
            std::memcpy(b,m.bytes.data(),got);if(m.overread)got=n+1;return true;};
        p.close=[](Handle h,std::uint32_t&e,void*c){auto&m=*static_cast<Mock*>(c);CHECK(h==&m&&m.live==1);++m.closes;
            if(!m.close_ok){e=43;return false;}m.live=0;return true;};return p;
    }
};
void mocks(){
    for(const auto* root:{"\\Device\\Harddisk0\\Partition1\\EQOA", "\\device\\harddisk0\\partition1\\EQOA", "\\dEvIcE\\Harddisk0\\Partition1\\EQOA"}){
        Mock m;Reader r(root,m.platform());CHECK(r.query().completed);
        CHECK(std::string(r.path())==std::string(root)+"\\BWNETCNF\\BWNETCNF");
    }
    {Mock m;Reader r("relative",m.platform());CHECK(r.query().boundary==ReadBoundary::InvalidRoot);CHECK(m.opens==0);}
    {Mock m;Reader r("C:\\owned\\..\\elsewhere",m.platform());CHECK(r.query().boundary==ReadBoundary::InvalidRoot);CHECK(m.opens==0);}
    {Reader r("C:\\owned",{});CHECK(r.query().boundary==ReadBoundary::MissingPlatform);}
    {Mock m;Reader r("C:\\owned",m.platform());auto a=r.query();CHECK(a.completed&&a.type0_count==0&&a.original_result==0&&!a.absent);
        CHECK(a.bytes==4&&!r.owns_handle()&&m.closes==1&&m.reads==1);}
    {Mock m;m.opened=Open::Absent;Reader r("C:\\owned",m.platform());auto a=r.query();CHECK(a.completed&&a.absent&&a.error==2&&a.original_result==0);CHECK(!m.reads&&!m.closes);}
    {Mock m;m.opened=Open::Failed;Reader r("C:\\owned",m.platform());auto a=r.query();CHECK(!a.completed&&a.boundary==ReadBoundary::OpenFailure&&a.error==5);}
    {Mock m;m.size_ok=false;Reader r("C:\\owned",m.platform());auto a=r.query();CHECK(!a.completed&&a.boundary==ReadBoundary::SizeFailure&&a.error==41);CHECK(!m.reads&&!m.live);}
    {Mock m;m.oversize=true;Reader r("C:\\owned",m.platform());CHECK(r.query().boundary==ReadBoundary::IndexLimit);CHECK(!m.reads&&!m.live);}
    {Mock m;m.read_ok=false;Reader r("C:\\owned",m.platform());auto a=r.query();CHECK(!a.completed&&a.boundary==ReadBoundary::ReadFailure&&a.error==42);CHECK(!m.live);}
    {Mock m;m.overread=true;Reader r("C:\\owned",m.platform());CHECK(r.query().boundary==ReadBoundary::ReadFailure);CHECK(!m.live);}
    {Mock m;m.short_bytes=0;Reader r("C:\\owned",m.platform());auto a=r.query();CHECK(a.completed&&!a.absent&&a.bytes==0);CHECK(m.reads==1&&!m.live);}
    {Mock m;m.bytes={'1',',','x','\n','0',',','y'};m.short_bytes=4;Reader r("C:\\owned",m.platform());auto a=r.query();CHECK(a.completed&&a.bytes==4&&a.type0_count==0);}
    {Mock m;m.bytes={'0',',','x'};Reader r("C:\\owned",m.platform());auto a=r.query();CHECK(!a.completed&&a.boundary==ReadBoundary::EnvironmentsUnavailable&&a.type0_count==1);}
    {Mock m;m.close_ok=false;Reader r("C:\\owned",m.platform());auto a=r.query();CHECK(!a.completed&&a.boundary==ReadBoundary::CloseFailure&&a.close_error==43);
        CHECK(r.owns_handle()&&m.live==1);CHECK(r.query().boundary==ReadBoundary::UnreleasedHandle&&m.opens==1);
        m.close_ok=true;CHECK(r.close()&&!r.owns_handle()&&!m.live);CHECK(r.query().completed&&m.opens==2);}
    {Mock m;{Reader r("C:\\owned",m.platform());m.close_ok=false;CHECK(r.query().boundary==ReadBoundary::CloseFailure);m.close_ok=true;}
        CHECK(!m.live&&m.closes==2);}
}
}
int main(int argc,char**argv){
    CHECK(argc==2);mocks();
    struct Case {const char*name;ReadBoundary boundary;bool absent;int count;};
    const Case cases[]={{"missing",ReadBoundary::None,true,0},{"empty",ReadBoundary::None,false,0},
        {"types12",ReadBoundary::None,false,0},{"embedded_nul",ReadBoundary::None,false,0},
        {"positive",ReadBoundary::EnvironmentsUnavailable,false,1},{"blank",ReadBoundary::EnvironmentsUnavailable,false,1},
        {"nondigit",ReadBoundary::EnvironmentsUnavailable,false,1},{"overflow",ReadBoundary::CountBoundary,false,0},
        {"oversize",ReadBoundary::IndexLimit,false,0}};
    for(const auto&c:cases){Reader reader((std::string(argv[1])+"\\"+c.name).c_str(),native_platform());const auto r=reader.query();
        CHECK(r.queried&&r.boundary==c.boundary&&r.completed==(c.boundary==ReadBoundary::None));
        CHECK(r.absent==c.absent&&r.type0_count==c.count&&!reader.owns_handle());
        if(c.boundary==ReadBoundary::None)CHECK(r.original_result==0);}
    std::printf("{\"status\":\"passed\",\"checks\":%u,\"actual_windows_cases\":9,\"readonly\":true,\"xbox_execution\":false}\n",checks);
}
