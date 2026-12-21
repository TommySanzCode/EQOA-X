#define main enumeration_binary_main
#include "host.cpp"
#undef main
static unsigned assertions=0;
static void check(bool value){++assertions;if(!value){std::fprintf(stderr,"assertion %u\n",assertions);std::exit(1);}}
static Fixture setup(){Fixture f;f.header={1,1,1,0};std::memcpy(f.device.data(),"mc0:",5);
    std::memcpy(f.source.data()+8,"main.cnf",9);std::memcpy(f.source.data()+0x108,"Combination1",13);
    std::memcpy(f.source.data()+0x208+8,"dev.cnf",8);std::memcpy(f.source.data()+0x208+0x108,"Device",7);
    std::memcpy(f.source.data()+2*0x208+8,"net.cnf",8);std::memcpy(f.source.data()+2*0x208+0x108,"Network",8);
    f.profiles[2]=1;f.profiles[3]=2;f.profiles[5]=1;f.records.fill(0xa5);f.output.fill(0xa5);return f;}
static Text device(Fixture& f){return {f.device.data(),f.device.size(),0x541004};}
int main(){
    {auto f=setup();Work w;auto s=f.services();s.count=nullptr;check(enumerate(device(f),0x570000,s,w).boundary==Boundary::CountService);check(!w.owns_records&&!w.owns_output&&!w.owns_lock);}
    {auto f=setup();Work w;f.header[1]=0xffffffff;check(enumerate(device(f),0x570000,f.services(),w).boundary==Boundary::CountRange);check(!f.allocations);}
    {auto f=setup();Work w;f.header[0]=1025;check(enumerate(device(f),0x570000,f.services(),w).boundary==Boundary::CountRange);}
    {auto f=setup();Work w;auto s=f.services();s.acquire=nullptr;check(enumerate(device(f),0x570000,s,w).boundary==Boundary::LockService);}
    {auto f=setup();Work w;auto s=f.services();s.allocate=nullptr;check(enumerate(device(f),0x570000,s,w).boundary==Boundary::AllocationService);check(w.owns_lock);check(cleanup(f.services(),w)&&!w.owns_lock);check(w.result.boundary==Boundary::AllocationService);}
    {auto f=setup();Work w;auto s=f.services();s.release=nullptr;check(enumerate(device(f),0x570000,s,w).boundary==Boundary::LockService);check(w.owns_records&&w.owns_output&&w.owns_lock);check(cleanup(f.services(),w));check(!w.owns_records&&!w.owns_output&&!w.owns_lock);}
    {auto f=setup();Work w;auto s=f.services();s.list=nullptr;check(enumerate(device(f),0x570000,s,w).boundary==Boundary::ListService);check(w.owns_records&&w.owns_output);check(cleanup(f.services(),w));}
    {auto f=setup();Work w;auto s=f.services();s.classification=nullptr;check(enumerate(device(f),0x570000,s,w).boundary==Boundary::ClassificationService);check(cleanup(f.services(),w));}
    {auto f=setup();Work w;auto s=f.services();s.profile=nullptr;check(enumerate(device(f),0x570000,s,w).boundary==Boundary::ProfileService);check(word(w.output,8)==1);check(cleanup(f.services(),w));}
    {auto f=setup();Work w;f.profiles[5]=0;check(enumerate(device(f),0x570000,f.services(),w).boundary==Boundary::MissingInterface);check(cleanup(f.services(),w));}
    {auto f=setup();Work w;std::memcpy(f.source.data()+0x208+8,"not-dev",8);check(enumerate(device(f),0x570000,f.services(),w).boundary==Boundary::MissingLabel);check(cleanup(f.services(),w));}
    {auto f=setup();Work w;std::memcpy(f.source.data()+2*0x208+8,"not-net",8);check(enumerate(device(f),0x570000,f.services(),w).boundary==Boundary::MissingLabel);check(cleanup(f.services(),w));}
    {auto f=setup();Work w;std::memcpy(f.source.data()+0x108,"Combination11",14);check(enumerate(device(f),0x570000,f.services(),w).boundary==Boundary::SlotRange);check(word(w.output,8)==11);check(cleanup(f.services(),w));}
    {auto f=setup();Work w;std::memcpy(f.source.data()+0x108,"2147483648",11);check(enumerate(device(f),0x570000,f.services(),w).boundary==Boundary::NumericRange);check(cleanup(f.services(),w));}
    {auto f=setup();Work w;auto s=f.services();s.publish=nullptr;check(enumerate(device(f),0x570000,s,w).boundary==Boundary::PublishService);check(word(w.output,0)==6&&word(w.output,4)==1);check(cleanup(f.services(),w));}
    {auto f=setup();Work w;auto s=f.services();s.diagnostic=nullptr;f.header[0]=0;check(enumerate(device(f),0x570000,s,w).boundary==Boundary::DiagnosticService);check(!w.owns_records&&!w.owns_output);}
    {auto f=setup();Work w;f.fail_free=true;check(enumerate(device(f),0x570000,f.services(),w).boundary==Boundary::CleanupService);check(w.owns_records&&w.owns_output&&w.owns_lock);f.fail_free=false;check(cleanup(f.services(),w));check(w.result.boundary==Boundary::CleanupService&&!w.owns_records&&!w.owns_output&&!w.owns_lock);const auto count=f.count;check(cleanup(f.services(),w)&&f.count==count);}
    {auto f=setup();Work w;check(enumerate(device(f),0x570000,f.services(),w).boundary==Boundary::None);check(enumerate(device(f),0x570000,f.services(),w).boundary==Boundary::AlreadyStarted);}
    {auto f=setup();Work w;w.busy=true;check(enumerate(device(f),0x570000,f.services(),w).boundary==Boundary::Reentrant);check(!cleanup(f.services(),w));}
    {auto f=setup();Work w;f.device.fill('x');check(enumerate(device(f),0x570000,f.services(),w).boundary==Boundary::Storage);}
    std::printf("{\"status\":\"passed\",\"assertions\":%u}\n",assertions);
}
