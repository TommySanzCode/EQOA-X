"""Apply a delivery test only to a scratch copy of the 06f renderer."""
from pathlib import Path
import shutil
from boot.stage import substitute as sub
HERE=Path(__file__).resolve().parent
BUDGET={'send2':256,'send4':512,'send8':1024,'send16':2048,'send32':4096}


def renderer(work,limit,trial):
    path=work/'command_stream.h'
    s=path.read_text()
    s=sub(s,'static uint32_t *command_start,*command_next;', '''static uint32_t *command_start,*command_next;
void frontiers_continue(uint32_t *end);
static unsigned pending_words;
static inline void field_continue(void){
    unsigned total=pending_words+(unsigned)(command_next-command_start);
    if(total+128u<=BUDGET){
        frontiers_continue(command_next);
        pending_words=total;
    }else{
        pb_end(command_next);
        pending_words=0;
    }
    command_start=command_next=NULL;
}'''.replace('BUDGET',str(limit)+'u'))
    s=sub(s,'        pb_end(command_next);\n        command_start=command_next=NULL;',
          '        pb_end(command_next);\n        pending_words=0;\n        command_start=command_next=NULL;')
    s=sub(s,'reserve>128)field_flush();','reserve>128)field_continue();')
    if trial:
        s=sub(s,'static unsigned pending_words;', '''#include "refresh_probe.h"
static unsigned packet_words,packet_blocks,packet_sends,packet_largest;
static unsigned pending_words;
static inline void packet(unsigned total,unsigned sent){
    packet_words+=(unsigned)(command_next-command_start);
    packet_blocks++;
    packet_sends+=sent;
    if(total>packet_largest)packet_largest=total;
}''')
        s=sub(s,'    if(total+128u<=','    if(refresh_method&&total+128u<=')
        s=sub(s,'        frontiers_continue(command_next);','        packet(total,0);\n        frontiers_continue(command_next);')
        s=sub(s,'    }else{\n        pb_end(command_next);','    }else{\n        packet(total,1);\n        pb_end(command_next);')
        s=sub(s,'    if(command_start){','    if(command_start){\n        packet(pending_words+(unsigned)(command_next-command_start),1);')
    path.write_text(s)


def probe(work,folder,mode):
    renderer(work,BUDGET[mode],True)
    h=work/'refresh_probe.h'
    h.write_text(sub(h.read_text(),'} RefreshRow;',
        '    unsigned words,blocks,sends,largest,world_ms,actors_ms,sky_ms,batches;\n} RefreshRow;'))
    p=work/'refresh_probe.inc'
    t=sub(p.read_text(),'    current->camera=selected;', '''    packet_words=packet_blocks=packet_sends=packet_largest=0;
    current->camera=selected;''')
    t=sub(t,'    current->submit_ms=GetTickCount();','''    current->submit_ms=GetTickCount();
    current->words=packet_words;
    current->blocks=packet_blocks;
    current->sends=packet_sends;
    current->largest=packet_largest;
    current->world_ms=scene_stats[4];
    current->actors_ms=scene_stats[5];
    current->sky_ms=scene_stats[3];
    current->batches=scene_stats[12];''')
    p.write_text(t)
    for f in (h,p):shutil.copyfile(f,folder/f.name)


def driver(trace,work):
    # Unconditional 06f release decision in both timing arms.
    target='static void pb_vbl_handler(void)'
    program=(work/'flip_release.inc').read_text()
    trace=sub(trace,target,program+'\n'+target)
    trace=sub(trace,'if (pb_BackBufferbReady[next]==1)',
              'if (pb_BackBufferbReady[next]==1 && allow_display_release(next))')
    return trace+'\n'+(HERE/'continue_driver.inc').read_text()
