"""Pin installed backend source/objects and export the audited lifecycle path.

No hardware execution, original-game execution or vendor mutation.
"""
from pathlib import Path
import hashlib,json,re,subprocess
HERE=Path(__file__).resolve().parent;BASE=HERE.parents[2];ROOT=HERE.parents[4]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    sdk=ROOT/'vendor/nxdk'
    paths=['lib/sdl/SDL2/src/audio/SDL_audio.c','lib/sdl/SDL2/src/audio/xbox/SDL_xboxaudio.c',
        'lib/sdl/SDL2/src/audio/xbox/SDL_xboxaudio.h','lib/hal/audio.c','lib/hal/audio.h',
        'lib/sdl/SDL2/src/audio/SDL_audio.obj','lib/sdl/SDL2/src/audio/xbox/SDL_xboxaudio.obj','lib/hal/audio.obj',
        'lib/libSDL2.lib','lib/libnxdk_hal.lib']
    pins={p:sha(sdk/p)for p in paths}
    previous=ROOT/'native_prototype/frontend_iteration2/xbox/build_report.json'
    sealed=json.loads(previous.read_text())
    for p in ['lib/libSDL2.lib','lib/libnxdk_hal.lib']:assert pins[p]==sealed['sdk_archives'][p],p
    source=(sdk/'lib/hal/audio.c').read_text()
    assert '(analogBufferCount > digitalBufferCount)'in source and '(digitalBufferCount > analogBufferCount)'in source
    assert source.index('analogBufferCount++;')<source.index('digitalBufferCount++;')
    header=(sdk/'lib/sdl/SDL2/src/audio/xbox/SDL_xboxaudio.h').read_text()
    assert re.search(r'#define BUFFER_COUNT 2\b',header)
    driver=(sdk/'lib/sdl/SDL2/src/audio/xbox/SDL_xboxaudio.c').read_text()
    assert 'SDL_SemWait(_this->hidden->playsem)'in driver and 'XAudioInit(16, 2, NULL, NULL)'in driver
    cpp=BASE/'xbox/audio_output.cpp'
    assert not re.search(r'\bSDL_(?:CloseAudioDevice|QuitSubSystem)\s*\(',cpp.read_text())
    for name,path,first,last in [
        ('SDL_audio_worker','lib/sdl/SDL2/src/audio/SDL_audio.c',692,794),
        ('SDL_audio_close','lib/sdl/SDL2/src/audio/SDL_audio.c',1120,1163),
        ('SDL_audio_pause','lib/sdl/SDL2/src/audio/SDL_audio.c',1539,1554),
        ('SDL_xboxaudio','lib/sdl/SDL2/src/audio/xbox/SDL_xboxaudio.c',1,165),
        ('XAudio_HAL','lib/hal/audio.c',1,290)]:
        lines=(sdk/path).read_text().splitlines();(HERE/(name+'.excerpt.txt')).write_text('Original installed source: '+path+'\n'+''.join(f'{i+1}: {lines[i]}\n'for i in range(first-1,min(last,len(lines)))))
    disassembler='C:/msys64/mingw64/bin/llvm-objdump.exe'
    for name,path,symbols in [('HAL','lib/hal/audio.obj','_XAudioInit,_ISR@8,_XAudioProvideSamples'),
        ('SDL_xbox','lib/sdl/SDL2/src/audio/xbox/SDL_xboxaudio.obj','_XBOXAUDIO_CloseDevice,_XBOXAUDIO_WaitDevice,_XBOXAUDIO_OpenDevice')]:
        command=[disassembler,'-dr','--disassemble-symbols='+symbols,str(sdk/path)]
        run=subprocess.run(command,capture_output=True,text=True,check=True);(HERE/(name+'.instructions.txt')).write_text(run.stdout)
    result={'status':'passed','sdk_inputs':pins,'FRT2_build_report_sha256':sha(previous),
        'native_inputs':{str(p.relative_to(BASE)):sha(p)for p in [cpp,BASE/'xbox/audio_output.hpp',BASE/'xbox/audio_completion.hpp']},
        'physical_buffer_count':2,'descriptor_ring_slots':32,'fence':{'callbacks':4,'minimum_analog_CIV_advance':3,'minimum_digital_CIV_advance':3,'default_timeout_ms':500},
        'old_FRT2_linked_addresses':{'SDL_CloseAudioDevice':'0x36420','SDL_RunAudio':'0x36c90','XBOXAUDIO_CloseDevice':'0x514f0','XBOXAUDIO_WaitDevice':'0x51550','XAudioInit':'0x69460'},
        'limits':['Log ending at movie_begin does not establish the exact crash site.','DMA-buffer progression is observed; NVIDIA codec/FIFO drain timing and physical analog silence are not measured.','Initial SDL_OpenAudioDevice still uses the existing vendor initialization path; internal partial-open cleanup is outside this mitigation.','No vendor or FRT2 files modified.']}
    assert pins=={p:sha(sdk/p)for p in paths}
    (HERE/'backend_evidence.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'status':'passed','sdk_files_pinned':len(pins),'FRT2_archive_pins_match':True}))
if __name__=='__main__':main()
