"""Freeze reviewed new glyph files after checking source/native/target reports."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent;BASE=HERE.parent;ROOT=HERE.parents[3]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def check_report(path,field,status,relative=None):
 report=json.loads(path.read_text());assert report['status']==status,(path,report['status'])
 for key,h in report[field].items():
  p=(relative/key)if relative else Path(key);assert p.is_file()and sha(p)==h,(path,key,'Changed report input')
 return report
def main():
 source=check_report(BASE/'glyph_stream_contract/host/verification.json','inputs','passed')
 native=check_report(HERE/'host/verification.json','inputs','passed')
 boundary=check_report(HERE/'boundary_host/verification.json','inputs','passed')
 target=check_report(HERE/'target/verification.json','source_pins','compiled',ROOT)
 assert sha(HERE/'target/stream.obj')==target['object_sha256']
 parent_path=BASE/'text_draw_native/handoff.json';parent=json.loads(parent_path.read_text());assert parent['status']=='frozen'
 pins=dict(parent['pins']);external={}
 for key,h in pins.items():assert sha(BASE/key)==h,('Frozen predecessor changed',key)
 pins[str(parent_path.relative_to(BASE))]=sha(parent_path)
 for directory in(BASE/'glyph_stream_contract',HERE):
  for path in directory.rglob('*'):
   if not path.is_file()or '__pycache__'in path.parts or path==HERE/'handoff.json':continue
   pins[str(path.relative_to(BASE))]=sha(path)
 evidence=json.loads((BASE/'glyph_stream_contract/source_evidence.json').read_text())
 for key,h in evidence['inputs'].items():
  path=Path(key);assert sha(path)==h,('Original export changed',key)
  pins[str(path.relative_to(BASE))]=h
 elf=Path(evidence['original_elf']);assert sha(elf)==evidence['original_elf_sha256'];external[str(elf)]=sha(elf)
 for key,h in target['source_pins'].items():
  p=(ROOT/key).resolve()
  if p.is_relative_to(BASE):pins[str(p.relative_to(BASE))]=h
  else:external[str(p)]=h
 report=dict(status='frozen',pins=dict(sorted(pins.items())),external_pins=external,
  source_verification='glyph_stream_contract/host/verification.json',native_verification='glyph_stream_native/host/verification.json',boundary_verification='glyph_stream_native/boundary_host/verification.json',target_verification='glyph_stream_native/target/verification.json',
  tests=dict(source_stream_calls=source['stream_calls'],native_stream_calls=native['stream_calls'],native_compared_values=native['compared_values'],native_original_instructions=native['original_instructions'],boundary_checks=boundary['checks']),
  review='Independent read-only review accepted borrowed caller scratch in place of8KiB automatic upload array; all overlap/lifetime changes tested. No remaining confirmed semantic/cache-order issue. See CONTRACT.md for preserved reserved-STQ and DMA REF ownership findings.',
  target_executed=False,runtime_integrated=False,scope='Ordinary three-record original PFont command generation and fractional geometry; actual GPU resource completion, full GS rasterization, wrapper/style integration, Xbox execution and complete visual parity remain unproved.')
 (HERE/'handoff.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(dict(status='frozen',pins=len(pins),external_pins=len(external),handoff_sha256=sha(HERE/'handoff.json'),target_sha256=target['object_sha256'])))
if __name__=='__main__':main()
