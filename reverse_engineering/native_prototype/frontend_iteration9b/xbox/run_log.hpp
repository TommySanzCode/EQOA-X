#pragma once
#include <cstdint>
namespace eqoa_runtime_xbox {
enum class RunLogStage {Uninitialized,Ready,ValidatePath,Create,Open,Size,Changed,Seek,Write,Flush,Close,Format,Limit};
struct RunLogStatus {
    bool enabled=false;
    unsigned records=0,bytes=0;
    bool created=false,durable=false,limit_reached=false;
    RunLogStage stage=RunLogStage::Uninitialized;
    std::uint32_t error=0,nt_status=0,close_error=0;
};
// Creates only the supplied path; writes an immediate identifiable header.
// Actual path/failure status remain readable even when logging is unavailable.
bool run_log_initialize(const char* path);
void run_log(const char* format,...);
RunLogStatus run_log_status();
const char* run_log_path();
const char* run_log_stage_name(RunLogStage);
void run_log_memory(const char* stage);
struct RunCheckpointStatus {
    unsigned sequence=0; std::uint32_t error=0;
    bool durable=false,stopped=false;
};
// Alternating checksummed 4 KiB records in <log path>.status. Independent of
// the bounded event log; an interrupted new slot leaves the prior slot usable.
bool run_log_checkpoint(const char* reason,const char* detail,bool stopped=false);
RunCheckpointStatus run_log_checkpoint_status();
}
