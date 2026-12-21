"""Execute complete generated HAL against host kernel/MMIO stubs in both modes."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
spec = importlib.util.spec_from_file_location('prepare_audio_hal', PROJECT/'prepare_audio_hal.py')
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)
COMPILER = Path('C:/msys64/mingw64/bin/gcc.exe')
env = dict(os.environ)
env['PATH'] = str(COMPILER.parent)+os.pathsep+env.get('PATH','')
sdk_before = generator.SDK_SOURCE.read_bytes()
generated = generator.transform(sdk_before)
assert generated == generator.transform(sdk_before)
try:
    generator.transform(sdk_before+b'\n')
except ValueError:
    pass
else:
    raise AssertionError('Modified SDK input was accepted')
# Hardware init/reset/pause code remains intact except resetting the new counters.
original=sdk_before.decode().replace('\r\n','\n');local=generated.decode()
init_original=original[original.index('void XAudioInit('):original.index('// tell the chip it is OK')]
init_local=local[local.index('void XAudioInit('):local.index('// tell the chip it is OK')]
assert init_local.replace('\tEqoaAudioResetAccounting();\n','')==init_original
pause_original=original[original.index('void XAudioPause('):original.index('// This is the function')]
pause_local=local[local.index('void XAudioPause('):local.index('// This is the function')]
assert pause_local==pause_original
records=[]
outputs=HERE/'bin';outputs.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(prefix='eqoa_hal_') as tmp:
    tmp=Path(tmp)
    patch=generator.prepare(output_directory=tmp)
    assert (tmp/'audio_hal_local.c').read_bytes()==generated
    base=[str(COMPILER),'-std=c11','-O2','-Wall','-Wextra','-Werror',
          '-Wno-unused-parameter','-Wno-unused-variable','-Wno-pointer-to-int-cast','-Wno-int-to-pointer-cast',
          '-I'+str(PROJECT),'-I'+str(HERE/'audio_hal_host'),
          '-I'+str(generator.SDK_SOURCE.parents[1])]
    for label,mode,source in [('default',None,tmp/'audio_hal_local.c'),('dual',0,tmp/'audio_hal_local.c'),
                              ('analog',1,tmp/'audio_hal_local.c'),('sdk_baseline',0,generator.SDK_SOURCE)]:
        exe=outputs/('audio_hal_'+label+'.exe')
        harness=HERE/('audio_hal_test.c' if label=='sdk_baseline' else 'audio_hal_recovery_test.c')
        cmd=base+[str(harness),'-DEQOA_HAL_SOURCE="'+source.as_posix()+'"','-o',str(exe)]
        if mode is not None:cmd+=['-DEQOA_AC97_ANALOG_ONLY='+str(mode)]
        if label=='sdk_baseline':cmd+=['-DEQOA_TEST_SDK_BASELINE=1']
        built=subprocess.run(cmd,env=env,capture_output=True,text=True)
        (HERE/('audio_hal_'+label+'_compile.log')).write_text(built.stdout+built.stderr,encoding='utf-8')
        built.check_returncode()
        run=subprocess.run([str(exe)],env=env,capture_output=True,text=True)
        if run.returncode:raise AssertionError((label,run.stdout,run.stderr))
        record=json.loads(run.stdout);record['variant']=label
        record['executable_sha256']=hashlib.sha256(exe.read_bytes()).hexdigest();records.append(record)
    invalid=subprocess.run(base+[str(HERE/'audio_hal_recovery_test.c'),'-DEQOA_HAL_SOURCE="'+(tmp/'audio_hal_local.c').as_posix()+'"',
                                 '-DEQOA_AC97_ANALOG_ONLY=2','-o',str(tmp/'invalid.exe')],
                           env=env,capture_output=True,text=True)
    assert invalid.returncode!=0 and 'must be 0 or 1' in invalid.stderr
assert generator.SDK_SOURCE.read_bytes()==sdk_before
assert records[0]['checks']==records[1]['checks']
inputs=[generator.SDK_SOURCE,generator.SDK_SOURCE.with_suffix('.h'),PROJECT/'prepare_audio_hal.py',
        PROJECT/'audio_backend_mode.h',PROJECT/'audio_hal_recovery.h',HERE/'audio_hal_test.c',
        HERE/'audio_hal_recovery_test.c',HERE/'audio_hal_host/xboxkrnl/xboxkrnl.h',Path(__file__)]
result={'status':'passed','checks':sum(r['checks'] for r in records)+6,'scenarios':records,
        'target_execution':False,'sdk_modified':False,
        'generated_sha256':hashlib.sha256(generated).hexdigest(),
        'model':'Complete generated HAL C; mocked kernel synchronization/DPC queue and AC97 MMIO consumption/restart/W1C; actual recovery/producer/ISR/DPC code.',
        'limits':['XAudioInit reset polling requires a device and was not executed',
                  'Interrupt acknowledgement and DMA consumption are supplied by the host model',
                  'Hardware timing is modeled, not original Xbox execution'],
        'generator_checks':['deterministic','changed SDK rejected','init/reset/pause hardware programming unchanged',
                            'default equals explicit dual checks; original SDK baseline independently retained','invalid mode rejected','SDK unchanged'],
        'inputs':{str(p.resolve()):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}}
(HERE/'audio_hal_checks.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,indent=2))
