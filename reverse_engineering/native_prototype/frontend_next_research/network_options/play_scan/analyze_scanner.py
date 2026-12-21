"""Read-only original EZNETCNF import in a new isolated Ghidra project."""
from pathlib import Path
import hashlib,json,subprocess
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
EXPECTED='cc0ae42bcceb602d4195896e17257fa2c4937520546d580e32ce4d9effcef761'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    source=ROOT/'extracted/MODULES/EZNETCNF.IRX'
    assert sha(source)==EXPECTED
    project=HERE/'ghidra_project';project.mkdir(exist_ok=True)
    assert not (project/'PlayScan.gpr').exists(),'Preserve existing project; use a follow-up export.'
    args=['C:/Program Files/Zulu/zulu-25/bin/java.exe','-Xmx1024M','-XX:ParallelGCThreads=2','-XX:CICompilerCount=2',
          '-Djava.system.class.loader=ghidra.GhidraClassLoader','-Dfile.encoding=UTF8','--enable-native-access=ALL-UNNAMED',
          f'-Dapplication.cachedir={HERE/"cache"}',f'-Dapplication.settingsdir={HERE/"settings"}',
          '-cp',str(ROOT/'vendor/ghidra_12.1.3_PUBLIC/Ghidra/Framework/Utility/lib/Utility.jar'),
          'ghidra.Ghidra','ghidra.app.util.headless.AnalyzeHeadless',str(project),'PlayScan',
          '-import',str(source),'-processor','MIPS:LE:32:default','-cspec','default',
          '-scriptPath',str(ROOT/'tools')+';'+str(HERE),'-preScript','PrepareFrontiers.java',
          '-postScript','ExportScanner.java',str(HERE/'eznetcnf_export'),
          '-max-cpu','2','-analysisTimeoutPerFile','120','-log',str(HERE/'ghidra.log'),'-scriptlog',str(HERE/'scripts.log')]
    with (HERE/'headless.log').open('w') as log:
        result=subprocess.run(args,stdout=log,stderr=subprocess.STDOUT)
    assert sha(source)==EXPECTED
    report={'exit_code':result.returncode,'command':args,'source_sha256':EXPECTED,'source_unchanged':True,
            'inputs':{str(p):sha(p) for p in [Path(__file__),HERE/'ExportScanner.java',ROOT/'tools/PrepareFrontiers.java']},
            'scope':'Static import of original 7684-byte IOP module; no PS2/xemu execution, networking or configuration access.'}
    (HERE/'analysis_run.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'exit_code':result.returncode,'export':str(HERE/'eznetcnf_export')}))
    raise SystemExit(result.returncode)
if __name__=='__main__':main()
