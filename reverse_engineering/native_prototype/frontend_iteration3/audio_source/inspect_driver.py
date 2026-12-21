"""Inventory original SNDDRV IRX bytes and ELF symbols without execution."""
from pathlib import Path
import hashlib,json,struct
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    out=[]
    for module in ['MODULES','MODULES2']:
        p=ROOT/'extracted'/module/'SNDDRV.IRX';b=p.read_bytes();assert b[:6]==b'\x7fELF\x01\x01'
        shoff=struct.unpack_from('<I',b,32)[0];size,count,names=struct.unpack_from('<HHH',b,46)
        sections=[struct.unpack_from('<10I',b,shoff+i*size) for i in range(count)]
        strings=b[sections[names][4]:sections[names][4]+sections[names][5]]
        def name(off):return strings[off:strings.index(0,off)].decode('ascii','replace')
        sect=[];symbols=[]
        for index,s in enumerate(sections):
            sect.append({'index':index,'name':name(s[0]),'type':s[1],'flags':s[2],'address':hex(s[3]),'offset':s[4],'bytes':s[5]})
            if s[1]==2:
                st=sections[s[6]];table=b[st[4]:st[4]+st[5]]
                for off in range(s[4],s[4]+s[5],s[9]):
                    n,value,nbytes,info,other,section=struct.unpack_from('<IIIBBH',b,off)
                    symbols.append({'name':table[n:table.index(0,n)].decode('ascii','replace'),'value':hex(value),'bytes':nbytes,'info':info,'section':section})
        out.append({'module':module,'path':str(p.relative_to(ROOT)),'sha256':sha(b),'bytes':len(b),'sections':sect,'symbols':symbols})
    (HERE/'driver_inventory.json').write_text(json.dumps(out,indent=2)+'\n')
    for x in out:print(json.dumps({'module':x['module'],'sections':x['sections'],'symbols':x['symbols'][:18],'symbol_count':len(x['symbols'])}))
if __name__=='__main__':main()
