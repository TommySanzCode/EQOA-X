"""Read-only selected NETCNF export into new, immutable local output directories."""
from pathlib import Path
import argparse, hashlib, json, subprocess

HERE=Path(__file__).resolve().parent
PREVIOUS=HERE.parent/'play_scan'

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name');parser.add_argument('addresses');args=parser.parse_args()
    if not args.name.replace('_','').isalnum():raise ValueError('Unsafe export name')
    output=HERE/args.name
    if output.exists():raise FileExistsError(output)
    previous=json.loads((PREVIOUS/'netcnf_analysis_run.json').read_text())
    command=previous['command'];command=command[:command.index('-import')]
    for i,value in enumerate(command):
        if value.startswith('-Dapplication.cachedir='):command[i]='-Dapplication.cachedir='+str(HERE/'cache')
        elif value.startswith('-Dapplication.settingsdir='):command[i]='-Dapplication.settingsdir='+str(HERE/'settings')
    command+=['-process','NETCNF.IRX','-readOnly','-noanalysis','-scriptPath',str(HERE),
              '-postScript','ExportNetSelected.java',str(output),args.addresses,'calls','-max-cpu','2',
              '-log',str(HERE/(args.name+'.log')),'-scriptlog',str(HERE/(args.name+'.scripts.log'))]
    source=HERE.parents[3]/'extracted/MODULES/NETCNF.IRX'
    before=hashlib.sha256(source.read_bytes()).hexdigest()
    with (HERE/(args.name+'.headless.log')).open('x') as log:
        result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
    after=hashlib.sha256(source.read_bytes()).hexdigest()
    report={'exit_code':result.returncode,'command':command,'source_sha256':before,
            'source_unchanged':before==after,'scope':'Selected existing NETCNF project read-only/noanalysis; no runtime execution.'}
    with (HERE/(args.name+'.run.json')).open('x') as stream:json.dump(report,stream,indent=2)
    print(json.dumps({'exit_code':result.returncode,'output':str(output),'source_unchanged':before==after}))
    raise SystemExit(result.returncode or (before!=after))

if __name__=='__main__':main()
