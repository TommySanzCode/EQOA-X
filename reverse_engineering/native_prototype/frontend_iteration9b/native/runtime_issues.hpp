#pragma once
#include <cstdint>
namespace eqoa_frontend {
struct RuntimeIssue {
    const char* action=nullptr;
    std::uint32_t source_line=0,frame=0;
    int phase=0,selection=0,detail=0;
};
struct RuntimeIssues {std::uint32_t count=0;RuntimeIssue first{},last{};};
// Authored passive diagnostics. This does not change recovered service outcomes.
RuntimeIssues runtime_issues();
}
