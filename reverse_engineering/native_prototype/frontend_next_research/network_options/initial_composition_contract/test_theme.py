from pathlib import Path
import json,struct
from original_runner import Machine
from source_tools import get,sha
HERE=Path(__file__).resolve().parent
DEST=[0x1b6b60,0x1b6b70,0x1b6b80,0x1b6b90,0x1b6ba0,0x1b6bc0,0x1b6bd0,0x1b6be0,0x1b6bf0,0x1b6c00,0x1b6c10,0x1b6c30,0x1b6c40,0x1b6c50,0x1b6c60,0x1b6c80,0x1b6c90,0x1b6ca0,0x1b6cb0,0x1b6cd0,0x1b6ce0]
def expect_alpha(raw,tone):
    b=bytearray(raw)
    for i in range(3,16,4):
        a=b[i]
        if -5<=tone<0:a+=tone*(a>>3)
        elif 0<tone<=5:a=min(255,a+tone*((a+16)>>3))
        b[i]=a&255
    return bytes(b)
reports=[];steps=checks=0
for tone in range(-7,8):
    for custom in (False,True):
        m=Machine(include=((0x1079b8,0x108aec),(0x19fe68,0x19fefc)))
        config=0x2100000;m.zero(config,0x214);m.zero(0x1b6b60,0x220)
        sentinel=get(m.data,0x4c0cd0,16);assert sentinel==get(m.data,0x4f8810,16)
        for i in range(len(DEST)):m.write(config+0xc0+16*i,bytes((i*17+j)&255 for j in range(16))if custom else sentinel)
        m.store(config+0x210,4,tone)
        _,count=m.invoke(0x107b38,config);steps+=count
        actual=[]
        for i,dest in enumerate(DEST):
            expected=bytes((i*17+j)&255 for j in range(16))if custom else get(m.data,0x4f8820+16*i,16)
            value=m.bytes(dest,16);assert value==expected,(tone,custom,hex(dest),value.hex(),expected.hex());checks+=16
            actual.append(dict(address=dest,rgba=[list(value[j:j+4])for j in range(0,16,4)]))
        for dest,src in((0x1b6bb0,0x1b6ba0),(0x1b6c20,0x1b6c00),(0x1b6c70,0x1b6c50),(0x1b6cc0,0x1b6ca0)):
            expected=bytearray(m.bytes(src,16));expected[3::4]=bytes([128]*4)
            assert m.bytes(dest,16)==expected;checks+=16
        panels=[]
        for i in range(7):
            expected=expect_alpha(get(m.data,0x4f8970+16*i,16),tone);actual_panel=m.bytes(0x1b6d00+16*i,16)
            assert actual_panel==expected,(tone,i,actual_panel.hex(),expected.hex());checks+=16
            panels.append(dict(address=0x1b6d00+16*i,rgba=[list(actual_panel[j:j+4])for j in range(0,16,4)]))
        reports.append(dict(tone=tone,custom=custom,colors=actual,panels=panels,instructions=count))
report=dict(status='passed',cases=len(reports),compared_bytes=checks,original_instructions=steps,
    scope='Original entire theme initializer and helper branches, with controlled configuration arrays. Sentinel bytes match actual launcher constants; no rendering execution.',cases_data=reports)
(HERE/'theme_verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k]for k in('status','cases','compared_bytes','original_instructions')}))
