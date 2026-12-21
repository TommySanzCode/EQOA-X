"""Generate original splash-only tracker data, keeping source offsets and banks."""
from pathlib import Path
import json,struct,hashlib
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];NATIVE=HERE.parent/'native'
def main():
    d=json.loads((HERE/'xm_inventory.json').read_text());old=ROOT/'native_prototype/front_end_fidelity/media_work';bank=(old/'splash_screen.samples.bin').read_bytes();driver=(ROOT/'extracted/MODULES2/SNDDRV.IRX').read_bytes()
    assert d['flags']==1 and d['initial_speed']==5 and d['initial_bpm']==63
    for pattern in d['patterns']:
        for e in pattern['events']:
            assert 0<=e['note']<=97 and 0<=e['instrument']<=9
            assert e['volume_column']==0 or 0x10<=e['volume_column']<=0x50
            assert (e['effect']==0 and e['parameter']==0) or e['effect']==8 or (e['effect']==14 and e['parameter']>>4==8)
    lines=['// Generated exact original splash_screen data; source provenance in audio_source/.','#pragma once','#include "ui_audio.hpp"','namespace eqoa_frontend { namespace ui_audio {']
    for instrument in d['instruments']:
        assert instrument['sample_count']==1 and instrument['volume_envelope']['flags']==0 and instrument['pan_envelope']['flags']==0
        n=instrument['id'];s=instrument['samples'][0];b=bank[s['bank_offset']:s['bank_offset']+s['bytes']]
        lines.append('static const uint8_t music_bank_%d[]={%s};'%(n,','.join(str(x)for x in b)))
    lines.append('static const Resource music_resources[]={')
    for i in d['instruments']:
        n=i['id'];lines.append('{%d,music_bank_%d,sizeof(music_bank_%d),1.0f},'%(100+n,n,n))
    lines+=['};','struct SampleSettings {int relative_note,fine_tune,volume,pan,flags,length;};','static const SampleSettings sample_settings[]={']
    for i in d['instruments']:
        s=i['samples'][0];lines.append('{%d,%d,%d,%d,%d,%d},'%(s['relative_note'],s['fine_tune'],s['volume'],s['pan'],s['flags'],s['sample_count_after_fixup']))
    lines+=['};','static const uint8_t music_events[320][9][5]={']
    for p in d['patterns']:
        for row in range(p['rows']):
            cells=[[0]*5 for _ in range(9)]
            for e in p['events']:
                if e['row']==row:cells[e['channel']]=[e[k]for k in ['note','instrument','volume_column','effect','parameter']]
            lines.append('{'+','.join('{'+','.join(str(x)for x in c)+'}'for c in cells)+'},')
    lines+=['};']
    # Original static .data table at module address0x10340 (file offset+160).
    freq=driver[0x10340+160:0x10340+160+768*4];values=struct.unpack('<768I',freq)
    lines.append('static const uint32_t linear_frequency[768]={'+','.join(str(x)for x in values)+'};')
    lines+=['}}'];(NATIVE/'ui_music_data.hpp').write_text('\n'.join(lines)+'\n')
    (HERE/'linear_frequency.original.bin').write_bytes(freq)
    (HERE/'music_table_evidence.json').write_text(json.dumps({'module_address':'0x10340','file_offset':0x10340+160,'bytes':len(freq),'sha256':hashlib.sha256(freq).hexdigest(),'rows':320,'channels':9,'instruments':9},indent=2)+'\n');print('Original music banks,2880events,768frequency words packed')
if __name__=='__main__':main()
