"""Follow-up read-only selected export from the isolated NETCNF project."""
import argparse,json,subprocess
from analyze_scanner import HERE
def main():
    parser=argparse.ArgumentParser();parser.add_argument('name');parser.add_argument('addresses');args=parser.parse_args()
    assert args.name.replace('_','').isalnum()
    out=HERE/args.name;assert not out.exists()
    cmd=json.loads((HERE/'netcnf_analysis_run.json').read_text())['command']
    cmd=cmd[:cmd.index('-import')]+['-process','NETCNF.IRX','-readOnly','-noanalysis',
        '-scriptPath',str(HERE),'-postScript','ExportNetSelected.java',str(out),args.addresses,'calls',
        '-max-cpu','2','-log',str(HERE/(args.name+'.log')),'-scriptlog',str(HERE/(args.name+'.scripts.log'))]
    with(HERE/(args.name+'.headless.log')).open('w')as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
    (HERE/(args.name+'.run.json')).write_text(json.dumps({'exit_code':r.returncode,'command':cmd},indent=2)+'\n')
    print(json.dumps({'exit_code':r.returncode,'output':str(out)}));raise SystemExit(r.returncode)
if __name__=='__main__':main()
