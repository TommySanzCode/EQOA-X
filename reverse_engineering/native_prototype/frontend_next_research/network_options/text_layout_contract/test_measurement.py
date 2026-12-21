"""Whole original measurement call chain against independent bounded model."""
from pathlib import Path
import json,random,struct
from original import Machine,STATE,RENDERER
from measurement_model import Font,measure
from navigation_model import bits,flt
from source import pin,sha
HERE=Path(__file__).resolve().parent
def main():
    pin();rng=random.Random(0x1003c8);cases=steps=values=0;rows=[]
    for filename in('JAPANESE.PF','EUROPEAN.PF'):
        raw=(HERE.parent/'font_recovery/assets'/filename).read_bytes();font=Font(raw);m=Machine(raw);m.setup()
        labels=[b'',b'Network Settings',b'Add Setting',b'Edit Setting',b'Delete Setting',b'Test Connection ',b' ']
        texts=labels+[bytes([c])for c in range(32,127)]+[bytes(rng.randrange(32,127)for _ in range(rng.randrange(1,40)))for _ in range(60)]
        texts += [s.encode() for s in ('日本語','é','À','Settings\ufeff','漢字','Unknown\U0010ffff')]
        for i,text in enumerate(texts):
            for scale in(0x3f1930bd,0x3f2e147a,0x3f0bac70,0x3f1eb851,0x3f800000,0):
                spacing=0 if i<len(labels)else rng.choice((-33,-17,-16,-15,-1,0,1,15,16,17,33))
                expected,count=measure(font,text+b'\0',scale,spacing)
                actual,n=m.measure(text,scale,spacing)
                assert actual==expected,(filename,text,hex(scale),spacing,[flt(v)for v in actual],[flt(v)for v in expected])
                # 18c878 restores renderer state after measuring. It cannot
                # leave drawing disabled or shift the next draw's position.
                assert m.load(RENDERER+0x2c0,4)==0 and m.load(RENDERER+0x2c4,4)==0
                cases+=1;steps+=n;values+=6
                if i<len(labels):rows.append(dict(font=filename,text=text.decode(),scale=f'{scale:08x}',spacing=spacing,bounds=[flt(v)for v in actual]))
        print(json.dumps(dict(font=filename,cases=cases,instructions=steps)),flush=True)
    report=dict(status='passed',cases=cases,compared_values=values,original_instructions=steps,initial_rows=rows,
        input_sha256={str(p.relative_to(HERE.parent)):sha(p.read_bytes())for p in[Path(__file__),HERE/'original.py',HERE/'measurement_model.py',HERE/'source.py',HERE/'source_evidence.json',HERE.parent/'font_recovery/assets/JAPANESE.PF',HERE.parent/'font_recovery/assets/EUROPEAN.PF']},
        scope='Complete original1003c8 -> PFont UTF8/cache/measurement call chain, no substituted glyph services. Finite binary32/VU model and CVT.W truncation reference; no PS2 FPU flags/timing or pixel parity. Ordinary printable text only, no formatting controls.')
    (HERE/'measurement_verification.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k]for k in('status','cases','compared_values','original_instructions')}))
if __name__=='__main__':main()
