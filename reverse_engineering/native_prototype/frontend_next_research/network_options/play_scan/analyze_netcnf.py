"""Bounded NETCNF count/list/read export; no native configuration is accessed."""
from pathlib import Path
import json,subprocess
from analyze_scanner import HERE,ROOT,sha
def main():
    source=ROOT/'extracted/MODULES/NETCNF.IRX'
    expected='77b1bc3ee298cac40f7db973b19b1e5a995a28bddda0927510152dfbd80e3fc5'
    assert sha(source)==expected
    assert not (HERE/'ghidra_project/PlayScanNET.gpr').exists()
    args=json.loads((HERE/'analysis_run.json').read_text())['command']
    args=[str(HERE/'netcnf.log') if x==str(HERE/'ghidra.log') else
          str(HERE/'netcnf.scripts.log') if x==str(HERE/'scripts.log') else
          'PlayScanNET' if x=='PlayScan' else x for x in args]
    args[args.index('-import')+1]=str(source)
    index=args.index('-postScript');args[index+1:index+3]=['ExportNetSelected.java',str(HERE/'netcnf_export_01'),'368,3e0,464','calls']
    with (HERE/'netcnf.headless.log').open('w')as log:result=subprocess.run(args,stdout=log,stderr=subprocess.STDOUT)
    assert sha(source)==expected
    (HERE/'netcnf_analysis_run.json').write_text(json.dumps({'exit_code':result.returncode,'command':args,
        'source_sha256':expected,'source_unchanged':True,'scope':'Static selected original NETCNF count/list/read and direct callees.'},indent=2)+'\n')
    print(json.dumps({'exit_code':result.returncode,'export':str(HERE/'netcnf_export_01')}))
    raise SystemExit(result.returncode)
if __name__=='__main__':main()
