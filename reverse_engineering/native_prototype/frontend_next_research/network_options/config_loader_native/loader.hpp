#pragma once
#include "../config_parser_native/parser.hpp"
namespace eqoa_netcnf_loader {
using Word=std::uint32_t;
using Environment=eqoa_netcnf_parser::Environment;
enum class Boundary:Word {None,InvalidEnvironment,AlreadyStarted,MissingResolver,MissingReader,MissingDiagnostic,ReadStorage,ParserService,MissingAcquire,MissingFree,MissingRelease,Reentrant};
struct Result {Boundary boundary=Boundary::None;Word value=0;};
enum class Reader:Word {Plain,Identity};
enum class Diagnostic:Word {Path,Reading,NetMode,AttachMode,DialMode,UnknownMode,Newline,ReadError,MagicPrefix,MagicByte,MagicSuffix};
struct Read {Word result=0,handle=0;const std::uint8_t* data=nullptr;std::size_t capacity=0;};
// Each service is synchronous. False means no effect and no ownership transfer.
// Successful nonnegative reader output transfers its allocation, even length 0.
struct Services {
 void* user=nullptr;
 bool(*resolve)(void*,Environment&,Word path,Word& resolved)=nullptr;
 bool(*read)(void*,Reader,Word path,Read&)=nullptr;
 bool(*diagnostic)(void*,Diagnostic,Word first,Word second)=nullptr;
 bool(*classification)(void*,int,Word&)=nullptr;
 bool(*statement)(void*,Environment&,Word callback,Word argument,Word&)=nullptr;
 bool(*acquire)(void*,Word& saved)=nullptr;
 bool(*free)(void*,Word allocation)=nullptr;
 bool(*release)(void*,Word saved)=nullptr;
};
struct Workspace {
 bool started=false,busy=false,owns_buffer=false,finished=false;
 Read input{};Word resolved=0,saved_lock=0,sum=0,read_offset=0,line_end=0x40;
 unsigned cleanup_stage=0;
 Result result{};eqoa_netcnf_parser::Boundary parser_boundary=eqoa_netcnf_parser::Boundary::None;
};
// Original 6378 selector; negative reader status increments +2c once.
Result select_read(Environment&,Word path,bool attachment,const Services&,Read&);
// Original 642c. Filename resolution, I/O and selected grammar remain services.
Result load(Environment&,Word path,Word callback,Word argument,const Services&,Workspace&);
// Finish original acquire/free/release order; retry only no-effect failures.
// Also releases a successfully read buffer after a native boundary stopped load.
Result cleanup(const Services&,Workspace&);
}
