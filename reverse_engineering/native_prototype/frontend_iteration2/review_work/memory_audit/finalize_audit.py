from pathlib import Path
import hashlib,json,re,sys
HERE=Path(__file__).resolve().parent;M=HERE.parents[1];ROOT=M.parents[1]
images=json.loads((HERE/'image_snapshot.json').read_text())
layout=json.loads((HERE/'layout.json').read_text())
frames=json.loads((HERE/'stack_frames.json').read_text())
chain_names=[('main','main'),('probe','runtime_begin_startup'),('probe','runtime_initialize'),('renderer','?blit@Renderer')]
chain=[]
for unit,name in chain_names:
    found=[r for r in frames if r['unit']==unit and (r['name'].endswith(':main') if name=='main' else name in r['name'])]
    assert len(found)==1,(unit,name,found)
    chain.append({'name':name,'bytes':found[0]['bytes']})
chain_sum=sum(x['bytes'] for x in chain)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
items={
 'linked_image':images['pe']['image_size'],
 'decoder_heap_requests_with_alignment':2531605,
 'hal_framebuffer':640*480*4,
 'pbkit_color_buffers':3*640*480*4,
 'pbkit_depth_stencil':640*480*4,
 'pbkit_pushbuffer':512*1024+8*1024,
 'pbkit_dma_requested_bytes':3*32,
 'sdl_hardware_buffers':2*1024*4,
 'sdl_work_buffer':1024*4,
 'movie_software_queue_payload':6144*4,
 'main_and_audio_thread_stacks':2*65536,
}
result={'status':'STATIC_BUDGET_NOT_TARGET_TELEMETRY','final_image_requested':'--final-image' in sys.argv,
 'image_snapshot':images,'i386_types':layout['sizes_i386'],
 'startup_chain_reported_frames':chain,
 'startup_frame_sum':chain_sum,'largest_direct_gs_helper_frame':76,'stack_limit':65536,
 'unmeasured_stack':'ABI/call overhead, CRT entry, SDK and kernel callees; not an exhaustive callgraph or hardware high-water mark.',
 'identified_allocations_bytes':items,'identified_total_bytes':sum(items.values()),'identified_total_MiB':sum(items.values())/1048576,
 'unmeasured_memory':'Kernel and loader residency, GPU instance-memory claim, USB and other SDK threads, TLS, SDL bookkeeping, allocator/page granularity; source snapshot and linked image may differ unless final-image flag is supplied.',
 'source_snapshot':{'manifest':'layout.json','sha256':sha(HERE/'layout.json')},
 'sdk_source_pins':{}}
for rel in ['vendor/nxdk/bin/nxdk-link','vendor/nxdk/tools/cxbe/Xbe.cpp','vendor/nxdk/lib/winapi/thread.c','vendor/nxdk/lib/xboxrt/c_runtime/check_stack.c','vendor/nxdk/lib/pbkit/pbkit.c','vendor/nxdk/lib/pbkit/pbkit_pushbuffer.h','vendor/nxdk/lib/hal/video.c','vendor/nxdk/lib/hal/audio.c','vendor/nxdk/lib/sdl/SDL2/src/audio/SDL_audio.c','vendor/nxdk/lib/sdl/SDL2/src/audio/xbox/SDL_xboxaudio.c','vendor/nxdk/lib/sdl/SDL2/src/audio/xbox/SDL_xboxaudio.h','vendor/nxdk/lib/pdclib/functions/_dlmalloc/malloc.c']:
    result['sdk_source_pins'][rel]=sha(ROOT/rel)
(HERE/'budget.json').write_text(json.dumps(result,indent=2)+'\n')
focus=[]
for name,needles in [('probe',['runtime_initialize','runtime_begin_startup','runtime_finish_movie']),('renderer',['Renderer::blit']),('main',['<main>']),('movie_xbox',['movie_play_file'])]:
    lines=(HERE/f'{name}.disassembly.txt').read_text().splitlines();starts=[i for i,l in enumerate(lines) if re.match(r'^[0-9a-f]+ <',l)]
    for index,i in enumerate(starts):
        if any(n in lines[i] for n in needles):
            end=starts[index+1] if index+1<len(starts) else len(lines)
            focus.append(f'INPUT {name}.obj SHA256 {sha(HERE/(name+".obj"))}')
            focus.extend(lines[i:end]);focus.append('')
(HERE/'disassembly_focus.txt').write_text('\n'.join(focus))
manifest={str(p.relative_to(HERE)):sha(p) for p in HERE.rglob('*') if p.is_file() and p.name!='manifest.json'}
(HERE/'manifest.json').write_text(json.dumps({'files':manifest},indent=2)+'\n')
print(json.dumps({'identified_total_MiB':result['identified_total_MiB'],'stack_frame_sum':chain_sum,'final_image_requested':result['final_image_requested'],'manifest_sha256':sha(HERE/'manifest.json')}))
