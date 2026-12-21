"""Generate Xbox C arrays from the already-verified sampled-bone interchange."""
from pathlib import Path
import hashlib
import json
import struct

HERE=Path(__file__).resolve().parent


def h(data):return hashlib.sha256(data).hexdigest()


def number(v):
    s=format(v,'.9g')
    if '.' not in s and 'e' not in s.lower():s+='.0'
    return s+'f'


def generate():
    source=HERE.parent/'viewer/data/char_animation.eqs'
    info=json.loads((source.parent/'skin_manifest.json').read_text())
    verification=json.loads((HERE.parent/'viewer/skin_verification.json').read_text())
    data=source.read_bytes()
    assert h(data)==info['sha256']==verification['skin_sha256']
    assert data[:8]==b'EQSKIN1\0' and len(data)==39864
    assert struct.unpack_from('<6I2f',data,8)==(1,0x85a45,332,40,12,10,1/128,struct.unpack('<f',struct.pack('<f',1/127))[0])
    folder=HERE/'animation_data';folder.mkdir(exist_ok=True)
    (folder/'char_animation.eqs').write_bytes(data)
    offset=40;influences=data[offset:offset+332*12];offset+=len(influences)
    inverse=data[offset:offset+40*64];offset+=len(inverse)
    bind=data[offset:offset+40*64];offset+=len(bind)
    current=data[offset:];assert len(current)==12*40*64
    lines=['/* Generated from audited EQSKIN1 bone samples; no baked vertex frames. */',
           '#define EQOA_SKIN_VERTICES 332u','#define EQOA_SKIN_BONES 40u','#define EQOA_SKIN_FRAMES 12u',
           'typedef struct { uint8_t bones[4], weights[4]; int8_t normal[3]; uint8_t pad; } EqoaInfluence;',
           '_Static_assert(sizeof(EqoaInfluence)==12, "influence record layout");',
           'static const EqoaInfluence eqoa_influences[EQOA_SKIN_VERTICES] = {']
    for i in range(332):
        b,w,n=struct.unpack_from('<4B',influences,12*i),struct.unpack_from('<4B',influences,12*i+4),struct.unpack_from('<3b',influences,12*i+8)
        assert sum(w)==127 and all(weight<=127 and (bone<40 or (bone==255 and weight==0)) for bone,weight in zip(b,w))
        lines.append('    {{'+','.join(map(str,b))+'},{'+','.join(map(str,w))+'},{'+','.join(map(str,n))+'},0},')
    lines.append('};')
    def matrices(name,blob,frames):
        shape='[EQOA_SKIN_BONES][16]' if frames==1 else '[EQOA_SKIN_FRAMES][EQOA_SKIN_BONES][16]'
        lines.append('static const float '+name+shape+' = {')
        for f in range(frames):
            if frames>1:lines.append('  {')
            for b in range(40):lines.append('    {'+','.join(number(v) for v in struct.unpack_from('<16f',blob,(f*40+b)*64))+'},')
            if frames>1:lines.append('  },')
        lines.append('};')
    matrices('eqoa_inverse_bind',inverse,1)
    matrices('eqoa_current',current,12)
    lines.append('#ifdef EQOA_SKIN_HOST_TEST')
    matrices('eqoa_bind',bind,1)
    lines.append('#endif')
    (HERE/'skin_data.h').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    blobs=HERE/'generated_blobs';blobs.mkdir(exist_ok=True)
    arrays=[]
    for name,blob in [('skin.influences',influences),('skin.inverse_bind',inverse),('skin.current',current)]:
        (blobs/(name+'.bin')).write_bytes(blob)
        arrays.append({'name':name,'bytes':len(blob),'sha256':h(blob),'blob_path':'generated_blobs/'+name+'.bin'})
    manifest={'source_interchange':str(source),'source_interchange_sha256':h(data),
        'retained_interchange':'animation_data/char_animation.eqs','source_manifest':info,
        'host_verification':str(HERE.parent/'viewer/skin_verification.json'),
        'header_sha256':h((HERE/'skin_data.h').read_bytes()),'production_arrays':arrays,
        'bind_matrices_host_test_only':True,'baked_vertex_frames':False,
        'sample_rate':10,'authored_speed_applied':False,'all_source_mesh_arrays_preserved':True}
    (HERE/'animation_data/provenance.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    return manifest


if __name__=='__main__':print(json.dumps(generate(),indent=2))
