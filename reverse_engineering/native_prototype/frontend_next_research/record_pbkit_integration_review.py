"""Verify the root agent's app-local pbkit integration, without rebuilding it."""
from pathlib import Path
import ast
import hashlib
import json
import os
import re
import subprocess

HERE = Path(__file__).resolve().parent
RE = HERE.parents[1]
XBOX = HERE.parent/'frontend_iteration5/xbox'
SDK = RE/'vendor/nxdk'
OUT = HERE/'pbkit_vblank_host'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


model_report = json.loads((OUT/'verification.json').read_text())
values = {}
for node in ast.parse((HERE/'test_pbkit_vblank_interleavings.py').read_text()).body:
    if isinstance(node, ast.Assign):
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id in ('old_comment','replacement'):
                values[target.id] = ast.literal_eval(node.value)
source_path = SDK/'lib/pbkit/pbkit.c'
source = source_path.read_text()
assert sha(source_path) == model_report['source_sha256']
assert source.count(values['old_comment']) == 1
assert (XBOX/'pbkit_local.c').read_text() == source.replace(values['old_comment'],values['replacement'])
build = json.loads((XBOX/'build_report.json').read_text())
assert build['status'] == 'linked' and build['sources_unchanged_during_build']
assert build['translation_units']['pbkit_local'] == 'pbkit_local.c'
assert build['pbkit_patch']['source_sha256'] == sha(source_path)
assert build['pbkit_patch']['output_sha256'] == sha(XBOX/'pbkit_local.c')
assert build['objects']['pbkit_local']['sha256'] == sha(XBOX/'objects/pbkit_local.obj')
assert build['map_sha256'] == sha(XBOX/'main.map')
assert build['xbe']['sha256'] == sha(XBOX/'bin/default.xbe')
assert all(digest == sha(SDK/name) for name,digest in build['sdk_archives'].items())
linkmap = (XBOX/'main.map').read_text()
assert 'libpbkit:pbkit.obj' not in linkmap
symbols = {}
for name in ('pb_init','pb_finished','pb_busy','pb_reset','pb_FBAddr','pb_BackBufferbReady','pb_BackBufferNxt','pb_BackBufferNxtVBL'):
    matches = [line.strip() for line in linkmap.splitlines() if re.search(r'\s_'+name+r'\s',line)]
    assert len(matches) == 1 and matches[0].endswith('pbkit_local.obj'), name
    symbols[name] = matches[0]
env=dict(os.environ)
env['PATH']='C:/msys64/mingw64/bin'+os.pathsep+env.get('PATH','')
disassembled=subprocess.run(['C:/msys64/mingw64/bin/llvm-objdump.exe','-d',
    str(XBOX/'objects/pbkit_local.obj')],env=env,capture_output=True,text=True,check=True)
(OUT/'pbkit_local.disassembly.txt').write_text(disassembled.stdout)
paths = [XBOX/name for name in ('prepare_pbkit.py','pbkit_local.c','pbkit_patch.json',
    'build.py','build.sh','build_report.json','main.map','objects/pbkit_local.obj','bin/default.xbe')]
record={
    'result':'app-local source is exactly the tested proposal; core resolves to local object',
    'xbe':build['xbe'],
    'sdk_source_unchanged':True,
    'sdk_archives_match_build_pins':True,
    'sdk_core_archive_member_linked':False,
    'symbols':symbols,
    'model_report_sha256':sha(OUT/'verification.json'),
    'inputs':{str(p.relative_to(RE)).replace('\\','/'):sha(p) for p in paths},
    'target_execution_by_this_review':False,
}
(OUT/'integration_review.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({k:record[k] for k in ('result','xbe','sdk_source_unchanged',
    'sdk_archives_match_build_pins','sdk_core_archive_member_linked')},indent=2))
