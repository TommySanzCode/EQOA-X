"""Compile extracted installed-pbkit handlers against controlled MMIO scheduling.

Only the proposed copy of pb_vbl_handler changes. The installed SDK and FRT5
remain untouched. Register timing is controlled; this is not GPU execution.
"""
from pathlib import Path
import difflib
import hashlib
import json
import os
import subprocess

HERE = Path(__file__).resolve().parent
RE = HERE.parents[1]
SDK = RE / 'vendor/nxdk/lib/pbkit/pbkit.c'
OUT = HERE / 'pbkit_vblank_host'
OUT.mkdir(exist_ok=True)
source = SDK.read_text()


def function(signature):
    start = source.index(signature)
    brace = source.index('{', start)
    depth = 1
    end = brace + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


parts = {name: function(signature) for name, signature in {
    'vblank': 'static void pb_vbl_handler(void)',
    'producer': 'static void pb_subprog(DWORD subprogID, DWORD paramA, DWORD paramB)',
    'dpc': 'static void __stdcall DPC(',
    'isr': 'static BOOLEAN __stdcall ISR(',
}.items()}
old_comment = '        //screen swapping has been done already, theoretically, in ISR\n'
replacement = '''        // A VBlank may become pending after ISR's check, or be serviced by
        // a manual drain loop. Complete that queued flip before consuming it.
        if (pb_debug_screen_active==0)
        {
            DWORD frame=pb_FBAddr[pb_BackBufferIndex[next]]&0x03FFFFFF;
            if ((VIDEOREG(PCRTC_START)&0x03FFFFFF)!=frame)
                VIDEOREG(PCRTC_START)=frame;
        }
'''
assert parts['vblank'].count(old_comment) == 1
patched_vblank = parts['vblank'].replace(old_comment, replacement)
(OUT / 'original_handlers.c').write_text('\n\n'.join(parts.values()) + '\n')
(OUT / 'proposed_pbkit_vblank.patch').write_text(''.join(difflib.unified_diff(
    source.splitlines(keepends=True), source.replace(parts['vblank'], patched_vblank).splitlines(keepends=True),
    fromfile='vendor/nxdk/lib/pbkit/pbkit.c', tofile='vendor/nxdk/lib/pbkit/pbkit.c')))

