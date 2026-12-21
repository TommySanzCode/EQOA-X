"""Independent read-only verification of actual NLC1 guest output evidence."""
from pathlib import Path
import argparse,hashlib,json,struct
HERE=Path(__file__).resolve().parent;RUNS=HERE.parents[3]/'xemu_test/runs'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(ok,message):
    if not ok:raise ValueError(message)
def payload(actual,expected,digest,size):
    require(len(expected)==size and hashlib.sha256(expected).hexdigest()==digest,'Expected payload changed')
    require(len(actual)==size,'Guest payload is incomplete')
    require(actual==expected,'Guest payload differs')
    return hashlib.sha256(actual).hexdigest()
def validate_publication(pin,current,words):
    total_expected=sum(f['bytes']for f in pin['fixtures'])
    require([f['name']for f in pin['fixtures']]==['table', 'lookups'],'Unexpected fixture names')
    require((current['phase'],current['count'],current['failures'],current['sequence'])==(2,2,0,6),'Unexpected guest publication')
    require(current['bytes']==total_expected and len(current['records'])==2 and len(pin['fixtures'])==2,'Unexpected guest output count')
    require(words[:9]==(0x31535243,2,80,6,2,2,2,0,total_expected),'Final guest header differs')
    require(words[9:16]==(current['framebuffer'],640,480,2560,0,0,0) and words[52:55]==(current['arena'],total_expected,1) and not any(words[55:]),'Final guest display/reserved fields differ')
    return total_expected

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--run',type=Path,required=True);args=parser.parse_args()
    run=args.run.resolve(strict=True);require(run.is_relative_to(RUNS.resolve()),'Unexpected run directory')
    report_path=run/'component_verification.json';require(not report_path.exists(),'Verification report already exists')
    result=json.loads((run/'result.json').read_text());pin=json.loads((run/'observer_pin.json').read_text())
    require(result['status']=='scenario_assertions_passed' and result['actual_emulator_started'] is True,'Actual emulator did not pass')
    require(result['termination']=='owned_emulator_quit' and result['exit_code']==0,'Emulator did not finish cleanly')
    require(result['assertions_passed']==3,'Expected one state and two buffer assertions')
    for key in ('config_source_unchanged','source_eeprom_unchanged','source_hdd_unchanged','runtime_dependencies_unchanged'):
        require(result[key] is True,key+' failed')
    for group in (pin['files'],result['runtime_dependencies']):
        for path,digest in group.items():require(sha(path)==digest,'Pinned input changed: '+path)
    require(result['observer_pin']==pin and pin['build_id']=='CRS1-20260913-A','Observer identity differs')
    scenario=json.loads((run/'scenario.json').read_text());require(len(scenario['steps'])==4,'Unexpected scenario')
    require([s['name'] for s in result['steps']]==[s['name'] for s in scenario['steps']],'Step sequence differs')
    require(all(s['status']=='completed' for s in result['steps']),'Incomplete step')
    current=result['steps'][0]['accepted_observer']
    words=struct.unpack('<80I',(run/'crs_observer.memory.bin').read_bytes())
    total_expected=validate_publication(pin,current,words)
    events=[json.loads(line) for line in (run/'qmp.jsonl').read_text().splitlines()]
    replies={event['message']['id']:event['message'] for event in events if event['direction']=='rx' and 'id' in event['message']}
    saves={}
    for event in events:
        message=event['message']
        if event['direction']=='tx' and message.get('execute')=='memsave':
            reply=replies.get(message['id'],{})
            if 'return' in reply and 'error' not in reply:
                a=message['arguments'];saves.setdefault(str(Path(a['filename']).resolve()),[]).append((a['val'],a['size']))
    rows=[];total=0
    for step in (result['steps'][1],result['steps'][3]):
        proof=step['frame_verification'];require(proof['match'] is True and proof['bytes_compared']==total_expected,'Buffer assertion differs')
        require(len(proof['fixtures'])==2,'Incomplete buffer proof')
        for i,(record,expected,observed) in enumerate(zip(current['records'],pin['fixtures'],proof['fixtures'])):
            require(record==dict(index=i,status=0,address=words[18+i*4],bytes=words[19+i*4]),'Guest record differs')
            require(words[16+i*4]==i and words[17+i*4]==0,'Guest record status differs')
            destination=run/(step['name']+'_assert')/f'fixture_{i:02d}.bin'
            require(Path(observed['path']).resolve()==destination.resolve(),'Capture path differs')
            require((record['address'],record['bytes']) in saves.get(str(destination.resolve()),[]),'No successful actual guest read for buffer')
            digest=payload(destination.read_bytes(),Path(expected['path']).read_bytes(),expected['sha256'],expected['bytes'])
            require(observed['match'] is True and observed['sha256']==digest and observed['expected_sha256']==digest,'Recorded buffer result differs')
            rows.append(dict(pass_name=step['name'],fixture=i,name=expected['name'],bytes=expected['bytes'],sha256=digest,
                guest_address=record['address'],actual_guest_read_verified=True))
            total+=expected['bytes']
    archive=json.loads((HERE/'media_a/archive_manifest.json').read_text())
    for item in archive:require(sha(item['archive'])==item['sha256'] and sha(item['source'])==item['sha256'],'Archived input differs')
    disk=result['hdd_clone'];require(sha(disk['source'])==disk['source_sha256_before']==disk['source_sha256_after'],'Original seed changed')
    require(sha(disk['path'])==disk['clone_sha256_after'],'Stopped run disk changed')
    output=dict(status='passed',build_id=pin['build_id'],actual_emulator_executed=True,result_sha256=sha(run/'result.json'),
        qmp_transcript_sha256=sha(run/'qmp.jsonl'),observer_pin_sha256=sha(run/'observer_pin.json'),
        verifier_sha256=sha(Path(__file__)),total_bytes_compared=total,unique_output_bytes=total_expected,
        cached_outputs_unchanged=True,archived_input_count=len(archive),fixtures=rows,
        scope='Actual native complete table plus 135,428 angle lookups equal original-instruction outputs. Precomputed resource initialization timing is unverified. No full scene or original PS2 runtime claim.')
    report_path.write_text(json.dumps(output,indent=2)+'\n');print(json.dumps({k:output[k] for k in ('status','unique_output_bytes','total_bytes_compared','archived_input_count')},indent=2))
if __name__=='__main__':main()
