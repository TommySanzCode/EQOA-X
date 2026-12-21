#pragma once
#include <windows.h>
#include <cstdint>

namespace eqoa_runtime_xbox {
// Target paths must be bounded absolute NT names. Handle-based WinAPI calls
// remain usable after opening with RootDirectory=NULL.
HANDLE nt_file_open(const char* path,DWORD access,DWORD share,DWORD disposition);
DWORD nt_path_attributes(const char* path);
BOOL nt_path_create_directory(const char* path);
BOOL nt_path_free_space(const char* path,std::uint64_t* available,
                        std::uint64_t* total,std::uint64_t* free);
}
