from pathlib import Path
import json,struct
from original_properties import Machine,OBJ
HERE=Path(__file__).resolve().parent
def main():
    m=Machine();rows=[];steps=0
    for defaults in(False,True):
        for sequence in((0x12345678,),(0x12345678,0x87654321),(0x12345678,0),(0x100000000,)):
            r=m.apply(0x1c28b0,[(2,value)for value in sequence],defaults);steps+=r['instructions']
            previous=0 if defaults else int.from_bytes(bytes((i*29+0xa5)&255 for i in range(1384,1388)),'little');allocated=0
            for value in sequence:
                if value&0xffffffff:
                    record=r['allocations'][allocated];allocated+=1;raw=bytes.fromhex(record['hex'])
                    assert struct.unpack_from('<I',raw)[0]==previous
                    assert raw[8:16]==bytes(8)and struct.unpack_from('<I',raw,16)[0]==value&0xffffffff
                    assert raw[4:8]+raw[20:]==bytes([0xa5])*16
                    previous=record['address']
                else:previous=0
            assert len(r['allocations'])==allocated and m.load(OBJ+1384,4)==previous
            rows.append(dict(defaults=defaults,sequence=sequence,allocations=r['allocations'],final_handle=previous,instructions=r['instructions']))
    report=dict(status='passed',cases=len(rows),original_instructions=steps,rows=rows,scope='Original15260c->15140c with explicit32-byte allocator. Existing chain handle copied at0,callback at16,userdata64 zero at8; unrelated bytes preserved. Native nonzero setter currently rejects before mutation rather than claiming this allocation path implemented.')
    (HERE/'callback_boundary.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','cases','original_instructions')}))
if __name__=='__main__':main()
