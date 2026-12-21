"""Derive a cold-boot Options journey from a verified closed FRT9 run."""
from pathlib import Path
import argparse,copy,hashlib,json,tomllib,sys
HERE=Path(__file__).resolve().parent;TEST=HERE.parents[1]/'xemu_test'
sys.path.insert(0,str(TEST));sys.path.insert(0,str(HERE.parents[1]/'xemu_media'))
from finish_run import process_stopped,stopped_disk_guard,sha
from read_hdd import Disk,Fatx
from runner_observed import toml_text
from runner_observed_frt8 import validate_steps
from verify_options_roundtrip import verify_blob

def prepare(source,mode):
    source=source.resolve(strict=True);assert source.parent==TEST/'runs'
    result=json.loads((source/'result.json').read_bytes());proof=json.loads((source/'frt9_verification.json').read_bytes())
    assert proof['status']=='passed' and result['status']=='scenario_assertions_passed'
    assert result['termination']=='owned_emulator_quit' and result['exit_code']==0 and process_stopped(result['pid'])
    disk=Path(result['hdd_clone']['path']).resolve(strict=True);assert disk.parent==source
    assert sha(disk)==proof['hdd_sha256']==result['hdd_clone']['clone_sha256_after']
    with stopped_disk_guard(disk):
        reader=Disk(disk)
        try:options=Fatx(reader,'e').read('/EQOA_FRT8/BASLUS-20744EQONLINE/game.opt',1024)
        finally:reader.close()
    before=0 if mode=='save' else 1;verify_blob(options,before)
    base=HERE/'candidate_b';manifest=json.loads((base/'input_manifest.json').read_bytes())
    assert all(sha(Path(name))==digest for name,digest in manifest['files'].items())
    target=HERE/('roundtrip_'+mode);assert not target.exists();target.mkdir()
    profile=json.loads((base/'profile.json').read_bytes());config=tomllib.loads((base/'scenario.toml').read_text())
    config['sys']['files'].update(hdd_path=str(disk),eeprom_path=str(source/'eeprom.bin'))
    profile.update(config=str(target/'scenario.toml'),owned_storage_root=str(source),snapshot=False)
    manifest['seed_sha256']=sha(disk)
    manifest['prepared_seed']={'source_run':str(source),'result_sha256':sha(source/'result.json'),'source_disk_sha256':sha(disk),'options_before':before,'options_after':1-before,'scope':'A completed real emulator run, cloned again before the next cold boot.'}
    inputs=[source/'result.json',source/'frt9_verification.json',source/'eeprom.bin',Path(__file__)]
    prepared=TEST/'scenarios/frt8_prepared_play_notice.json';options_source=TEST/'scenarios/frt6_prepared_options_save.json'
    inputs.extend([prepared,options_source])
    initial=json.loads(prepared.read_bytes())['steps'];menu=json.loads(options_source.read_bytes())['steps']
    assert initial[13]['name']=='prepared_title' and menu[14]['name']=='title_network_selection'
    stop=next(i for i,s in enumerate(menu)if s['name']=='valid_storage_before_play')
    actions=copy.deepcopy(initial[:14]+menu[14:stop]+initial[14:])
    for step in actions:
        if 'wait_state' in step and step['name']!='legal':
            step['wait_state'].pop('log_enabled',None);step['wait_state']['log_error']=0
    scenario={'name':'frt9_b_options_'+mode,'purpose':'Cold boot from independently checked previous Options bytes, toggle only the faction-messages option, save through the original confirmation and check actual stored bytes afterward.',
        'expected_faction_disabled_before':before,'expected_faction_disabled_after':1-before,'steps':actions,'limit':'Real persistent byte/state regression, not original PS2 storage/timing parity.'}
    validate_steps(actions)
    for path in inputs:manifest['files'][str(path)]=sha(path)
    profile['provenance_files']+= [str(p)for p in inputs]+[str(target/'input_manifest.json')]
    for name,data in [('scenario.json',json.dumps(scenario,indent=2)+'\n'),('scenario.toml',toml_text(config)),('input_manifest.json',json.dumps(manifest,indent=2)+'\n'),('profile.json',json.dumps(profile,indent=2)+'\n')]:
        (target/name).write_text(data)
    (target/'READY.json').write_text(json.dumps({'mode':mode,'source_disk_sha256':sha(disk),'pins':{p.name:sha(p)for p in target.iterdir()if p.is_file()},'emulator_started':False},indent=2)+'\n')
    print(json.dumps({'profile':str(target/'profile.json'),'scenario':str(target/'scenario.json'),'steps':len(actions),'source_faction_disabled':before,'expected_saved_faction_disabled':1-before},indent=2))
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path,required=True);parser.add_argument('--mode',choices=('save','reload'),required=True);a=parser.parse_args();prepare(a.source,a.mode)
