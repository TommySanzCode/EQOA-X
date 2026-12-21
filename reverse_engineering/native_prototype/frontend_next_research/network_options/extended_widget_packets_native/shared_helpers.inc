// Derived from the frozen generic packet helpers; see helper_derivation.json.
bool span(const void*p,std::size_t n)noexcept{return !n||(p&&std::uintptr_t(p)<=~std::uintptr_t(0)-(n-1));}
bool overlap(const void*a,std::size_t an,const void*b,std::size_t bn)noexcept{if(!an||!bn)return false;auto x=std::uintptr_t(a),y=std::uintptr_t(b);return x<=y?y-x<an:x-y<bn;}
Word read(const std::uint8_t*p,unsigned n=4)noexcept{Word x=0;for(unsigned i=0;i<n;++i)x|=Word(p[i])<<(i*8);return x;}
void write(std::uint8_t*p,std::uint64_t value,unsigned n=4)noexcept{for(unsigned i=0;i<n;++i)p[i]=std::uint8_t(value>>(i*8));}
Status fail(Storage&s,Status e)noexcept{if(s.state&&s.state->status==Status::Ok)s.state->status=e;return s.state?s.state->status:e;}
Status valid(Storage&s,const Services&v,Object o,Word entry)noexcept{
 if(!s.state||!s.index)return Status::InvalidStorage;
 const void*p[]={&s,s.state,s.index,&v,o.data};std::size_t n[]={sizeof s,sizeof(State),sizeof(Index),sizeof v,o.bytes};
 //Storage overlap is rejected out of band: writing a sticky status through an
 //aliased State could itself corrupt the object/index we must preserve.
 for(unsigned i=0;i<5;++i){if(!span(p[i],n[i]))return Status::InvalidStorage;for(unsigned j=i+1;j<5;++j)if(overlap(p[i],n[i],p[j],n[j]))return Status::InvalidStorage;}
 if(s.state->status!=Status::Ok)return s.state->status;
 if(s.state->busy)return fail(s,Status::Reentrant);
 if(entry!=0x150200&&entry!=0x166e78&&entry!=0x1669b0)return fail(s,Status::UnsupportedEntry);
 if(!o.data||o.bytes<(entry==0x150200?0x810U:0x5ee8U)||o.bytes>0x100000U)return fail(s,Status::InvalidObject);
 if(s.state->context>1)return fail(s,Status::UnsupportedContext);
 if(entry==0x150200&&read(o.data+0x4ec)>1)return fail(s,Status::InvalidObject);
 if(s.index->id){for(unsigned at=2;eqoa::ntgui_packets::metadata[at]!=255;at+=2+eqoa::ntgui_packets::metadata[at+1]*3)if(read(s.index->bytes+eqoa::ntgui_packets::metadata[at]*2,2)!=at)return fail(s,Status::InvalidIndex);}
 return Status::Ok;
}
bool ensure(Storage&s,const Services&v)noexcept{
 if(s.index->id)return true;
 if(!v.allocate){fail(s,Status::InvalidService);return false;}
 Id id=0;bool ok=v.allocate(v.user,208,id,s.index->bytes);
 if(!ok){fail(s,Status::ServiceFailure);return false;}
 s.index->id=id; //Original global store occurs before the null assertion.
 if(s.state->status!=Status::Ok)return false;
 if(!id){fail(s,Status::AllocationFailure);return false;}
 for(unsigned at=2;eqoa::ntgui_packets::metadata[at]!=255;at+=2+eqoa::ntgui_packets::metadata[at+1]*3)write(s.index->bytes+eqoa::ntgui_packets::metadata[at]*2,at,2);
 return true;
}
struct Field {Word key,value;};
constexpr Field test[]={{0xae,1},{0xaf,6},{0xb0,0},{0xb1,0},{0xb2,0},{0xb4,0},{0xb5,0}};
constexpr Field clamp[]={{0x6e,0},{0x6f,0},{0x70,0},{0x71,255},{0x72,0},{0x73,255}};
constexpr Field alpha[]={{0x63,0},{0x64,1},{0x65,0},{0x66,1},{0x67,128}};
constexpr Field fba[]={{0x9a,0}};
bool ad(Storage&s,const Services&v,std::uint8_t*p,Word reg,const Field*fields=nullptr,unsigned count=0)noexcept{
 if(!ensure(s,v))return false;
 const Word logical=(reg&0x80)?(reg&~0x80U)+s.state->context:reg;
 if(logical>=99){fail(s,Status::InvalidIndex);return false;}
 Word at=read(s.index->bytes+logical*2,2);if(at>=sizeof eqoa::ntgui_packets::metadata){fail(s,Status::InvalidIndex);return false;}
 std::uint64_t value=0;
 for(unsigned j=0;j<count;++j){const auto&f=fields[j];if(!f.key)break;bool found=false;for(Word i=0;i<eqoa::ntgui_packets::metadata[at+1];++i){Word pos=at+2+i*3;if(eqoa::ntgui_packets::metadata[pos]==f.key){value|=std::uint64_t(f.value)<<(eqoa::ntgui_packets::metadata[pos+1]&63);found=true;break;}}if(!found){value=0;break;}}
 //1702cc stores the raw flagged register ID, not its lookup normalization.
 write(p+8,reg,8);write(p,value,8);return true;
}
template<std::size_t N>bool emit(Storage&s,const Services&v,std::uint8_t*p,Word reg,const Field(&f)[N])noexcept{return ad(s,v,p,reg,f,unsigned(N));}
void tag(std::uint8_t*p,Word count)noexcept{write(p,0x8000U|count);write(p+4,0x10000000);write(p+8,14,8);}
