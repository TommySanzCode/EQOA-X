/* Task-owned emulator clone only: install a pinned candidate beside the retained
   default.xbe, verify complete readback, then launch. No raw HDD conversion. */
#include <hal/debug.h>
#include <hal/video.h>
#include <hal/xbox.h>
#include <windows.h>
#include <xboxkrnl/xboxkrnl.h>
#include "candidate_identity.h"
static const char source[]="\\Device\\CdRom0\\candidate.xbe";
static const char target[]="\\Device\\Harddisk0\\Partition1\\EQOA_FRT8\\next.xbe";
static unsigned char buffer[65536];
volatile unsigned install_observer[8]={0x39494f45,0,0,0,0,0,0,0};
static HANDLE open_file(const char*name,ULONG access,ULONG disposition){
    ANSI_STRING path;OBJECT_ATTRIBUTES a;IO_STATUS_BLOCK io;HANDLE h;
    RtlInitAnsiString(&path,name);InitializeObjectAttributes(&a,&path,OBJ_CASE_INSENSITIVE,NULL,NULL);
    NTSTATUS status=NtCreateFile(&h,access|FILE_READ_ATTRIBUTES|SYNCHRONIZE,&a,&io,NULL,FILE_ATTRIBUTE_NORMAL,FILE_SHARE_READ,disposition,FILE_NON_DIRECTORY_FILE|FILE_SYNCHRONOUS_IO_NONALERT);
    if(!NT_SUCCESS(status)){install_observer[2]=(unsigned)status;return INVALID_HANDLE_VALUE;}return h;
}
static void stop(unsigned stage){install_observer[1]=stage;DbgPrint("FRT9 INSTALL FAILED stage=%u nt=%08lx win=%lu\n",stage,install_observer[2],GetLastError());for(;;)Sleep(1000);}
static unsigned verify(HANDLE h){
    DWORD high=0,total=0;unsigned hash=2166136261u;
    if(GetFileSize(h,&high)!=CANDIDATE_BYTES||high)stop(91);
    while(total<CANDIDATE_BYTES){DWORD got=0,want=CANDIDATE_BYTES-total;if(want>sizeof buffer)want=sizeof buffer;
      if(!ReadFile(h,buffer,want,&got,NULL)||got!=want)stop(92);
      for(DWORD i=0;i<got;++i)hash=(hash^buffer[i])*16777619u;total+=got;
    }return hash;
}
int main(void){
    XVideoSetMode(640,480,32,REFRESH_DEFAULT);debugPrint("EQOA FRT9 isolated candidate installer\n");
    install_observer[1]=1;HANDLE input=open_file(source,GENERIC_READ,FILE_OPEN);if(input==INVALID_HANDLE_VALUE)stop(90);
    if(verify(input)!=CANDIDATE_FNV)stop(93);if(!CloseHandle(input))stop(94);
    install_observer[1]=2;input=open_file(source,GENERIC_READ,FILE_OPEN);if(input==INVALID_HANDLE_VALUE)stop(95);
    HANDLE output=open_file(target,GENERIC_WRITE,FILE_OVERWRITE_IF);if(output==INVALID_HANDLE_VALUE)stop(96);
    DWORD total=0;
    while(total<CANDIDATE_BYTES){DWORD got=0,written=0,want=CANDIDATE_BYTES-total;if(want>sizeof buffer)want=sizeof buffer;
      if(!ReadFile(input,buffer,want,&got,NULL)||got!=want)stop(97);
      if(!WriteFile(output,buffer,got,&written,NULL)||written!=got)stop(98);
      total+=got;install_observer[3]=total;
    }
    IO_STATUS_BLOCK io;NTSTATUS status=NtFlushBuffersFile(output,&io);if(!NT_SUCCESS(status)){install_observer[2]=(unsigned)status;stop(99);}
    if(!CloseHandle(input)||!CloseHandle(output))stop(100);
    install_observer[1]=3;output=open_file(target,GENERIC_READ,FILE_OPEN);if(output==INVALID_HANDLE_VALUE)stop(101);
    if(verify(output)!=CANDIDATE_FNV)stop(102);if(!CloseHandle(output))stop(103);
    install_observer[1]=4;debugPrint("Candidate readback verified. Launching...\n");XLaunchXBE(target);stop(104);return 1;
}
