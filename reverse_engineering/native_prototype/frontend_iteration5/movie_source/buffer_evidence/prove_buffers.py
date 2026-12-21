"""Verify original movie input buffers and refill callback instructions."""
from pathlib import Path
import csv, hashlib, json, re, struct, subprocess
HERE=Path(__file__).resolve().parent;BASE=HERE.parents[1];ROOT=HERE.parents[3]
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    paths=[ROOT/'module_research/recovered_AUT/SUPPORT.REL',ROOT/'game_modules/CLIENT.analysis.elf',ROOT/'game_modules/CLIENT.analysis.patches.json',ROOT/'decompiled/client_engine/decompiled.c',ROOT/'decompiled/client_engine/functions.tsv']
    raw=paths[0].read_bytes();elf=paths[1].read_bytes();patches={p['source_offset']:p for p in json.loads(paths[2].read_text())if p['module']=='SUPPORT'}
    ph=struct.unpack_from('<I',elf,28)[0];sz,n=struct.unpack_from('<HH',elf,42);segs=[struct.unpack_from('<8I',elf,ph+i*sz)for i in range(n)]
    sizes={int(r['address'],16):int(r['body_bytes'])for r in csv.DictReader(paths[4].open(),delimiter='\t')}
    text=paths[3].read_text();ms=list(re.finditer(r'/\* ===== ([0-9a-f]{8}) (.*?) ===== \*/',text));bs={int(m[1],16):text[m.start():ms[i+1].start()if i+1<len(ms)else len(text)]for i,m in enumerate(ms)}
    records=[];focus=[]
    for va in [0x8dcc00,0x8dce20,0x8dcf80,0x8dd038,0x8dd198,0x8ddb40]:
        nb=0x148 if va==0x8dcc00 else sizes[va];off=va-0x800000;b=raw[off:off+nb];seg=next(s for s in segs if s[0]==1 and s[2]<=va and va+nb<=s[2]+s[4]);relocs=[]
        for k in range(0,nb,4):
            word=struct.unpack_from('<I',b,k)[0];expected=word
            if off+k in patches:p=patches[off+k];assert p['old_word']==word;expected=p['new_word'];relocs.append(p)
            assert struct.unpack_from('<I',elf,seg[1]+va-seg[2]+k)[0]==expected
        (HERE/f'{va:08x}.original.bin').write_bytes(b)
        records.append({'address':hex(va),'bytes':nb,'sha256':sha(b),'relocations':relocs})
        if va in bs:focus.append(bs[va])
    (HERE/'buffer_focus.c').write_text('\n'.join(focus))
    # LLVM does not recognize every PS2 MMI save/restore; raw bytes remain proof.
    cmd=['C:/msys64/mingw64/bin/llvm-objdump.exe','-d','--start-address=0x8dcc00','--stop-address=0x8dcd48',str(paths[1])]
    p=subprocess.run(cmd,capture_output=True,text=True);assert p.returncode==0,p.stderr;(HERE/'video_callback.instructions.txt').write_text(p.stdout)
    record={'status':'passed','inputs':{str(p.relative_to(ROOT)):sha(p.read_bytes())for p in paths},'functions':records,
        'original_words':sum(r['bytes']//4 for r in records),'relocation_words':sum(len(r['relocations'])for r in records),
        'mpeg_work_bytes':0x13c768,'picture_bytes':0x118000,'image_tags_bytes':0x34a00,'compressed_video_ring_bytes':0x30000,
        'temporary_file_chunk_bytes':0x4000,'ee_audio_ring_bytes':0xc000,'iop_audio_ring_bytes':0x6000,
        'ipu_max_transfer_bytes':0x1000,'ipu_alignment_bytes':16,'initial_video_write_ahead_bytes':16,
        'pts_capacity':'No separate caller-selected PTS ring or capacity is present in these routines.',
        'limits':['Source capacities and control flow; not Xbox timing or decoder-memory parity.','Raw0x8dcc00 callback is not a separate function in the old decompiler export; its verified instructions are included.','LLVM mislabels some PS2 MMI saves/restores; their original words are preserved unchanged.']}
    (HERE/'source.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:record[k]for k in ['status','original_words','relocation_words','compressed_video_ring_bytes']}))
if __name__=='__main__':main()
