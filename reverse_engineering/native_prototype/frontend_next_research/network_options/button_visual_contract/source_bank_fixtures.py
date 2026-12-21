"""Source bytes supplied as explicit stored-bank fixture inputs, not a factory."""
from pathlib import Path
import json,struct
from source import original,offset,sha
HERE=Path(__file__).resolve().parent
COMPOSITION=HERE.parent/'initial_composition_contract'
PINS={
 'source_evidence.json':'1361dcbab87d4aea7a2f79d63771c281aa29b1f210fb91fe7e2f3bfcc5374dd8',
 'construction_verification.json':'77f0c4c313830bbbd1339a245baaa85989daf55f2311bbad43aa0d75adcddadd',
}
def configs():
 for name,pin in PINS.items():assert sha(COMPOSITION/name)==pin,name
 data=original()
 def get(address,size):at=offset(data,address,size);return data[at:at+size]
 evidence=json.loads((COMPOSITION/'source_evidence.json').read_text())
 cls=next(c for c in evidence['classes']if c['address']==0x1c6400)
 assert get(cls['address'],len(bytes.fromhex(cls['class_hex']))).hex()==cls['class_hex']
 assert get(cls['property_table'],len(bytes.fromhex(cls['table_hex']))).hex()==cls['table_hex']
 rows={p['key']:p for p in cls['properties']}
 colors=[]
 for key,dest in((0x5c,0x950),(0x5d,0x960),(0x60,0x980),(0x61,0x990),(0x62,0x9a0),(0x65,0x9c0)):
  p=rows[key];assert(p['destination'],p['bytes'],p['setter'])==(dest,16,0x1525d0)
  raw=get(p['default_address'],4);assert raw.hex()==p['default_word']
  color=get(int.from_bytes(raw,'little'),16);assert color.hex()==p['indirect_color'];colors.extend(color)
 styles=[]
 for key,dest in((0x5e,0x970),(0x63,0x9b0)):
  p=rows[key];assert(p['destination'],p['bytes'],p['setter'])==(dest,4,0x152580)
  raw=get(p['default_address'],4);assert raw.hex()==p['default_word'];styles.append(struct.unpack('<i',raw)[0])
 # Deliberately inject descriptor raw values as stored fields here. This test
 # does not derive full defaults/request application or factory ownership.
 out=['C '+' '.join(map(str,[*colors,*styles]))]
 report=json.loads((COMPOSITION/'construction_verification.json').read_text())
 record=next(row for row in report['rows']if row['name']=='actual_pointer_constructor')
 request=dict(next(e for e in record['events']if e['kind']=='create')['properties'])
 assert request[0x5e]==request[0x63]==22
 pointer=list(colors)
 for start,key,address in((0,0x5c,0x4f8830),(16,0x5d,0x4f8820),(48,0x61,0x4f8830),(64,0x62,0x4f8820)):
  value=get(address,16);assert value.hex()==request[key];pointer[start:start+16]=value
 # Keys5e/63 use the pinned152580 pixel-to12.4 setter.352 is its stored
 # output. Text remains the explicit metadata input; pointer text is empty.
 out.append('C '+' '.join(map(str,[*pointer,22*16,22*16])))
 return out
