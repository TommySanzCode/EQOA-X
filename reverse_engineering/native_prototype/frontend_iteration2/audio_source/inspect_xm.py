"""Decode the actual custom-XM container and original row event encoding only.
Offsets follow SNDDRV0x888c/0x4fd8/0x57b4; no substitute tracker playback.
"""
from pathlib import Path
import struct,json,hashlib,collections
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    old=ROOT/'native_prototype/front_end_fidelity/media_work';b=(old/'splash_screen.sequence.bin').read_bytes();bank=(old/'splash_screen.samples.bin').read_bytes()
    u16=lambda off:struct.unpack_from('<H',b,off)[0]
    i16=lambda off:struct.unpack_from('<h',b,off)[0]
    u32=lambda off:struct.unpack_from('<I',b,off)[0]
    orders=list(b[0x1c:0x1c+u16(4)]);patterns=[];effects=collections.Counter();volumes=collections.Counter();notes=collections.Counter();used=set();last=0x891c
    for p in range(u16(10)):
        header=0x11c+p*12;rows=u16(header+4);n=u16(header+6);off=0x891c+u32(header+8);end=off+n;at=off;events=[]
        for row in range(rows):
            for ch in range(u16(8)):
                start=at;v=b[at];at+=1;event=[0]*5
                if v&128:
                    for field in range(5):
                        if v&(1<<field):event[field]=b[at];at+=1
                else:event=[v]+list(b[at:at+4]);at+=4
                assert at<=end
                if any(event):events.append({'row':row,'channel':ch,'source_offset':start,'note':event[0],'instrument':event[1],'volume_column':event[2],'effect':event[3],'parameter':event[4]})
                notes[event[0]]+=1;volumes[event[2]]+=1;effects[(event[3],event[4])]+=1
                if event[1]:used.add(event[1])
        assert at==end,(p,at,end);last=max(last,end)
        patterns.append({'index':p,'rows':rows,'byte_count':n,'offset':off,'events':events})
    assert last==len(b)
    instruments=[]
    for n in range(u16(12)):
        off=0xd1c+n*0xe0;count=b[off];base=i16(off+0xda);samples=[]
        for j in range(count):
            so=0x7d1c+(base+j)*24;blocks,loopstart,loopend,flags=struct.unpack_from('<4i',b,so);sampleoff=u32(so+20);size=blocks*16;assert sampleoff+size<=len(bank)
            raw=bank[sampleoff:sampleoff+size];samples.append({'index':base+j,'header_offset':so,'original_block_count':blocks,'original_loop_start_block':loopstart,'original_loop_end_block':loopend,'flags':flags,'sample_count_after_fixup':(blocks-(2 if flags&3==0 else 1))*28,'loop_start_after_fixup':-1 if loopstart==-1 else(loopstart-1)*28,'loop_end_after_fixup':-1 if loopend==-1 else(loopend-1)*28,'volume':b[so+16],'pan':b[so+17],'fine_tune':struct.unpack_from('<b',b,so+18)[0],'relative_note':struct.unpack_from('<b',b,so+19)[0],'bank_offset':sampleoff,'bytes':size,'sha256':sha(raw),'adpcm_flag_counts':dict(collections.Counter(raw[1::16]))})
        instruments.append({'id':n+1,'header_offset':off,'sample_count':count,'sample_base_index':base,'note_sample_map':list(b[off+4:off+100]),'volume_envelope':{'points':b[off+100],'flags':u32(off+104)},'pan_envelope':{'points':b[off+156],'flags':u32(off+160)},'fadeout':u16(off+216),'samples':samples})
    report={'sequence_sha256':sha(b),'sample_bank_sha256':sha(bank),'version':u32(0),'song_length':u16(4),'restart':u16(6),'channels':u16(8),'pattern_count':u16(10),'instrument_count':u16(12),'flags':u16(14),'initial_speed':u16(16),'initial_bpm':u16(18),'orders':orders,'patterns':patterns,'instruments':instruments,'used_instruments':sorted(used),'effect_parameter_histogram':{f'{x:02x}:{y:02x}':n for(x,y),n in sorted(effects.items())},'volume_column_histogram':{f'{x:02x}':n for x,n in sorted(volumes.items())},'row_events_checked':sum(p['rows']for p in patterns)*u16(8),'all_pattern_lengths_and_eof_match':True,'limits':['Decoded event stream and source sample descriptors only; not a music playback implementation.','Original row skip0x55b8 differs from normal decoder on unpacked events (advances6 vs5); do not replace this player with generic XM without proof.']}
    (HERE/'xm_inventory.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in ['song_length','channels','pattern_count','instrument_count','initial_speed','initial_bpm','effect_parameter_histogram','volume_column_histogram','row_events_checked']}))
if __name__=='__main__':main()
