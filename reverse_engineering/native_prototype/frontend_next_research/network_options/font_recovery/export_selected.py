"""Bounded read-only font export from the existing NTGUI analysis project."""
from pathlib import Path
import argparse,hashlib,json,subprocess
HERE=Path(__file__).resolve().parent
INITIAL=HERE.parent/'initial_screen'
ROOT=HERE.parents[3]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument('name');p.add_argument('addresses');p.add_argument('--calls',action='store_true');a=p.parse_args()
    assert a.name.replace('_','').isalnum()
    out=HERE/a.name
    if out.exists():raise FileExistsError(out)
    prior=json.loads((INITIAL/'analysis_run.json').read_text())['command']
    args=prior[:prior.index('-import')]
    args=[f'-Dapplication.cachedir={HERE/"cache"}'if s.startswith('-Dapplication.cachedir=')else f'-Dapplication.settingsdir={HERE/"settings"}'if s.startswith('-Dapplication.settingsdir=')else s for s in args]
    args+=['-process','NTGUI2.ELF','-readOnly','-noanalysis','-scriptPath',str(INITIAL),'-postScript','ExportSelected.java',str(out),a.addresses]
    if a.calls:args+=['calls']
    args+=['-max-cpu','2','-log',str(HERE/(a.name+'.log')),'-scriptlog',str(HERE/(a.name+'.scripts.log'))]
    elf=ROOT/'extracted/NTGUI2.ELF';assert sha(elf)=='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
    with (HERE/(a.name+'.headless.log')).open('w')as f:r=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT)
    record=dict(exit_code=r.returncode,command=args,original_sha256=sha(elf),inputs={str(x):sha(x)for x in [Path(__file__),INITIAL/'ExportSelected.java']})
    (HERE/(a.name+'.run.json')).write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(dict(exit_code=r.returncode,output=str(out))));raise SystemExit(r.returncode)
if __name__=='__main__':main()
