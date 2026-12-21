"""New bounded read-only NTGUI background-widget exports; no project writes."""
from pathlib import Path
import argparse,hashlib,json,subprocess
HERE=Path(__file__).resolve().parent
INITIAL=HERE.parent/'initial_screen'
ROOT=HERE.parents[3]

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser();p.add_argument('name');p.add_argument('addresses');p.add_argument('--calls',action='store_true');a=p.parse_args()
    assert a.name.replace('_','').isalnum()
    output=HERE/a.name
    if output.exists():raise FileExistsError(output)
    original=json.loads((INITIAL/'analysis_run.json').read_text())['command']
    command=original[:original.index('-import')]
    command=[f'-Dapplication.cachedir={HERE/"cache"}'if s.startswith('-Dapplication.cachedir=')else f'-Dapplication.settingsdir={HERE/"settings"}'if s.startswith('-Dapplication.settingsdir=')else s for s in command]
    script=INITIAL/'ExportSelected.java'
    command+=['-process','NTGUI2.ELF','-readOnly','-noanalysis','-scriptPath',str(script.parent),'-postScript',script.name,str(output),a.addresses]
    if a.calls:command+=['calls']
    command+=['-max-cpu','2','-log',str(HERE/(a.name+'.log')),'-scriptlog',str(HERE/(a.name+'.scripts.log'))]
    elf=ROOT/'extracted/NTGUI2.ELF'
    assert sha(elf)=='c47d4740c52bdf6204d7c7ffdac7c54f2b68a0374d0932688cffabc6c01ac223'
    with(HERE/(a.name+'.headless.log')).open('x')as log:
        result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
    record=dict(exit_code=result.returncode,command=command,original_sha256=sha(elf),
        inputs={str(path):sha(path)for path in(Path(__file__),script)},project_read_only=True)
    (HERE/(a.name+'.run.json')).write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(dict(exit_code=result.returncode,output=str(output))))
    raise SystemExit(result.returncode)

if __name__=='__main__':main()
