"""Private, untimed RGB, material and GPU-buffer verification for moving tests."""
import shutil
from pathlib import Path
from boot.stage import substitute as sub
HERE=Path(__file__).resolve().parent


def install(work,folder,late=False,photograph=False):
    h=work/'refresh_probe.h'
    t=sub(h.read_text(),'} RefreshRow;','''    unsigned rgb,variation,stale,materials,constants,material_sum,material_order,binds;
} RefreshRow;''')
    t=sub(t,'REFRESH_BLANKS=8192','REFRESH_BLANKS=16384')
    t=sub(t,'material_order,binds;','material_order,binds,record_version;')
    if late:
        t=sub(t,'binds,record_version;','binds,record_version,banks;')
        t=sub(t,'extern volatile RefreshProbe refresh_probe;', '''extern volatile RefreshProbe * volatile refresh_storage;
#define refresh_probe (*refresh_storage)
int prepare_refresh(void);''')
    h.write_text(t)
    f=work/'refresh_probe.inc'
    t=sub(f.read_text(),'    reusable_vertices=reused_vertices=0;', '''    reusable_vertices=reused_vertices=0;
    old_stream=materials_seen=constant_updates=unordered=binds_seen=0;
    ordered=2166136261u;''')
    t=sub(t,'    current->batches=scene_stats[12];','''    current->batches=scene_stats[12];
    current->rgb=screen_rgb;
    current->variation=screen_count;
    current->stale=old_stream;
    current->materials=materials_seen;
    current->constants=constant_updates;
    current->material_sum=unordered;
    current->material_order=ordered;
    current->binds=binds_seen;
    current->record_version=2;''')
    if late:
        t=sub(t,'    current->record_version=2;', '''    current->record_version=3;
    current->banks=1+(spill_vertices!=NULL);''')
        t=sub(t,'volatile RefreshProbe refresh_probe={0x31504652,REFRESH_TOTAL,sizeof(RefreshRow),0,0,0,0,0};',
            '''// Diagnostic memory is allocated only after the renderer has
// reserved its vertex banks. The Xbox still has only 64 MiB.
volatile RefreshProbe * volatile refresh_storage;
int prepare_refresh(void){
    if(refresh_storage)return 1;
    RefreshProbe *r=VirtualAlloc(NULL,sizeof(RefreshProbe),MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);
    if(!r)return 0;
    memset(r,0,sizeof *r);
    r->magic=0x31504652;r->capacity=REFRESH_TOTAL;r->stride=sizeof(RefreshRow);
    __asm__ __volatile__("" ::: "memory");
    refresh_storage=r;
    return 1;
}''')
    f.write_text(t)
    for file in (h,f):shutil.copyfile(file,folder/file.name)
    f=work/'scenery.inc'
    t=sub(f.read_text(),'                reused_vertices+=obj->count;', '''                reused_vertices+=obj->count;
                if(memcmp((LitVertex*)gpu+gpu_next,stream,obj->count*sizeof(LitVertex)))old_stream++;''')
    f.write_text(t)
    f=work/'video.c'
    t=sub(f.read_text(),'static unsigned reusable_vertices,reused_vertices;', '''static unsigned reusable_vertices,reused_vertices;
static unsigned old_stream,materials_seen,constant_updates,unordered,ordered,binds_seen;
static unsigned screen_rgb,screen_count;''')
    t=sub(t,'static void bind_stream(unsigned stride){','static void bind_stream(unsigned stride){binds_seen++;')
    t=sub(t,'    rgba[7]=1;', '''    rgba[7]=1;
    ++materials_seen;
    unsigned hash=(s->offset*2654435761u)^tests^tint^format^wrap^filter;
    for(int j=0;j<16;j++){
        unsigned word;__builtin_memcpy(&word,rgba+j,4);
        hash=(hash^word)*16777619u;
    }
    unordered+=hash;
    ordered=(ordered^hash)*16777619u;''')
    t=sub(t,'        memcpy(bound.constants,rgba,sizeof rgba);','''        ++constant_updates;
        memcpy(bound.constants,rgba,sizeof rgba);''')
    photo=(HERE/'inspection_frame.inc').read_text().replace('inspection_pixels','turn_picture')
    t=sub(t,'void video_end(void){',(HERE/'screen_check.inc').read_text()+'\n'+photo+'''
void video_end(void){
    if(current){
        screen_rgb=screen_check(&screen_count);
        if(current->frame%REFRESH_BLOCK==25)inspect_frame(20+refresh_probe.done);
    }''')
    if photograph:
        if not late:raise ValueError('Bank diagnostics required')
        scratch=sub(photo,'struct InspectionFrame turn_picture;','struct InspectionFrame * volatile detail_picture;')
        scratch=sub(scratch,'struct InspectionFrame *dest=&turn_picture;', '''if(!detail_picture){
        detail_picture=VirtualAlloc(NULL,sizeof *detail_picture,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);
        if(!detail_picture)return;
    }
    struct InspectionFrame *dest=detail_picture;''')
        t=sub(t,photo,scratch)
        t=sub(t,'        if(current->frame%REFRESH_BLOCK==25)inspect_frame(20+refresh_probe.done);',
            '''        // Selected before replay from the first failing low-cache run.
        static const unsigned char sample[14]={25,25,6,25,25,25,25,12,25,25,34,18,25,22};
        if(current->frame%REFRESH_BLOCK==sample[current->camera])inspect_frame(20+refresh_probe.done);''')
    elif late:
        t=sub(t,photo,'')
        t=sub(t,'        if(current->frame%REFRESH_BLOCK==25)inspect_frame(20+refresh_probe.done);','')
    f.write_text(t)
