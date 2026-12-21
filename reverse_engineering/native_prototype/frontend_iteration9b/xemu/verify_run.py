"""Independent stopped-disk and checkpoint readback for FRT9 candidates."""
from pathlib import Path
import argparse,hashlib,json,re,struct,sys
HERE=Path(__file__).resolve().parent;NATIVE=HERE.parents[1];TEST=NATIVE/'xemu_test'
sys.path.insert(0,str(TEST));sys.path.insert(0,str(NATIVE/'xemu_media'))
from finish_run import process_stopped,stopped_disk_guard,sha
from read_hdd import Disk,Fatx

def checksum(data):
    h=2166136261
    for value in data:h=((h^value)*16777619)&0xffffffff
    return h

def checkpoints(data):
    valid=[]
    for offset in (0,4096):
        block=data[offset:offset+4096]
        if len(block)!=4096:continue
        magic,sequence,size,digest=struct.unpack_from('<4I',block)
        if magic!=0x31535145 or not sequence or size>4080:continue
        payload=block[16:16+size]
        if digest!=(checksum(block[4:12])^checksum(payload)):continue
        text=payload.decode('utf-8',errors='strict')
        if not re.search(r'^sequence='+str(sequence)+r' stopped=[01] reason=\S+$',text,re.M):continue
        valid.append(dict(sequence=sequence,text=text,slot=offset//4096))
    if not valid:raise ValueError('No complete valid checkpoint; missing data is not success')
    return sorted(valid,key=lambda row:row['sequence'])

def verify(run,candidate):
    run=run.resolve(strict=True);candidate=candidate.resolve(strict=True)
    assert run.is_relative_to(TEST.resolve()) and run.parent==TEST/'runs'
    result=json.loads((run/'result.json').read_bytes());manifest=json.loads((candidate/'input_manifest.json').read_bytes())
    assert result['actual_emulator_started'] and result['termination']=='owned_emulator_quit' and result['exit_code']==0
    assert process_stopped(result['pid'])
    assert all(sha(Path(p))==h for p,h in manifest['files'].items()),'Frozen candidate changed'
    clone=result['hdd_clone'];diskpath=Path(clone['path']).resolve();assert diskpath.parent==run
    assert clone['source_sha256_before']==clone['source_sha256_after']==manifest['seed_sha256']
    evidence=run/'frt9_evidence';assert not evidence.exists();evidence.mkdir()
    files={}
    with stopped_disk_guard(diskpath):
        disk=Disk(diskpath)
        try:
            fs=Fatx(disk,'e')
            baseline=json.loads((NATIVE/'xemu_media/candidates/frt8_b/media_verification.json').read_bytes())
            for name,expected in baseline['game_inventory'].items():
                data=fs.read('/EQOA_FRT8/'+name)
                assert len(data)==expected['size'] and hashlib.sha256(data).hexdigest()==expected['sha256'],name
            installed=fs.read(manifest['installed_file']);assert hashlib.sha256(installed).hexdigest()==manifest['installed_xbe_sha256']
            for name,path in [('EQOA_RUN.TXT','/EQOA_FRT8/EQOA_RUN.TXT'),('EQOA_RUN.TXT.status','/EQOA_FRT8/EQOA_RUN.TXT.status')]:
                data=fs.read(path,65536);(evidence/name).write_bytes(data);files[name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
            product={}
            for name in ('BASLUS-20744EQONLINE','game.opt','session.id','eqonline.cfg','eqonline.dat','game.ver'):
                try:data=fs.read('/EQOA_FRT8/BASLUS-20744EQONLINE/'+name,1024*1024)
                except FileNotFoundError:continue
                (evidence/name).write_bytes(data);product[name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
            try:fs.read('/EQOA_FRT8/BWNETCNF/BWNETCNF');index_absent=False
            except FileNotFoundError:index_absent=True
        finally:disk.close()
        disk_hash=sha(diskpath)
    records=checkpoints((evidence/'EQOA_RUN.TXT.status').read_bytes());latest=records[-1]
    (evidence/'latest_checkpoint.txt').write_text(latest['text'])
    assert manifest['build_id'] in latest['text']
    assert 'clock_enabled=1' in latest['text'],'Target profiler unavailable'
    assert 'profile_phase=1 ' in latest['text'],'EULA timing was lost'
    assert re.search(r'^sequence=\d+ stopped=0 ',latest['text'],re.M),'Frontend stopped before harness quit'
    report={'status':'passed' if result['status']=='scenario_assertions_passed' else 'scenario_failed_evidence_collected',
      'scenario_status':result['status'],'hdd_sha256':disk_hash,'source_seed_unchanged':True,
      'baseline_payloads_unchanged':len(baseline['game_inventory']),'actual_installed_xbe_sha256':manifest['installed_xbe_sha256'],
      'files':files,'product_files':product,'network_index_absent':index_absent,
      'valid_checkpoint_slots':len(records),'latest_checkpoint_sequence':latest['sequence'],
      'actual_emulator_execution':True,'ps2_parity':False,'original_hardware_tested':False,
      'scope':'Actual firstboot states, retained baseline payloads, newly installed XBE and durable passive profiling evidence; not successful network settings/login.'}
    (run/'frt9_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
    return report['status']=='passed'
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run',type=Path,required=True);parser.add_argument('--candidate',type=Path,default=HERE/'candidate_b');args=parser.parse_args();raise SystemExit(0 if verify(args.run,args.candidate) else 1)
