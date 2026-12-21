from pathlib import Path
import json,struct
from fractions import Fraction
from original_runner import Machine
from navigation_model import bits,flt,f32
from source_tools import get,sha
HERE=Path(__file__).resolve().parent
def truncate_binary(value,precision):
    value=Fraction(value);assert value>0
    def power(n):return Fraction(1<<n,1)if n>=0 else Fraction(1,1<<-n)
    exponent=value.numerator.bit_length()-value.denominator.bit_length()
    if value<power(exponent):exponent-=1
    unit=power(exponent-(precision-1))
    return int(value/unit)*unit
rows=[];steps=checks=0
for font_name in('JAPANESE.PF','EUROPEAN.PF'):
    font_path=HERE.parent/'font_recovery/assets'/font_name;font=font_path.read_bytes()
    first=struct.unpack_from('<I',font,0x5c)[0];height=struct.unpack_from('<h',font,first+0x1c)[0]
    for language in range(9):
        m=Machine(include=((0x100200,0x100228),(0x108af0,0x108ba0),(0x1528b8,0x15291c),(0x170638,0x1706ac),(0x170d48,0x171700)))
        m.store(0x503800,4,0x2200000);m.write(0x2200000,font[first:first+64]);m.store(0x10dd6d8,4,0x100200)
        m.zero(0x1b6d70,12)
        def api(a):
            if a==0x1a01c0:return # Source diagnostic printf; no typography state mutation.
            raise AssertionError(('unmodelled service',hex(a)))
        m.api=api
        _,count=m.invoke(0x108af0,language);steps+=count
        scale=f32(26.0/height);raw_body=0x3f2e147a if language==0 else 0x3f1eb851
        body=f32(flt(raw_body)*scale);factor=struct.unpack('<d',get(m.data,0x4f8a08,8))[0]
        soft_double=truncate_binary(Fraction.from_float(body)*Fraction.from_float(factor),53)
        title=float(truncate_binary(soft_double,24))
        actual=[m.load(0x1b6d70+i*4,4)for i in range(3)]
        assert actual==[bits(body),bits(title),bits(title)],(font_name,language,height,actual,[bits(body),bits(title),bits(title)])
        checks+=3;rows.append(dict(font=font_name,font_sha256=sha(font),first_face=first,height=height,language=language,scale_word=bits(scale),body_word=actual[0],title_word=actual[1],naive_nearest_title_word=bits(f32(float(body)*factor)),instructions=count))
report=dict(status='passed',cases=len(rows),compared_words=checks,original_instructions=steps,
    scope='Original scale callback and typography initializer, including original software float/double converters and multiplier compared with exact-rational truncation. Ordinary finite COP1 scale operations have the documented binary32 model. printf is an explicitly omitted diagnostic callback; source text layout is separate.',rows=rows)
(HERE/'typography_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','compared_words','original_instructions')}))
