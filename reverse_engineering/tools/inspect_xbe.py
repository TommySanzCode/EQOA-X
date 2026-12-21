"""Read-only structural audit of cxbe-generated XBE files, using local nxdk sources.

This checks a bounded nxdk/cxbe structural profile. It does not verify Xbox
signatures, execute code, prove kernel compatibility, or prove hardware boot.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import struct

HEADER_SIZE = 0x178
CERT_SIZE = 0x1d0
SECTION_SIZE = 56
MAX_FILE = 256 * 1024 * 1024
DEFAULT_NXDK = Path(__file__).resolve().parents[1] / 'vendor' / 'nxdk'
FIELDS = (
    'base_address headers_size image_size image_header_size timestamp certificate_address '
    'section_count section_headers_address init_flags encoded_entry_address tls_address '
    'pe_stack_commit pe_heap_reserve pe_heap_commit pe_base_address pe_image_size pe_checksum '
    'pe_timestamp debug_path_address debug_filename_address debug_unicode_filename_address '
    'encoded_kernel_thunk_address non_kernel_import_address library_count library_address '
    'kernel_library_address xapi_library_address logo_address logo_size'
).split()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def source_definitions(nxdk):
    paths = [nxdk / 'tools/cxbe/Xbe.h', nxdk / 'tools/cxbe/Xbe.cpp',
             nxdk / 'lib/xboxkrnl/xboxkrnl.exe.def']
    texts = [p.read_text(encoding='utf-8') for p in paths]
    keys = {name: int(value, 16) for name, value in re.findall(
        r'const uint32 (XOR_(?:EP|KT)_(?:DEBUG|RETAIL))\s*=\s*(0x[0-9A-Fa-f]+)', texts[0])}
    require(len(keys) == 4, 'Local Xbe.h lacks the four expected XOR key definitions')
    exports = {}
    for line in texts[2].splitlines():
        match = re.match(r'\s*(\S+)\s+@\s*(\d+)\s+NONAME', line)
        if match:
            exports[int(match[2])] = match[1]
    require(len(exports) > 100, 'Local kernel export definitions could not be parsed')
    return {'keys': keys, 'exports': exports, 'files': [
        {'path': str(p.resolve()), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
        for p in paths]}


def inspect_bytes(data, definitions):
    require(HEADER_SIZE <= len(data) <= MAX_FILE, 'File outside bounded XBE size range')
    require(data[:4] == b'XBEH', 'Missing XBEH magic')
    h = dict(zip(FIELDS, struct.unpack_from('<29I', data, 0x104)))
    base, headers, image_size = h['base_address'], h['headers_size'], h['image_size']
    require(HEADER_SIZE <= h['image_header_size'] <= headers <= len(data),
            'Invalid image-header/header file extent')
    require(base == 0x10000, 'Unsupported image base for the local cxbe profile')
    require(headers <= image_size and base + image_size <= 0x100000000,
            'Invalid image virtual extent')
    image_end = base + image_size
    require(0 < h['section_count'] <= 4096, 'Invalid section count')
    require(0 <= h['library_count'] <= 4096, 'Invalid library count')

    def file_bytes(offset, size):
        require(offset >= 0 and size >= 0 and offset <= len(data) - size,
                f'File extent outside XBE: offset {offset:#x}, size {size:#x}')
        return data[offset:offset + size]

    def header_bytes(address, size):
        offset = address - base
        require(offset >= h['image_header_size'] and size >= 0 and offset <= headers - size,
                f'Header metadata outside declared headers: {address:#x}+{size:#x}')
        return file_bytes(offset, size)

    certificate_address = h['certificate_address']
    certificate_size = struct.unpack('<I', header_bytes(certificate_address, 4))[0]
    require(CERT_SIZE <= certificate_size <= 65536, 'Unsupported/truncated certificate size')
    cert = header_bytes(certificate_address, certificate_size)
    section_table_size = h['section_count'] * SECTION_SIZE
    table = header_bytes(h['section_headers_address'], section_table_size)
    cert_range = (certificate_address, certificate_address + certificate_size)
    table_range = (h['section_headers_address'], h['section_headers_address'] + section_table_size)
    require(cert_range[1] <= table_range[0] or table_range[1] <= cert_range[0],
            'Certificate overlaps section-header table')

    def header_string(address, width=1, maximum=4096):
        raw = bytearray()
        for i in range(maximum):
            unit = header_bytes(address + i * width, width)
            if unit == bytes(width):
                return raw.decode('ascii' if width == 1 else 'utf-16-le', errors='strict')
            raw += unit
        raise ValueError('Unterminated bounded header string')

    title_units = struct.unpack_from('<40H', cert, 12)
    title_length = next((i for i, unit in enumerate(title_units) if unit == 0), 40)
    title = cert[12:12 + title_length * 2].decode('utf-16-le', errors='strict')
    certificate = {
        'address': certificate_address, 'file_offset': certificate_address - base,
        'size': certificate_size, 'timestamp': struct.unpack_from('<I', cert, 4)[0],
        'title_id': struct.unpack_from('<I', cert, 8)[0], 'title': title,
        'title_null_terminated': title_length < 40,
        'alternate_title_ids': list(struct.unpack_from('<16I', cert, 0x5c)),
        'allowed_media': struct.unpack_from('<I', cert, 0x9c)[0],
        'game_region': struct.unpack_from('<I', cert, 0xa0)[0],
        'game_ratings': struct.unpack_from('<I', cert, 0xa4)[0],
        'disk_number': struct.unpack_from('<I', cert, 0xa8)[0],
        'version': struct.unpack_from('<I', cert, 0xac)[0],
        'key_areas_all_zero': not any(cert[0xb0:CERT_SIZE]),
        'sha256': hashlib.sha256(cert).hexdigest(),
    }
    sections = []
    for index in range(h['section_count']):
        flags, va, virtual_size, raw, raw_size, name_va, refs, head_ref, tail_ref, digest = \
            struct.unpack_from('<9I20s', table, index * SECTION_SIZE)
        require(virtual_size > 0 and base + headers <= va <= image_end - virtual_size,
                f'Section {index} virtual extent outside image or overlaps headers')
        require(raw_size <= virtual_size, f'Section {index} raw size exceeds virtual size')
        require(raw_size == 0 or raw >= headers, f'Section {index} raw data overlaps headers')
        contents = file_bytes(raw, raw_size)
        name = header_string(name_va, maximum=9)
        head_value = struct.unpack('<H', header_bytes(head_ref, 2))[0] if head_ref else None
        tail_value = struct.unpack('<H', header_bytes(tail_ref, 2))[0] if tail_ref else None
        sections.append({
            'index': index, 'name': name, 'flags': flags,
            'writable': bool(flags & 1), 'preload': bool(flags & 2), 'executable': bool(flags & 4),
            'inserted_file': bool(flags & 8), 'head_page_read_only': bool(flags & 16),
            'tail_page_read_only': bool(flags & 32), 'unknown_flags': flags & ~63,
            'virtual_address': va, 'virtual_size': virtual_size, 'virtual_end': va + virtual_size,
            'raw_offset': raw, 'raw_size': raw_size, 'raw_end': raw + raw_size,
            'zero_fill_size': virtual_size - raw_size, 'name_address': name_va,
            'reference_count': refs, 'head_shared_reference_address': head_ref,
            'tail_shared_reference_address': tail_ref,
            'head_shared_reference_value': head_value, 'tail_shared_reference_value': tail_value,
            'stored_digest_hex': digest.hex(), 'stored_digest_all_zero': not any(digest),
            'digest_verification': 'not performed; local cxbe writer initializes this field to zero',
            'raw_sha256': hashlib.sha256(contents).hexdigest(),
        })
    for a, b in zip(sorted(sections, key=lambda s: s['virtual_address']),
                    sorted(sections, key=lambda s: s['virtual_address'])[1:]):
        require(a['virtual_end'] <= b['virtual_address'], 'Overlapping section virtual extents')
    raw_sections = sorted((s for s in sections if s['raw_size']), key=lambda s: s['raw_offset'])
    for a, b in zip(raw_sections, raw_sections[1:]):
        require(a['raw_end'] <= b['raw_offset'], 'Overlapping section raw extents')
    require(max(s['virtual_end'] for s in sections) == image_end,
            'Image size does not end at last section as local cxbe emits')

    def mapping(address, size=1, backed=False, executable=False):
        matches = [s for s in sections if s['virtual_address'] <= address
                   and size >= 0 and address <= s['virtual_end'] - size]
        if len(matches) != 1:
            return None
        s = matches[0]
        if executable and not s['executable']:
            return None
        if backed and address + size > s['virtual_address'] + s['raw_size']:
            return None
        return s

    def memory_bytes(address, size):
        require(0 <= size <= MAX_FILE, 'Unbounded memory read request')
        if base <= address and address + size <= base + headers:
            return file_bytes(address - base, size)
        s = mapping(address, size)
        require(s is not None, f'Virtual address range unmapped: {address:#x}+{size:#x}')
        offset = address - s['virtual_address']
        stored = max(0, min(size, s['raw_size'] - offset))
        return file_bytes(s['raw_offset'] + offset, stored) + bytes(size - stored) if stored else bytes(size)

    def thunk_table(address, ordinal=True):
        require(address % 4 == 0 and mapping(address, 4, backed=True) is not None,
                'Thunk table address is not aligned and file-backed')
        entries = []
        for i in range(4096):
            word_address = address + i * 4
            # The terminator must exist on disk; arbitrary zero-fill is not a proof of termination.
            require(mapping(word_address, 4, backed=True) is not None,
                    'Thunk table crosses file-backed section extent before terminator')
            value = struct.unpack('<I', memory_bytes(word_address, 4))[0]
            if value == 0:
                return {'address': address, 'entry_count': len(entries), 'entries': entries,
                        'terminator_address': word_address, 'terminated_on_disk': True}
            require(value & 0x80000000 != 0, 'Unsupported non-ordinal thunk entry in cxbe audit profile')
            number = value & 0x7fffffff
            entry = {'word': value, 'ordinal': number}
            if ordinal:
                entry['local_kernel_export'] = definitions['exports'].get(number)
                require(entry['local_kernel_export'] is not None,
                        f'Kernel ordinal {number} absent from pinned local export definitions')
            entries.append(entry)
        raise ValueError('Thunk table exceeds bounded entry limit')

    candidates = []
    for mode in ('RETAIL', 'DEBUG'):
        entry = h['encoded_entry_address'] ^ definitions['keys']['XOR_EP_' + mode]
        thunk = h['encoded_kernel_thunk_address'] ^ definitions['keys']['XOR_KT_' + mode]
        entry_section = mapping(entry, backed=True, executable=True)
        plausible_thunk = thunk == 0 or mapping(thunk, 4, backed=True) is not None
        candidates.append({'mode': mode.lower(), 'entry_address': entry, 'kernel_thunk_address': thunk,
                           'entry_in_executable_file_backed_section': entry_section is not None,
                           'entry_section': entry_section['name'] if entry_section else None,
                           'thunk_mapped_or_absent': plausible_thunk,
                           'plausible_pair': entry_section is not None and plausible_thunk})
    plausible = [c for c in candidates if c['plausible_pair']]
    require(len(plausible) == 1, 'Entry/thunk XOR mode is invalid or ambiguous')
    selected = plausible[0]
    kernel_thunks = thunk_table(selected['kernel_thunk_address']) if selected['kernel_thunk_address'] else None

    libraries = []
    if h['library_count']:
        library_data = header_bytes(h['library_address'], h['library_count'] * 16)
        for i in range(h['library_count']):
            name, major, minor, build, flags = struct.unpack_from('<8s4H', library_data, i * 16)
            libraries.append({'name': name.split(b'\0')[0].decode('ascii'), 'major': major,
                              'minor': minor, 'build': build, 'qfe': flags & 0x1fff,
                              'approval_field': (flags >> 13) & 3, 'debug_build': bool(flags & 0x8000)})
    for key in ('kernel_library_address', 'xapi_library_address'):
        if h[key]:
            header_bytes(h[key], 16)
    if h['logo_size']:
        logo = header_bytes(h['logo_address'], h['logo_size'])
        logo_metadata = {'address': h['logo_address'], 'size': len(logo),
                         'sha256': hashlib.sha256(logo).hexdigest(), 'rle_decoded': False}
    else:
        logo_metadata = None
    debug = {}
    for key, width in [('debug_path_address', 1), ('debug_filename_address', 1),
                       ('debug_unicode_filename_address', 2)]:
        debug[key] = header_string(h[key], width) if h[key] else None

    tls = None
    if h['tls_address']:
        raw_start, raw_end, index_addr, callback_addr, zero_fill, characteristics = struct.unpack(
            '<6I', memory_bytes(h['tls_address'], 24))
        require(raw_end >= raw_start and raw_end - raw_start + zero_fill <= image_size,
                'TLS data extent/zero-fill exceeds bounded image scope')
        tls_mapping = mapping(raw_start, raw_end - raw_start) if raw_start != raw_end else None
        require(raw_start == raw_end or tls_mapping is not None, 'TLS data range is unmapped')
        index_mapping = mapping(index_addr, 4)
        require(index_mapping is not None and index_mapping['writable'], 'TLS index is not writable mapped memory')
        callbacks = []
        if callback_addr:
            for i in range(4096):
                callback = struct.unpack('<I', memory_bytes(callback_addr + 4 * i, 4))[0]
                if not callback:
                    break
                require(mapping(callback, backed=True, executable=True) is not None,
                        'TLS callback is not an executable file-backed address')
                callbacks.append(callback)
            else:
                raise ValueError('Unterminated bounded TLS callback table')
        template = memory_bytes(raw_start, raw_end - raw_start) if raw_start != raw_end else b''
        tls = {'directory_address': h['tls_address'], 'data_start': raw_start, 'data_end': raw_end,
               'template_size': len(template), 'template_sha256': hashlib.sha256(template).hexdigest(),
               'template_wholly_file_backed': mapping(raw_start, len(template), backed=True) is not None,
               'index_address': index_addr, 'index_initial_value': struct.unpack('<I', memory_bytes(index_addr, 4))[0],
               'callback_table_address': callback_addr, 'callbacks': callbacks,
               'zero_fill': zero_fill, 'characteristics': characteristics}

    non_kernel = []
    if h['non_kernel_import_address']:
        for i in range(256):
            first, name_address = struct.unpack('<2I', header_bytes(h['non_kernel_import_address'] + i * 8, 8))
            if first == name_address == 0:
                break
            require(first != 0 and name_address != 0, 'Partial non-kernel import terminator')
            non_kernel.append({'name': header_string(name_address, 2), 'thunks': thunk_table(first, ordinal=False)})
        else:
            raise ValueError('Unterminated non-kernel import table')

    end_of_raw = max([headers] + [s['raw_end'] for s in raw_sections])
    tail = file_bytes(end_of_raw, len(data) - end_of_raw)
    signature = data[4:0x104]
    return {
        'schema': 'nxdk-xbe-structural-audit-1', 'structural_checks_passed': True,
        'hardware_execution_tested': False, 'emulator_execution_tested': False,
        'profile': 'bounded pinned nxdk/cxbe output; stricter than a general XBE loader',
        'file_size': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
        'header': h, 'header_timestamp_utc': datetime.fromtimestamp(h['timestamp'], timezone.utc).isoformat(),
        'pe_stack_field_note': 'Local cxbe copies PE SizeOfStackReserve into the XBE field named dwPeStackCommit.',
        'header_sha256': hashlib.sha256(data[:headers]).hexdigest(), 'certificate': certificate,
        'sections': sections, 'xor_candidates': candidates, 'selected_xor_mode': selected['mode'],
        'entry_address': selected['entry_address'], 'entry_section': selected['entry_section'],
        'kernel_thunks': kernel_thunks, 'tls': tls, 'libraries': libraries,
        'non_kernel_imports': non_kernel, 'debug_metadata': debug, 'logo': logo_metadata,
        'trailing_padding': {'offset': end_of_raw, 'size': len(tail), 'all_zero': not any(tail)},
        'signature': {'all_zero': not any(signature), 'sha256': hashlib.sha256(signature).hexdigest(),
                      'verified': False,
                      'status': 'unset/all zero, consistent with local cxbe writer' if not any(signature) else 'present but not verified'},
        'source_definitions': definitions['files'],
        'limits': ['Structural consistency does not establish signature validity, hardware boot, or runtime correctness.',
                   'Retail/debug describes the selected XOR constants, not a signature or console security state.',
                   'Section digest fields are reported; no Xbox section digest/signature verification was performed.',
                   'Kernel ordinals resolve against the pinned local nxdk export list; target-kernel compatibility is untested.',
                   'Image size excludes later heap, thread-stack, graphics, and other runtime allocations.',
                   'No executable instructions were run; no Xbox or emulator execution was attempted.',
                   'Logo bounds/hash checked, but logo RLE decoding and full loader semantics are out of scope.'],
    }


def audit_markdown(report):
    h, c = report['header'], report['certificate']
    k = report['kernel_thunks']
    lines = ['# XBE structural audit', '',
             f"`{c['title']}` passes the bounded nxdk/cxbe structural checks. The file has {report['file_size']:,} bytes and {len(report['sections'])} sections. This is a static file audit; it does not establish signature validity or successful Xbox execution.", '',
             f"Input: `{report.get('input', '(in-memory)')}`", '', f"SHA-256: `{report['sha256']}`", '',
             f"Title ID: `{c['title_id']:#010x}`. Image base `{h['base_address']:#010x}`, virtual size `{h['image_size']:#x}` ({h['image_size']:,} bytes), header size `{h['headers_size']:#x}`.", '',
             f"The unique plausible XOR mode is **{report['selected_xor_mode']}**. The decoded entry `{report['entry_address']:#010x}` is backed by executable `{report['entry_section']}` bytes. " +
             (f"The kernel thunk table at `{k['address']:#010x}` has {k['entry_count']} entries, each matching the pinned kernel export list, and a file-backed zero terminator." if k else 'The decoded kernel thunk address is zero.'), '',
             '| Section | Virtual address | Virtual bytes | File offset | Stored bytes | Zero-fill bytes | Executable |',
             '|---|---:|---:|---:|---:|---:|---|']
    for s in report['sections']:
        lines.append(f"| {s['name']} | `{s['virtual_address']:#x}` | {s['virtual_size']:,} | `{s['raw_offset']:#x}` | {s['raw_size']:,} | {s['zero_fill_size']:,} | {s['executable']} |")
    lines += ['', 'Certificate, section table, section names, shared-page counters, library metadata, debug strings, and logo fit the declared header region. Section file and memory ranges remain in bounds and do not overlap; the image extent ends at the final section.', '']
    if report['tls']:
        t = report['tls']
        lines += [f"TLS template: `{t['data_start']:#x}` through `{t['data_end']:#x}` (exclusive), {t['template_size']} bytes. Wholly backed by file bytes: **{t['template_wholly_file_backed']}**. The inspector models section zero-fill separately, validates the writable TLS index location, and checks any listed callback targets.", '']
    lines += [f"Digital signature: **{report['signature']['status']}**. Signature verification: **not performed**. " +
              ('All section digest fields are also zero. ' if all(s['stored_digest_all_zero'] for s in report['sections']) else '') +
              'The local `Xbe.cpp` writer explicitly initializes these fields to zero; this is not evidence of an authenticated retail executable.', '',
              'Source definitions:', '']
    lines += [f"- `{s['path']}` — SHA-256 `{s['sha256']}`." for s in report['source_definitions']]
    if report.get('self_test'):
        lines += ['', f"Inspector self-test: baseline passed; {report['self_test']['rejected_mutations']} malformed in-memory inputs rejected. The input file was not changed."]
    lines += ['', 'Limits:', ''] + ['- ' + x for x in report['limits']]
    return '\n'.join(lines) + '\n'


def self_test(data, definitions):
    baseline = inspect_bytes(data, definitions)
    section_offset = baseline['header']['section_headers_address'] - baseline['header']['base_address']
    mutations = [
        ('magic', 0, b'NOPE', 'Missing XBEH'),
        ('header extent', 0x108, struct.pack('<I', len(data) + 1), 'Invalid image-header/header'),
        ('certificate address', 0x118, struct.pack('<I', 0xfffffff0), 'Header metadata outside'),
        ('section count', 0x11c, struct.pack('<I', 0xffffffff), 'Invalid section count'),
        ('raw range', section_offset + 12, struct.pack('<I', len(data)), 'File extent outside'),
        ('virtual range', section_offset + 4, struct.pack('<I', 0xfffffff0), 'virtual extent outside'),
        ('entry address', 0x128, struct.pack('<I', 0), 'Entry/thunk XOR mode'),
    ]
    def virtual_to_file(address):
        s = next(s for s in baseline['sections']
                 if s['virtual_address'] <= address < s['virtual_address'] + s['raw_size'])
        return s['raw_offset'] + address - s['virtual_address']
    if baseline['kernel_thunks'] and baseline['kernel_thunks']['entry_count']:
        mutations.append(('unknown kernel ordinal', virtual_to_file(baseline['kernel_thunks']['address']),
                          struct.pack('<I', 0x8000ffff), 'Kernel ordinal 65535 absent'))
    if baseline['tls']:
        mutations.append(('TLS data extent', virtual_to_file(baseline['header']['tls_address']) + 4,
                          struct.pack('<I', 0xffffffff), 'TLS data extent/zero-fill exceeds'))
    for name, offset, replacement, expected in mutations:
        changed = bytearray(data)
        changed[offset:offset + len(replacement)] = replacement
        try:
            inspect_bytes(changed, definitions)
        except ValueError as error:
            require(expected in str(error), f'Unexpected self-test failure for {name}: {error}')
        else:
            raise ValueError(f'Malformed {name} accepted')
    try:
        inspect_bytes(data[:HEADER_SIZE - 1], definitions)
    except ValueError:
        pass
    else:
        raise ValueError('Truncated header accepted')
    return {'baseline_passed': True, 'rejected_mutations': len(mutations) + 1, 'input_modified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--output-json', type=Path)
    parser.add_argument('--output-md', type=Path)
    parser.add_argument('--nxdk', type=Path, default=DEFAULT_NXDK)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    require(HEADER_SIZE <= args.input.stat().st_size <= MAX_FILE, 'Input size outside inspector bounds')
    require(all(p is None or p.resolve() != args.input.resolve() for p in (args.output_json, args.output_md)),
            'Refusing to overwrite the inspected executable')
    if args.output_json and args.output_md:
        require(args.output_json.resolve() != args.output_md.resolve(), 'JSON and Markdown outputs must differ')
    data = args.input.read_bytes()
    definitions = source_definitions(args.nxdk)
    report = inspect_bytes(data, definitions)
    report['input'] = str(args.input.resolve())
    report['inspector_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if args.self_test:
        report['self_test'] = self_test(data, definitions)
    for path, text in ((args.output_json, json.dumps(report, indent=2) + '\n'),
                       (args.output_md, audit_markdown(report))):
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')
    print(json.dumps({'structural_checks_passed': True, 'title': report['certificate']['title'],
                      'sections': len(report['sections']), 'sha256': report['sha256'],
                      'xor_mode': report['selected_xor_mode'], 'signature_verified': False,
                      'hardware_execution_tested': False,
                      'self_test': report.get('self_test'),
                      'output_json': str(args.output_json) if args.output_json else None,
                      'output_md': str(args.output_md) if args.output_md else None}))


if __name__ == '__main__':
    main()
