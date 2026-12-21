"""Generate an app-local pbkit core with the reviewed lost-VBlank fix."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SDK_SOURCE = HERE.parents[2] / 'vendor/nxdk/lib/pbkit/pbkit.c'
EXPECTED = '07323e1b5e7c3f3206868ed0b6b91ed3afe445bfc571d628fbd3bceedbba3e2a'
OLD = '        //screen swapping has been done already, theoretically, in ISR\n'
NEW = '''        // A VBlank may become pending after ISR's check, or be serviced by
        // a manual drain loop. Complete that queued flip before consuming it.
        if (pb_debug_screen_active==0)
        {
            DWORD frame=pb_FBAddr[pb_BackBufferIndex[next]]&0x03FFFFFF;
            if ((VIDEOREG(PCRTC_START)&0x03FFFFFF)!=frame)
                VIDEOREG(PCRTC_START)=frame;
        }
'''


def prepare():
    before = hashlib.sha256(SDK_SOURCE.read_bytes()).hexdigest()
    assert before == EXPECTED, 'Review changes to the installed pbkit before rebuilding'
    text = SDK_SOURCE.read_text()
    assert text.count(OLD) == 1
    patched = text.replace(OLD, NEW)
    output = HERE / 'pbkit_local.c'
    output.write_text(patched, newline='\n')
    assert hashlib.sha256(SDK_SOURCE.read_bytes()).hexdigest() == before
    result = {'source': str(SDK_SOURCE), 'source_sha256': before,
              'output_sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
              'replacement_count': 1, 'sdk_modified': False,
              'purpose': 'Complete a queued scanout before VBlank retirement; preserve debug-screen behavior.'}
    (HERE / 'pbkit_patch.json').write_text(json.dumps(result, indent=2) + '\n')
    return result


if __name__ == '__main__':
    print(json.dumps(prepare(), indent=2))
