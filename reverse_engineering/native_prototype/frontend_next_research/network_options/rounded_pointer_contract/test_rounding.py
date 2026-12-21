"""Check every pointer radius/sample product at the final integer boundary."""
from pathlib import Path
from fractions import Fraction
import json,struct,sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'focus_navigation_contract'))
from navigation_model import f32
HERE=Path(__file__).resolve().parent
samples=json.loads((HERE/'sample_verification.json').read_text())['rows']
checks=0;differences=[]
for radius in range(-88,393):
    for row in samples:
        value=struct.unpack('<f',bytes.fromhex(row['word'])[::-1])[0]
        for sign in(-1,1):
            exact=Fraction.from_float(value)*radius*sign
            rounded=f32(float(exact))
            if int(exact)!=int(rounded):differences.append(dict(radius=radius,sample=row['word'],sign=sign,exact=str(exact),nearest=rounded))
            checks+=1
assert not differences,differences
report=dict(status='passed',products=checks,radius_minimum=-88,radius_maximum=392,
    result='Exact rational product and nearest binary32 product have identical truncation-to-integer results for every required sample/sign/radius. Therefore truncating binary32 multiplication has the same final integer result in this bounded domain.',
    limits='Does not equate arbitrary EE floating-point operations, exceptional values, other radii or geometry styles.')
(HERE/'rounding_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
