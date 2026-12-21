"""Recover and verify the complete initial-node30 MCERR transition closure.

Reference only. This does not format, prepare, reserve space, or claim storage
success; no FRT5 files are written.
"""
from pathlib import Path
import hashlib,json,re
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
SOURCE=ROOT/'native_prototype/frontend_iteration4/storage_source'
MAP={20:0xa01378,21:0xa01550,22:0xa016e8,30:0xa019e0,50:0xa01ba0,52:0xa01dd8,54:0xa01f08,60:0xa02088,61:0xa022d8,62:0xa025d0,63:0xa028e8,64:0xa02b68}
EDGES={20:[30],21:[30],22:[30],30:[20,50,60,61,63],50:[21,52,54],52:[30,54],54:[20,30],60:[20,21,30],61:[22,30,62],62:[60,63,64],63:[64],64:[20,30,62]}
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    rel=(ROOT/'module_research/recovered_AUT/MCERR.REL').read_bytes()
    old=json.loads((SOURCE/'mcerr_source_evidence.json').read_text())
    assert sha(rel)==old['input_sha256']['MCERR.REL']
    records={int(r['va'],16):r for r in old['functions']};nodes=[]
    for node,va in MAP.items():
        r=records[va];offset=int(r['offset'],16);b=rel[offset:offset+r['bytes']]
        assert sha(b)==r['original_sha256']
        assert b==(SOURCE/f'{va:08x}.original_mips.bin').read_bytes()
        source=(SOURCE/f'{va:08x}.c').read_text()
        edges=sorted({int(x,0)for x in re.findall(r'FUN_00a002b0\(param_1,\s*(0x[0-9a-f]+|[0-9]+)\)',source)})
        complete=sorted({int(x,0)for x in re.findall(r'FUN_00a002c0\(param_1,\s*(0x[0-9a-f]+|[0-9]+)\)',source)})
        assert edges==EDGES[node],(node,edges,EDGES[node])
        assert complete==([1]if node==63 else []),(node,complete)
        assert all(t in MAP for t in edges)
        nodes.append({'node':node,'analysis_va':hex(va),'rel_offset':hex(offset),'bytes':r['bytes'],'original_sha256':sha(b),'decompilation_sha256':sha(source.encode()),'transitions':edges,'completion_results':complete})
    reachable={30};changed=True
    while changed:
        old_set=reachable.copy()
        for n in old_set:reachable.update(EDGES[n])
        changed=old_set!=reachable
    assert reachable==set(MAP)
    paths={p.name:sha(p.read_bytes())for p in [SOURCE/'00a03020.c',SOURCE/'00a002b0.c',SOURCE/'00a002c0.c',SOURCE/'00a03380.c',SOURCE/'00803be8.c',SOURCE/'mcerr_source_evidence.json']}
    report={'status':'verified source transition closure','nodes':nodes,'node_count':len(nodes),'reachable_from_30':sorted(reachable),'all_outgoing_edges_accounted_for':True,
        'source_words':sum(n['bytes']//4 for n in nodes),'original_mc_rel_sha256':sha(rel),'supporting_inputs':paths,
        'services_required':['status with free KiB','is_prepared marker read','format','prepare product directory/resources','reserve/pad 3000 KiB async','async_idle','product id','write product marker','save options','timer/session-key commit','write session.id'],
        'original_execution':False,'target_execution':False,'implemented_in_FRT5':False}
    (HERE/'NODE30_CONTRACT.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items()if k not in ['nodes','supporting_inputs']}))
if __name__=='__main__':main()
