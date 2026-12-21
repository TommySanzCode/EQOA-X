"""Generate the pinned app-local AC97 backend; normal paired output is default."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SDK_SOURCE = HERE.parents[2] / 'vendor/nxdk/lib/hal/audio.c'
EXPECTED = '6cf57fc5946c614acdae37194a03cb2b850f722e160bbcf43b84d15646b335ec'
PLAY = '\tpb[0x17B] = 0x1d; // PCM out - run, allow interrupts\n'
PROVIDE = '''\tpac97device->pcmSpdifDescriptor[pac97device->nextDescriptor].bufferStartAddress    = address;
\tpac97device->pcmSpdifDescriptor[pac97device->nextDescriptor].bufferLengthInSamples = wordCount;
\tpac97device->pcmSpdifDescriptor[pac97device->nextDescriptor].bufferControl         = bufferControl;
\tpb[0x175] = pac97device->nextDescriptor; // set last active descriptor
\tdigitalBufferCount++;
'''
PREAMBLE = '''// App-local nxdk HAL adaptation. The SDK source remains unchanged.
// EQOA_AC97_ANALOG_ONLY=1 is an explicit xemu compatibility policy:
// do not queue or start the unimplemented S/PDIF DMA output. Real descriptor
// retirement controls buffer release, including last-valid halts and coalesced
// interrupts. Paired mode waits for both outputs; no completion is invented.
// Init/reset/pause device programming is preserved. See audio_hal_recovery.h.
#include "audio_backend_mode.h"

unsigned EqoaAudioOutputMask(void) { return EQOA_AUDIO_OUTPUT_MASK; }

'''


def transform(source):
    if hashlib.sha256(source).hexdigest() != EXPECTED:
        raise ValueError('Review changes to the installed nxdk audio HAL before rebuilding')
    text = source.decode('utf-8').replace('\r\n', '\n')
    def replace(original, replacement):
        nonlocal text
        if text.count(original) != 1:raise ValueError('Pinned HAL patch anchor is not unique')
        text=text.replace(original,replacement)
    replace(PLAY, '#if !EQOA_AC97_ANALOG_ONLY\n' + PLAY + '#endif\n')
    replace('AC97_DEVICE ac97Device;\n','AC97_DEVICE ac97Device;\n#include "audio_hal_recovery.h"\n')
    start=text.index('static void __stdcall DPC(');end=text.index('// Although we have',start)
    text=text[:start]+'''static void __stdcall DPC(PKDPC Dpc, PVOID DeferredContext,
                          PVOID SystemArgument1, PVOID SystemArgument2)
{
    EqoaAudioDpcBody();
}

'''+text[end:]
    start=text.index('// Although we have');end=text.index('void XDumpAudioStatus',start)
    text=text[:start]+'''// Real descriptor retirement, rather than one callback per interrupt bit.
static BOOLEAN __stdcall ISR(PKINTERRUPT Interrupt, PVOID ServiceContext)
{
    return EqoaAudioIsrBody();
}

'''+text[end:]
    replace('\tdigitalDrained = false;\n','\tdigitalDrained = false;\n\tEqoaAudioResetAccounting();\n')
    start=text.index('void XAudioProvideSamples(')
    text=text[:start]+'''void XAudioProvideSamples(unsigned char *buffer, unsigned short bufferLength, int isFinal)
{
    EqoaAudioProvide(buffer, bufferLength, isFinal);
}
'''
    return (PREAMBLE + text).encode('utf-8')


def prepare(source=SDK_SOURCE, output_directory=HERE):
    source, output_directory = Path(source).resolve(), Path(output_directory).resolve()
    original = source.read_bytes()
    patched = transform(original)
    if source.parent == output_directory:
        raise ValueError('Output must be app-local, outside the installed HAL directory')
    output_directory.mkdir(parents=True, exist_ok=True)
    output = output_directory / 'audio_hal_local.c'
    output.write_bytes(patched)
    if source.read_bytes() != original:
        raise RuntimeError('Installed HAL changed during generation')
    result = {
        'source': str(source), 'source_sha256': EXPECTED,
        'output': str(output), 'output_sha256': hashlib.sha256(patched).hexdigest(),
        'replacement_count': 6, 'sdk_modified': False,
        'mode_header': 'audio_backend_mode.h', 'mode_export': 'EqoaAudioOutputMask',
        'default_policy': 'paired analog and digital output',
        'explicit_mode': 'EQOA_AC97_ANALOG_ONLY=1 disables digital queue/start only',
        'purpose': 'Account actual CIV/last-valid descriptor retirement, serialize producer publication, and preserve every completion across coalesced DPC scheduling; optionally disable absent xemu S/PDIF output.',
        'recovery_header':str(HERE/'audio_hal_recovery.h'),
        'recovery_header_sha256':hashlib.sha256((HERE/'audio_hal_recovery.h').read_bytes()).hexdigest(),
        'unchanged': ['startup/reset/pause device programming', 'buffer format and timing'],
        'fault_export':'EqoaAudioFaulted returns nonzero on inconsistent progress or queue ownership',
    }
    (output_directory / 'audio_hal_patch.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    return result


if __name__ == '__main__':
    print(json.dumps(prepare(), indent=2))
