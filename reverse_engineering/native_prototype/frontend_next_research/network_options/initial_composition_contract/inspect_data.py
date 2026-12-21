from pathlib import Path
import hashlib, json, struct, sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'focus_navigation_contract'))
from source_pin import original,offset
data=original()
def u32(a):return struct.unpack_from('<I',data,offset(data,a,4))[0]
def bytes_at(a,n):return data[offset(data,a,n):offset(data,a,n)+n]
def string(a):
    try:return bytes_at(a,256).split(b'\0')[0].decode('ascii')
    except (ValueError,UnicodeDecodeError):return ''
if __name__=='__main__':
    for a in(0x1c6400,0x1c28b0,0x1c4208,0x1c6380):
        print(hex(a))
        for n in range(0,0x140,4):
            value=u32(a+n);print(f'{n:03x}: {value:08x}',string(value)if value>=0x400000 else '')
    for a,n in((0x4f8e00,128),(0x4f8ea0,32),(0x1b6d10,64),(0x1b6b60,32),(0x4fc820,16)):
        print(hex(a),bytes_at(a,n).hex(),repr(bytes_at(a,n)))
