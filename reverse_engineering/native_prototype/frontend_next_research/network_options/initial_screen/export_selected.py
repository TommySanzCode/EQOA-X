"""Read-only follow-up export from the existing NTGUI project, without reanalysis."""
from pathlib import Path
import argparse,json,subprocess
from analyze_initial import HERE,ROOT,sha

def main():
    p=argparse.ArgumentParser();p.add_argument('name');p.add_argument('addresses');p.add_argument('--calls',action='store_true');p.add_argument('--refs',action='store_true');a=p.parse_args()
    if not a.name.replace('_','').isalnum():raise ValueError('One local output component required')
    out=HERE/a.name
    if out.exists():raise FileExistsError('Preserve previous exports')
    script='ExportReferences.java'if a.refs else'ExportSelected.java'
    previous=json.loads((HERE/'analysis_run.json').read_text());args=previous['command']
    args=args[:args.index('-import')]+['-process','NTGUI2.ELF','-readOnly','-noanalysis','-scriptPath',str(HERE),
        '-postScript',script,str(out),a.addresses]+(['calls']if a.calls else [])+[
        '-max-cpu','2','-log',str(HERE/(a.name+'.log')),'-scriptlog',str(HERE/(a.name+'.scripts.log'))]
    with (HERE/(a.name+'.headless.log')).open('w')as f:r=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT)
    record=dict(exit_code=r.returncode,command=args,source_sha256=sha(ROOT/'extracted/NTGUI2.ELF'),
                inputs={str(p):sha(p)for p in[Path(__file__),HERE/script]})
    (HERE/(a.name+'.run.json')).write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(dict(exit_code=r.returncode,output=str(out))));raise SystemExit(r.returncode)
if __name__=='__main__':main()