prelude = r'''
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <algorithm>
#undef __stdcall
#define __stdcall
using DWORD=std::uint32_t; using BYTE=std::uint8_t; using BOOLEAN=bool;
using PKDPC=void*; using PKINTERRUPT=void*; using PVOID=void*; using HANDLE=void*;
constexpr bool TRUE=true,FALSE=false;
enum Register { NV_PRMCIO_CRX__COLOR, NV_PGRAPH_INCREMENT, PCRTC_INTR,
 NV_PMC_INTR_0, NV_PTIMER_INTR_0, NV_PFIFO_DEBUG_0, NV_PVIDEO_INTR,
 NV_PMC_INTR_EN_0, PCRTC_START, NV_PGRAPH_RDI_INDEX, NV_PGRAPH_RDI_DATA, REGISTER_COUNT };
constexpr DWORD NV_PMC_INTR_0_NOT_PENDING=0, NV_PMC_INTR_0_PTIMER_PENDING=1,
 NV_PMC_INTR_0_PCRTC_PENDING=2,NV_PMC_INTR_0_PGRAPH_PENDING=4,
 NV_PMC_INTR_0_PFIFO_PENDING=8,NV_PMC_INTR_0_PVIDEO_PENDING=16;
constexpr DWORD NV_PMC_INTR_EN_0_INTA_HARDWARE=1,NV_PMC_INTR_EN_0_INTA_DISABLED=0;
constexpr DWORD NV_PTIMER_INTR_0_ALARM_RESET=1,PCRTC_INTR_VBLANK_RESET=1,
 NV_PFIFO_DEBUG_0_CACHE_ERROR0_PENDING=1,NV_PVIDEO_INTR_BUFFER_0_PENDING=1,
 NV_PVIDEO_INTR_BUFFER_0_RESET=1,NV_PGRAPH_INCREMENT_READ_3D_TRIGGER=1;
constexpr DWORD PB_FINISHED=0xfab,PB_SETOUTER=0x100,PB_SETNOISE=0x101;
constexpr DWORD NV_PGRAPH_RDI_INDEX_SELECT=0x01ff0000,NV_PGRAPH_RDI_INDEX_ADDRESS=0x00001ffc;
struct Mmio {
 DWORD values[REGISTER_COUNT]{};unsigned scanout_writes=0,increments=0;
 struct Ref {
  Mmio& m;unsigned id; operator DWORD()const{return m.values[id];}
  Ref& operator=(DWORD value){
   m.values[id]=value;
   if(id==PCRTC_INTR)m.values[NV_PMC_INTR_0]&=~NV_PMC_INTR_0_PCRTC_PENDING;
   if(id==PCRTC_START)++m.scanout_writes;
   if(id==NV_PGRAPH_INCREMENT)++m.increments;
   return *this;
  }
  Ref& operator|=(DWORD value){return operator=(m.values[id]|value);}
 };
 Ref at(unsigned i){if(i>=REGISTER_COUNT)std::abort();return {*this,i};}
};
#define VIDEOREG(n) mmio.at(n)
#define VIDEOREG8(n) mmio.at(n)
unsigned checks=0;
void check(bool result){++checks;if(!result){std::fprintf(stderr,"check %u failed\n",checks);std::exit(1);}}
struct Result { bool lost;unsigned writes; };
'''
support = r'''
Mmio mmio;
int pb_BackBufferNxt=0,pb_BackBufferNxtVBL=0;
int pb_BackBufferbReady[3]{},pb_BackBufferIndex[3]{};
DWORD pb_FBAddr[3]={0x80200000u,0x80400000u,0x80600000u};
DWORD pb_vbl_counter=0;int pb_debug_screen_active=0,pb_running=1;
int pb_DPCObject=0;HANDLE pb_VBlankEvent=nullptr;
unsigned pulses=0,dpc_queues=0;
void NtPulseEvent(HANDLE,void*){++pulses;}
void KeInsertQueueDpc(int*,void*,void*){++dpc_queues;}
void debugPrint(const char*,...){}
DWORD pb_gr_handler(){mmio.values[NV_PMC_INTR_0]&=~NV_PMC_INTR_0_PGRAPH_PENDING;return 0;}
DWORD pb_fifo_handler(){mmio.values[NV_PMC_INTR_0]&=~NV_PMC_INTR_0_PFIFO_PENDING;return 0;}
'''
exercise = r'''
Result run(unsigned schedule,bool ready,bool debug,unsigned queue,unsigned buffer,bool already_shown){
 mmio=Mmio{};std::fill(pb_BackBufferbReady,pb_BackBufferbReady+3,0);
 std::fill(pb_BackBufferIndex,pb_BackBufferIndex+3,0);
 pb_BackBufferNxt=pb_BackBufferNxtVBL=int(queue);
 pb_vbl_counter=0;pb_debug_screen_active=debug;pb_running=1;pulses=dpc_queues=0;
 if(ready)pb_subprog(PB_FINISHED,buffer,0);
 const DWORD wanted=pb_FBAddr[buffer]&0x03ffffffu;
 const DWORD previous=already_shown?wanted:(pb_FBAddr[(buffer+1)%3]&0x03ffffffu);
 mmio.values[PCRTC_START]=previous;mmio.values[NV_PRMCIO_CRX__COLOR]=0x5a;
 mmio.values[NV_PMC_INTR_0]=NV_PMC_INTR_0_PGRAPH_PENDING;
 if(schedule==0)mmio.values[NV_PMC_INTR_0]|=NV_PMC_INTR_0_PCRTC_PENDING;
 if(schedule!=3){
  check(ISR(nullptr,nullptr));
  if(schedule==1)mmio.values[NV_PMC_INTR_0]|=NV_PMC_INTR_0_PCRTC_PENDING;
  DPC(nullptr,nullptr,nullptr,nullptr);
  if(schedule==2){
   mmio.values[NV_PMC_INTR_0]|=NV_PMC_INTR_0_PCRTC_PENDING;
   check(ISR(nullptr,nullptr));DPC(nullptr,nullptr,nullptr,nullptr);
  }
 }else{
  // Manual drain call with no ISR, as present in SDK FIFO/tile/kill paths.
  mmio.values[NV_PMC_INTR_0]|=NV_PMC_INTR_0_PCRTC_PENDING;
  pb_vbl_handler();
 }
 const bool has_vblank=schedule!=4;
 check(pulses==(has_vblank?1u:0u));check(pb_vbl_counter==pulses);
 check(mmio.values[NV_PRMCIO_CRX__COLOR]==0x5a);
 const bool consumed=has_vblank&&ready;
 check(pb_BackBufferbReady[queue]==(ready&&!consumed?1:0));
 check(pb_BackBufferNxtVBL==int(consumed?(queue+1)%3:queue));
 check(mmio.increments==(consumed?1u:0u));
 check(pb_BackBufferNxt==int(ready?(queue+1)%3:queue));
 if(debug||!ready||!has_vblank)check(mmio.values[PCRTC_START]==previous&&mmio.scanout_writes==0);
 const bool lost=consumed&&!debug&&mmio.values[PCRTC_START]!=wanted;
 const auto writes=mmio.scanout_writes;
 // Once consumed, later VBlanks cannot restore that dropped queue entry.
 mmio.values[NV_PMC_INTR_0]=NV_PMC_INTR_0_PCRTC_PENDING;
 check(ISR(nullptr,nullptr));DPC(nullptr,nullptr,nullptr,nullptr);
 if(lost)check(mmio.values[PCRTC_START]!=wanted);
 return {lost,writes};
}
'''
driver = prelude
for name, body in [('original', parts['vblank']), ('proposed', patched_vblank)]:
    driver += '\nnamespace '+name+' {\n'+support+'\n'+body+'\n'+parts['producer']+'\n'+parts['dpc']+'\n'+parts['isr']+'\n'+exercise+'\n}\n'
