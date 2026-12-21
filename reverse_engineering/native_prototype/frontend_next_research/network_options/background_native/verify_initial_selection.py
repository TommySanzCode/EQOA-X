"""Pin original initial-screen selection chain and execute its converter ABI."""
from pathlib import Path
import hashlib,json,struct,sys
HERE=Path(__file__).resolve().parent
from test_native import Converter,FONT,OUT
sys.path.insert(0,str(HERE.parent/'font_render_contract'))
from source_tools import original,offset
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    original_bytes=original();initial=HERE.parent/'initial_screen'
    initial_evidence=initial/'source_evidence.json';evidence=json.loads(initial_evidence.read_text())
    pins={str(initial_evidence):sha(initial_evidence)};functions=[]
    for address in (0x102fd0,0x1023f0,0x11b810,0x11ba68,0x108dd8):
        row=next(r for r in evidence['functions'] if int(r['address'],16)==address)
        path=initial/'source'/f'{address:08x}.original_mips.bin'
        code=initial/'source'/f'{address:08x}.analysis.c'
        data=path.read_bytes();start=offset(original_bytes,address,len(data))
        assert data==original_bytes[start:start+len(data)]
        assert sha(path)==row['original_sha256'] and sha(code)==row['pseudocode_sha256']
        functions.append(dict(address=address,bytes=len(data),original_sha256=sha(path)))
        pins.update({str(path):sha(path),str(code):sha(code)})
    local=json.loads((HERE/'source_evidence_v2.json').read_text())
    entry=next(r for r in local['functions'] if r['address']==0x118350)
    binary=HERE/'source_v2/00118350.bin';raw=binary.read_bytes();assert sha(binary)==entry['sha256']
    program={a:struct.unpack_from('<I',raw,a-0x118350)[0] for a in entry['word_addresses']}
    machine=Converter(program,b'');calls=[]
    def api(target):
        assert target==0x1196d0
        registers=machine.r[4:12]
        stack=[machine.load(machine.r[29]+8*i,4) for i in range(5)]
        assert registers==[640,448,FONT,0,0,640,448,640]
        assert stack==[448,OUT,0,1,1]
        calls.append(dict(target=target,register_arguments=registers,stack_arguments=stack))
    machine.api=api
    for i,value in enumerate((640,448,OUT,0)):machine.store(0x20000+8*i,4,value)
    result,instructions=machine.invoke(0x118350,640,448,FONT,24,0,0,640,448)
    assert result==1 and len(calls)==1
    pins.update({str(p):sha(p) for p in (Path(__file__),HERE/'test_native.py',binary,HERE/'source_evidence_v2.json')})
    report=dict(schema=1,status='passed',initial_chain=functions,original_converter_call=calls[0],
        original_instructions=instructions,original_initial_path='cdrom0:\\NETGUI\\BG.RGB;1',
        source_region=0,source_scroll_direction=0,source_alpha_input=0,
        source_pins=pins,
        limit='Static original configuration/call chain and one original converter ABI execution. External allocation/file APIs and initial widget display/upload timing remain unexecuted.')
    output=HERE/'initial_selection_verification.json'
    with output.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
    print(json.dumps(dict(status='passed',initial_functions=len(functions),original_instructions=instructions)))
if __name__=='__main__':main()
