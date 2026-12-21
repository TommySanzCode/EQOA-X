from pathlib import Path
HERE=Path(__file__).resolve().parent;OLD=HERE.parent/'factory_lifecycle_native'
text=(OLD/'test_native.py').read_text()
addition='''
# Extend only this loaded oracle module with the original ApplicationShell data.
raw=source.source.elf.original();blob=source.source.elf.raw(raw,0x1c2a20,0x150);w=struct.unpack('<84I',blob)
root=dict(id=0x1c2a20,object_bytes=w[0x44//4],pre_hook=w[0x54//4],middle_hook=w[0x5c//4],post_hook=w[0x58//4],raw_hex=blob.hex())
source.CLASSES=[*source.CLASSES,root];source.CAT={r['id']:r for r in source.CLASSES}
old_machine=source.Machine
class RootMachine(old_machine):
    def __init__(self):
        super().__init__()
        for c in source.CLASSES:self.write(c['id'],source.source.elf.raw(raw,c['id'],0x150))
        for a,n in ((0x14f2f0,8),(0x14f2f8,28)):
            payload=source.source.elf.raw(raw,a,n);self.words.update(zip(range(a,a+n,4),struct.unpack('<%dI'%(n//4),payload)))
source.Machine=RootMachine
'''
text=text.replace('class Property(C.Structure):',addition+'\nclass Property(C.Structure):')
text=text.replace("str(HERE/'bridge.cpp'),str(BASE/'widget_properties_native/properties.cpp')","str(HERE/'factory_bridge.cpp'),str(HERE/'root_properties.cpp'),str(BASE/'widget_properties_native/properties.cpp')")
text=text.replace("'-Werror','-static'","'-Werror','-Wno-misleading-indentation','-static'")
text=text.replace('7*0x140','8*0x150').replace("wanted=b''.join(bytes.fromhex(row['hex'])for row in result['classes'])","wanted=b''.join(m.bytes(row['id'],0x150)for row in source.CLASSES)")
text=text.replace("HERE/'bridge.cpp'","HERE/'factory_bridge.cpp',HERE/'root_properties.hpp',HERE/'root_properties.cpp',HERE/'factory_derivation.json',HERE/'prepare_factory_test.py',BASE/'factory_lifecycle_native/test_native.py'")
text=text.replace('    # Every class request from actual original initial scene construction.',"    reset()\n    for i in range(32):run(0x1c2a20,[(0x183,rng.getrandbits(64)),(0x184,rng.getrandbits(64)),(0x180,0),(0x181,0),(8,i)])\n    # Every class request from actual original initial scene construction.")
(HERE/'test_factory.py').write_text(text)