driver += r'''
int main(){
 unsigned cases=0,original_lost=0,proposed_lost=0;
 for(unsigned schedule=0;schedule<5;++schedule)
 for(unsigned ready=0;ready<2;++ready)for(unsigned debug=0;debug<2;++debug)
 for(unsigned queue=0;queue<3;++queue)for(unsigned buffer=0;buffer<3;++buffer)
 for(unsigned shown=0;shown<2;++shown){
  ++cases;const auto a=original::run(schedule,ready,debug,queue,buffer,shown);
  const auto b=proposed::run(schedule,ready,debug,queue,buffer,shown);
  original_lost+=a.lost;proposed_lost+=b.lost;
  check(a.lost==((schedule==1||schedule==3)&&ready&&!debug&&!shown));
  check(!b.lost);
  if(schedule==0||schedule==2||schedule==4||debug||!ready)check(a.writes==b.writes);
 }
 check(original_lost==18&&proposed_lost==0);
 std::printf("{\"status\":\"passed\",\"cases\":%u,\"checks\":%u,\"original_lost_flips\":%u,\"proposed_lost_flips\":%u,\"gpu_execution\":false,\"original_handlers_extracted\":true}\n",cases,checks,original_lost,proposed_lost);
}
'''
(OUT/'interleavings.cpp').write_text(driver)
env = dict(os.environ)
env['PATH'] = 'C:/msys64/mingw64/bin' + os.pathsep + env.get('PATH', '')
cmd = ['C:/msys64/mingw64/bin/g++.exe','-std=c++17','-O2','-Wall','-Wextra',
       '-Wno-unused-parameter','-Wno-unused-variable',str(OUT/'interleavings.cpp'),'-o',str(OUT/'interleavings.exe')]
compiled = subprocess.run(cmd,env=env,capture_output=True,text=True)
(OUT/'compile.log').write_text(compiled.stdout+compiled.stderr)
compiled.check_returncode()
run = subprocess.run([str(OUT/'interleavings.exe')],env=env,capture_output=True,text=True)
(OUT/'run.log').write_text(run.stdout+run.stderr)
run.check_returncode()
report = json.loads(run.stdout)
report['source_sha256'] = hashlib.sha256(SDK.read_bytes()).hexdigest()
report['handlers'] = {name:{'sha256':hashlib.sha256(body.encode()).hexdigest(),
    'line':source[:source.index(body)].count('\n')+1} for name,body in parts.items()}
report['patch_sha256'] = hashlib.sha256((OUT/'proposed_pbkit_vblank.patch').read_bytes()).hexdigest()
report['sdk_modified'] = False
report['frt5_modified'] = False
report['scope'] = 'Controlled MMIO interleavings; does not emulate NV2A, prove actual timeout cause, or test interrupt latency.'
(OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
