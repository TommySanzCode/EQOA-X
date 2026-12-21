"""Prepare the terrain target audit from the preserved prior COFF/XBE checker."""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parent
TARGET=ROOT/'native_prototype/terrain_retry_xbox'

def main():
    source=ROOT/'native_prototype/skitter_xbox_link/audit_target_link.py'
    text=source.read_text(encoding='utf-8')
    build=json.loads((TARGET/'build_report.json').read_text())
    import hashlib
    pin=hashlib.sha256((TARGET/'bin/default.xbe').read_bytes()).hexdigest()
    changes={
        'linked Skitter object':'linked terrain retry object',
        'a2ac87e4176eb078765197d5364148cd6130ad7edb607487f3e0d948a36be74c':pin,
        '_eqoa_skitter_':'_eqoa_terrain_',
        '_eqoa_run_skitter_fixtures':'_eqoa_run_terrain_fixtures',
        "('init', 'step', 'retry')":"('trace',)",
        "('main', 'operations', 'runner', 'fixtures')":"('main', 'operations', 'runner', 'fixtures', 'terrain_data')",
        '5616':'7632','3184':'6256','SKT1-20260911-A':'TRY1-20260911-A',
        "== evidence['unique_dependency_count'] == 66":"== evidence['unique_dependency_count']",
    }
    for old,new in changes.items():
        assert old in text,old
        text=text.replace(old,new)
    needle="    result_address = symbols['_eqoa_terrain_diagnostic']['address']"
    addition='''    geometry_checks=[]
    for room in (199,206):
        package=HERE.parent/'sphere_query/inputs'/('room%d.eqc'%room)
        b=package.read_bytes()
        magic,version,rid,nv,ns,nt,reserved=struct.unpack_from('<8s6I',b)
        assert magic==b'EQCOLL1\\0' and version==1 and rid==room and reserved==0
        assert len(b)==32+12*nv+20*ns+20*nt
        vertices=[struct.unpack_from('<3f',b,32+12*i) for i in range(nv)]
        expected=bytearray()
        for i in range(nt):
            a,c,d,strip,tag=struct.unpack_from('<4Ii',b,32+12*nv+20*ns+20*i)
            expected+=struct.pack('<9fh2xII',*(vertices[a]+vertices[c]+vertices[d]),tag,i,strip)
        assert bytes(expected)==(HERE/('room%d.triangles.bin'%room)).read_bytes()
        address=symbols['_eqoa_terrain_room%d'%room]['address']
        assert mapped_raw(xbe,mapped,address,len(expected))==bytes(expected)
        assert not section_at(address,len(expected))['writable']
        geometry_checks.append(dict(room=room,triangles=nt,bytes=len(expected),address=address,
            package_sha256=sha(package),triangle_sha256=hashlib.sha256(expected).hexdigest()))
'''
    assert needle in text
    text=text.replace(needle,addition+needle)
    text=text.replace("'fixture_bytes': len(fixture_bytes), 'fixture_address': fixture_address,",
        "'fixture_bytes': len(fixture_bytes), 'fixture_address': fixture_address, 'geometry': geometry_checks,")
    target=TARGET/'audit_target_link.py'
    assert not target.exists()
    target.write_text(text,encoding='utf-8')
    print(target)

if __name__=='__main__':main()
