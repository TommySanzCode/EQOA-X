"""Verify Label layout source/native reports and frozen borrowed dependencies."""
from pathlib import Path
import hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;CONTRACT=BASE/'label_layout_lifecycle_contract'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
def main():
 reports={str(p):read(p)for p in(CONTRACT/'verification.json',CONTRACT/'dispatch_verification.json',CONTRACT/'boundaries_verification.json',HERE/'target/verification.json')}
 for name,v in reports.items():
  assert v['status']in('passed','compiled') and v['emulator_executed']is False,name
  for path,pin in v['source_pins'].items():assert sha(path)==pin,(name,path)
 external={};handoffs={}
 for name,expected,key,relative in(('label_lifecycle_native','c82006aa7adb8286709706856100c1bf53404939411a50b669945265cadea90a','files',False),('text_draw_native','7c53edb3264ff17f3da68a76bf6059059a990efec8ea3100c41312376cab4884','pins',True)):
  p=BASE/name/'handoff.json';assert sha(p)==expected,(name,sha(p));handoffs[str(p)]=expected
  for path,pin in read(p)[key].items():
   path=BASE/path if relative else Path(path)
   assert sha(path)==pin,path;external[str(path)]=pin
 # Pin the transitively imported original executors to their earlier sealed
 # hashes too. Only read them; never regenerate any frozen expected output.
 prior=read(BASE/'button_visual_contract/handoff.json')['external_frozen_files'];prior={str(Path(k)):v for k,v in prior.items()}
 for name in('initial_input_contract/original_integer.py','focus_navigation_contract/source_pin.py','initial_composition_contract/original_runner.py','font_geometry/original.py'):
  expected=prior[str(Path(name))];p=BASE/name;assert sha(p)==expected;external[str(p)]=expected
 for name,pin in reports[str(CONTRACT/'verification.json')]['font_pins'].items():assert sha(name)==pin;external[name]=pin
 import importlib.util
 spec=importlib.util.spec_from_file_location('seal_label_layout_source',CONTRACT/'source.py');source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source)
 data,words,assembly,pins=source.listing();evidence=read(CONTRACT/'source_evidence.json')
 assert hashlib.sha256(data).hexdigest()==evidence['original_elf_sha256']and len(words)==evidence['words']and pins==evidence['source_pins']
 target=reports[str(HERE/'target/verification.json')];assert sha(HERE/'target/layout.obj')==target['object_sha256']and target['maximum_static_frame_bytes']==232
 local={}
 for folder in(HERE,CONTRACT):
  for p in sorted(folder.rglob('*')):
   if not p.is_file()or p==HERE/'handoff.json':continue
   if any(part in('__pycache__','cache','settings')for part in p.relative_to(folder).parts):continue
   local[str(p.relative_to(BASE))]=sha(p)
 v=reports[str(CONTRACT/'verification.json')];d=reports[str(CONTRACT/'dispatch_verification.json')];b=reports[str(CONTRACT/'boundaries_verification.json')]
 report=dict(status='frozen',component='Original Label layout and dirty getter lifecycle',files=local,external_frozen_files=external,dependency_handoffs=handoffs,original_elf_sha256=evidence['original_elf_sha256'],original_exported_words=evidence['words'],source_cases=v['cases'],source_compared_bytes=v['compared_bytes'],source_instructions=v['original_instructions'],dispatch_cases=d['cases'],dispatch_checks=d['checks'],dispatch_instructions=d['original_instructions'],native_boundary_cases=b['cases'],native_boundary_checks=b['checks'],object_sha256=target['object_sha256'],object_bytes=target['object_bytes'],maximum_static_frame_bytes=target['maximum_static_frame_bytes'],limitations='Finite ordinary-text source operation comparisons. Inherited layout1565f4/resize14e218 are real integration services. No packet/framebuffer render, XBE, emulator, or complete screen parity claim.')
 (HERE/'handoff.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='frozen',files=len(local),external_frozen_files=len(external),handoff_sha256=sha(HERE/'handoff.json'))))
if __name__=='__main__':main()
