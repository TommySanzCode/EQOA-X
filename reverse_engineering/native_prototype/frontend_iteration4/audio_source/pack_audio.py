"""Embed the five unmodified original UI banks and pinned SPU2 Gaussian constants."""
from pathlib import Path
import hashlib,json,re
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];NATIVE=HERE.parent/'native'
def main():
    NATIVE.mkdir(exist_ok=True);old=ROOT/'native_prototype/front_end_fidelity/media_work'
    cases=[(8,'UI_Menu_close',0x3eb33333),(9,'UI_Menu_end',0x3eb33333),(11,'nav_click',0x3f800000),(13,'UI_Menu_select2',0x3eb33333),(15,'UI_PrivateChat',0x3eb33333)]
    lines=['// Generated from unmodified original UI.CSF banks. Local-use game asset data.','#pragma once','#include <cstdint>','namespace eqoa_frontend { namespace ui_audio {'];rows=[]
    for id,name,gain in cases:
        p=old/(name+'.adpcm');b=p.read_bytes();assert len(b)%16==0 and b[:16]==bytes(16)
        assert all(b[i+1]==(1 if i==len(b)-16 else 0) for i in range(0,len(b),16))
        lines.append('static const uint8_t bank_%d[]={%s};'%(id,','.join(str(v)for v in b)))
        rows.append({'id':id,'name':name,'gain_bits':hex(gain),'rate':11025,'bytes':len(b),'blocks':len(b)//16,'leading_zero_block':True,'last_flag':1,'sha256':hashlib.sha256(b).hexdigest(),'source':str(p.relative_to(ROOT))})
    lines.append('static const Resource resources[]={')
    lines.extend('{%d,bank_%d,sizeof(bank_%d),%s},'%(id,id,id,'1.0f' if gain==0x3f800000 else '0.35f')for id,name,gain in cases)
    lines+=['};','}}'];(NATIVE/'ui_audio_assets.hpp').write_text('\n'.join(lines)+'\n')
    text=(HERE/'reference/interpolate_table.h').read_text();start=text.index('interpTable');data=text[start:]
    values=re.findall(r'\{\s*(-?0x[0-9A-Fa-f]+),\s*(-?0x[0-9A-Fa-f]+),\s*(-?0x[0-9A-Fa-f]+),\s*(-?0x[0-9A-Fa-f]+)\s*\}',data)
    assert len(values)==256
    header='// SPDX-FileCopyrightText: 2002-2026 PCSX2 Dev Team\n// SPDX-License-Identifier: GPL-3.0-or-later\n// Table generator: Near; credits nocash and Ryphecha.\n// Pinned source and full license: ../audio_source/reference/.\n#pragma once\n#include <cstdint>\nnamespace eqoa_frontend { namespace ui_audio {\nstatic const int16_t gaussian[256][4]={\n'
    header+='\n'.join('{'+','.join(v)+'},'for v in values)+'\n};\n}}\n'
    (NATIVE/'ui_audio_gaussian.hpp').write_text(header)
    (HERE/'assets.json').write_text(json.dumps(rows,indent=2)+'\n');print('five original banks and256 Gaussian rows packed')
if __name__=='__main__':main()
