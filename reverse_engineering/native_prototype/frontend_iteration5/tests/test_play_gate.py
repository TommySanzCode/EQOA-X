"""Run the source-word oracle and require the integrated FRT5 header to match."""
from pathlib import Path
import hashlib,json,subprocess,sys
HERE=Path(__file__).resolve().parent;FRT=HERE.parent
RESEARCH=FRT.parent/'frontend_next_research'
def main():
    active=FRT/'native/play_gate.hpp';oracle=RESEARCH/'play_gate.hpp'
    assert active.read_bytes()==oracle.read_bytes(),'FRT5 gate differs from source-word oracle input'
    subprocess.run([sys.executable,str(RESEARCH/'test_play_gate.py')],check=True)
    report=json.loads((RESEARCH/'verification.json').read_text())
    assert active.read_bytes()==oracle.read_bytes()
    report['frt5_integrated_header_sha256']=hashlib.sha256(active.read_bytes()).hexdigest()
    report['frt5_source_header_matches_oracle']=True
    out=HERE/'play_gate_host';out.mkdir(exist_ok=True)
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
