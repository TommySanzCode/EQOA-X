"""Test the lifetime of index lists leased from the circular CPU scenery cache."""
from boot.stage import substitute as sub
import shutil


def install(work,folder,probe=False):
    f=work/'scenery.inc'
    t=sub(f.read_text(),'static unsigned fixed_capacity;', '''static unsigned fixed_capacity;
// Queued indices can refer to the previous lap of the CPU cache.
// A new object can reach those indices long before the next wrap.
static unsigned fixed_pending=~0u;''')
    t=sub(t,'    *record=(FixedRecord){o,fixed_generation,fixed_cursor};',
          '''    if(fixed_cursor+n>fixed_pending)video_world_done();
    *record=(FixedRecord){o,fixed_generation,fixed_cursor};''')
    if probe:
        t=sub(t,'    if(fixed_cursor+n>fixed_pending)video_world_done();',
              '''    if(fixed_cursor+n>fixed_pending){
        if(current)current->preserved++;
        video_world_done();
    }
    if(current)current->scenery_kib=fixed_capacity/1024;''')
    f.write_text(t)
    f=work/'scenery_groups.inc'
    t=sub(f.read_text(),'    schedule.pieces=schedule.groups=0;', '''    fixed_pending=~0u;
    schedule.pieces=schedule.groups=0;''')
    t=sub(t,'    unsigned n=++schedule.pieces;', '''    // Current-lap indices end at or before the write cursor. A wrap
    // drains the entire queue. Until then protect the first older range.
    uintptr_t offset=(uintptr_t)ix-(uintptr_t)fixed_data;
    if(offset>=fixed_cursor&&offset<fixed_pending)fixed_pending=(unsigned)offset;
    unsigned n=++schedule.pieces;''')
    if probe:
        t=sub(t,'static void start_world_groups(','''static uint32_t leased_indices[MAX_PIECES+1];
static unsigned index_digest(const uint16_t *ix,unsigned count){
    unsigned h=2166136261u;
    for(unsigned i=0;i<count;i++)h=(h^ix[i])*16777619u;
    return h;
}
static void start_world_groups(''')
        t=sub(t,'    unsigned n=++schedule.pieces;', '''    unsigned n=++schedule.pieces;
    if(current){
        current->scenery_kib=fixed_capacity/1024;
        leased_indices[n]=index_digest(ix,s->indices);
    }''')
        t=sub(t,'            open=draw_segment(','''            if(current&&leased_indices[k]!=index_digest(p->ix,p->count))current->changed_ix++;
            open=draw_segment(''')
    f.write_text(t)
    if probe:
        h=work/'refresh_probe.h'
        h.write_text(sub(h.read_text(),'record_version,banks;', 'record_version,banks,preserved,changed_ix,scenery_kib;'))
        f=work/'refresh_probe.inc'
        f.write_text(sub(f.read_text(),'current->record_version=3;', 'current->record_version=4;'))
        for src in (f,h):shutil.copyfile(src,folder/src.name)
