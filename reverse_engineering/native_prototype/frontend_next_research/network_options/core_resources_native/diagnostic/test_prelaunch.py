"""Execute real runner preparation with tiny mocked disk, stopping before Popen."""
from pathlib import Path
import importlib.util,json,sys
from unittest.mock import patch
HERE=Path(__file__).resolve().parent;RUNNER=HERE.parents[3]/'xemu_test/runner_observed_frt8.py'
sys.path.insert(0,str(RUNNER.parent))
spec=importlib.util.spec_from_file_location('core_prelaunch',RUNNER);runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
output=HERE/'prelaunch_test_output';calls=[]
def tiny_clone(source,destination,deadline):
    destination.write_bytes(b'TEST ONLY mocked clone, never boot.\n')
    return dict(source=str(source),path=str(destination),source_sha256_before=runner.sha(source),source_opened_read_only=True,mocked=True)
def before_launch(command,**kwargs):
    calls.append(dict(command=command,hidden=kwargs['startupinfo'].wShowWindow==0))
    raise RuntimeError('TEST_INTERCEPT_BEFORE_EMULATOR_POPEN')
with patch.object(runner.subprocess,'Popen',before_launch),patch.object(runner.hdd_clone,'clone',tiny_clone):
    result=runner.run(HERE/'media_a/profile.json',HERE/'media_a/scenario.json',output,900)
assert len(calls)==1 and calls[0]['hidden']
assert not result['actual_emulator_started'] and result['error']=='RuntimeError: TEST_INTERCEPT_BEFORE_EMULATOR_POPEN',result.get('error')
assert all(result[k] for k in ('source_hdd_unchanged','source_eeprom_unchanged','config_source_unchanged','runtime_dependencies_unchanged'))
report=dict(status='actual_runner_prelaunch_passed',actual_emulator_started=False,real_disk_cloned=False,runtime_dependencies=len(result['runtime_dependencies']))
(HERE/'prelaunch.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
