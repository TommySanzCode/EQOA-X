"""Recover the fixed ApplicationShell packet from executing original helpers."""
from pathlib import Path
import csv,hashlib,importlib.util,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;BASE=HERE.parent
spec=importlib.util.spec_from_file_location('root_packet_original',BASE/'widget_packets_contract/original.py');source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
results=[];images=[];extra={}
for context in (0,1):
 for poison in (0x35,0xc7):
  m=source.Oracle(context,poison)
  for r in csv.DictReader((HERE/'export_constructor/instructions.tsv').open(),delimiter='\t'):
   a=int(r['address'],16);b=bytes.fromhex(r['bytes']);assert source.get(m.data,a,4)==b;extra[a]=int.from_bytes(b,'little')
  m.words.update(extra);m.write(source.OBJ,bytes([poison])*0x19c0);_,steps=m.invoke(0x14f934,source.OBJ)
  packet=m.bytes(source.OBJ+0x8e0,160);images.append(packet);assert packet[:80]==packet[80:]
  results.append(dict(context=context,poison=poison,instructions=steps,events=m.events,index_sha256=hashlib.sha256(m.bytes(source.INDEX,208)).hexdigest(),packet_sha256=hashlib.sha256(packet).hexdigest()))
assert len(set(images))==1
(HERE/'packet_template.bin').write_bytes(images[0]);(HERE/'packet_template.inc').write_text('static constexpr unsigned char packet_template[160]={\n'+','.join('0x%02x'%v for v in images[0])+'\n};\n')
report=dict(status='passed',probes=results,source_words={hex(a):v for a,v in extra.items()},inputs={str(p):sha(p)for p in (Path(__file__),BASE/'widget_packets_contract/original.py',BASE/'initial_composition_contract/original_runner.py',HERE/'export_constructor/instructions.tsv')},scope='Original14f934 and actual packet helpers/index allocation. Packet bytes are identical for both contexts and two different initial object/index poisons; requires the shared descriptor index in the native integration.')
(HERE/'packet_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status='passed',probes=len(results),original_instructions=sum(r['instructions']for r in results),packet_bytes=160)))
