"""Build a private, controlled storage test. No changes to playtest media."""
from pathlib import Path
import shutil
from boot.stage import substitute as sub
from reviewed import checked_06d

HERE=Path(__file__).resolve().parent


def prepare(work,folder):
    control=checked_06d()
    trial=HERE/'runs/boot-focus/transfer134'
    for k in ['media.cpp','region.cpp','mesh_stream.hpp']:
        shutil.copyfile(trial/k,work/k)
    old=(control/'mesh_stream.hpp').read_text().replace('namespace mesh_stream','namespace old_stream')
    for path in (work,folder):
        (path/'old_stream.hpp').write_text(old)
    f=work/'region.cpp'
    code=sub(f.read_text(),'#include "mesh_stream.hpp"','#include "mesh_stream.hpp"\n#include "old_stream.hpp"\nextern "C" unsigned read_variant;')
    code=sub(code,'next->model.at-(item.at+item.bytes)<=mesh_stream::nearby',
             'next->model.at-(item.at+item.bytes)<=((read_variant&2)?mesh_stream::nearby:0)')
    code=sub(code,'checked_until=mesh_stream::limit(&pending_model,end,visible_model,mesh_stream::nearby);',
             '''checked_until=(read_variant&2)?mesh_stream::limit(&pending_model,end,visible_model,mesh_stream::nearby):
                                                 old_stream::limit(&pending_model,end,visible_model);''')
    f.write_text(code)
    f=work/'media.cpp'
    with f.open('a') as dst:
        dst.write('''
extern "C" void trial_empty_world(){
    window.reset();
    for(auto &e:cache)if(e.kind==MEDIA_WORLD)e.turn=0;
}
''')
    f=work/'disk.hpp'
    code=sub(f.read_text(),'namespace client {','extern "C" unsigned read_variant;\nnamespace client {')
    code=sub(code,'        bool ok=SetFilePointer(handle,(LONG)at,nullptr,FILE_BEGIN)==at &&',
             '''        bool ok;
        if(read_variant&1){
            // nt_file_open requests FILE_SYNCHRONOUS_IO_NONALERT.
            OVERLAPPED req={};
            req.Offset=at;
            ok=ReadFile(handle,dest,n,&got,&req)&&got==n;
        }else ok=SetFilePointer(handle,(LONG)at,nullptr,FILE_BEGIN)==at &&''')
    f.write_text(code)
    shutil.copyfile(f,folder/f.name)
    f=work/'scene_replay.inc'
    code=sub(f.read_text(),'static void compare_scene(', (HERE/'read_probe.inc').read_text()+'\nstatic void compare_scene(')
    code=code[:code.index('    if(hit(X)){selected=')]+code[code.index('    if(!loaded){'):]
    code=sub(code,'    media_render(view.camera_origin,view.combined,limit);',
             '''    transfer_test::open();
    media_render(view.camera_origin,view.combined,limit);
    transfer_test::close(selected);''')
    code=code[:code.index('    for(unsigned i=0;i<shot.count;i++){')]+'    scene_phase(5);\n'+code[code.index('    scene_phase(6);'):]
    code=sub(code,'    scene_phase(9);','    scene_phase(9);\n    transfer_test::advance(selected,loaded);')
    f.write_text(code)
