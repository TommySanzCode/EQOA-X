"""Original instruction/native differential tests, plus separate domain guards."""
from pathlib import Path
import itertools
import json
import os
import random
import subprocess
import unittest

import original_count as original

HERE = Path(__file__).resolve().parent
NATIVE = HERE.parent
COMPILER = Path('C:/msys64/mingw64/bin/g++.exe')


def native_result(report):
    if report['status'] == 'original_count':
        return {'boundary': 0, 'count': report['count'], 'offset': 0}
    if report['status'] == 'boundary':
        return {'boundary': report['native_boundary'], 'count': report['partial_count'], 'offset': report['offset']}
    raise ValueError('Service fixtures are not successful count results')


class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program = original.source()

    def count(self, raw, requested=0):
        return original.execute(raw, requested, program=self.program)

    def test_blank_and_nonnumeric_are_zero_records(self):
        for raw, expected in [(b'\0', 0), (b'\n\0', 1), (b'\n\n\0', 2),
                              (b'garbage\0', 1), (b',other\0', 1),
                              (b'\n1,x\n\nfoo\n\0', 3)]:
            self.assertEqual(self.count(raw)['count'], expected)

    def test_cr_ends_field_but_only_lf_ends_line(self):
        r = self.count(b'3\r9,ignored\r0\n0\r\n\r6\0', 0)
        self.assertEqual(r['count'], 2)
        self.assertEqual([x['field_hex'] for x in r['fields']], ['33', '30', ''])

    def test_no_csv_quotes_or_comment_rules(self):
        r = self.count(b'"1",x\n#1,x\n1junk,x\n  +1,x\0', 1)
        self.assertEqual(r['count'], 2)
        self.assertEqual(self.count(b'"1",x\n#1,x\0')['count'], 2)

    def test_embedded_nul_ignores_tail(self):
        self.assertEqual(self.count(b'0\0\n0\n2147483648\0')['count'], 1)

    def test_decimal_domain(self):
        for raw, value in [(b'-2147483648', -2147483648), (b'+2147483647', 2147483647),
                           (b'\t\v\f +003tail', 3), (b'0x10', 0), (b'+-2', 0), (b'\xff2', 0)]:
            self.assertEqual(self.count(raw + b'\0', value)['count'], 1)

    def test_boundaries_are_not_original_counts(self):
        for raw, kind, partial, offset in [(b'', 'MissingBuffer', 0, 0),
                (b'0', 'MissingTerminator', 0, 1),
                (b'0\n2147483648\0', 'NumericRange', 1, 2),
                (b'0\n-2147483649\0', 'NumericRange', 1, 2),
                (b'0\n' + b'x' * 256 + b'\0', 'FieldLimit', 1, 2)]:
            r = self.count(raw)
            self.assertEqual((r['status'], r['boundary'], r['partial_count'], r['offset']),
                             ('boundary', kind, partial, offset))
            self.assertNotIn('count', r)
        self.assertEqual(self.count(b'x' * 255 + b'\0')['count'], 1)

    def test_service_failure_is_fixture_result_and_does_not_free(self):
        for normalize, load, result, calls in [(-7, 1, -7, [0x91bc, 0x19ac]),
                (0, -9, -9, [0x91bc, 0x19ac, 0x2170]), (0, 0, 0, [0x91bc, 0x19ac, 0x2170])]:
            r = original.execute(b'0\0', 0, normalize=normalize, load=load, program=self.program)
            self.assertEqual((r['status'], r['return_value'], r['count'], r['calls']),
                             ('fixture_service_result', result, None, calls))

    def test_relocation_carry_and_original_identity(self):
        zero, proof = self.program
        changed, relocated = original.source(0x108000)
        self.assertEqual(len(zero), 198)
        self.assertEqual(len(proof['relocations']), 31)
        self.assertEqual(changed[0x108000 + 0x2120] & 65535, 0x11)
        self.assertEqual(changed[0x108000 + 0x2124] & 65535, 0x3060)
        self.assertTrue(all(x['original_word'] == x['relocated_word'] for x in proof['relocations']))
        self.assertNotEqual(proof['relocations'], relocated['relocations'])

    def test_load_delay_reads_old_value_for_exactly_one_instruction(self):
        m = original.Machine(b'0\0', 0, program=self.program)
        m.r[4] = m.buf
        m.r[2] = 99
        # lb v0,0(a0); addu v1,v0,zero; addu t0,v0,zero
        m.words = {0x100: 0x80820000, 0x104: 0x00401821, 0x108: 0x00404021}
        m.instruction(0x100)
        m.instruction(0x104)
        m.instruction(0x108)
        self.assertEqual((m.r[3], m.r[8]), (99, ord('0')))

    def test_branch_delay_runs_on_both_directions(self):
        for value, expected_pc in [(0, 0x110), (1, 0x108)]:
            m = original.Machine(b'0\0', 0, program=self.program)
            m.r[2] = value
            m.words = {0x100: 0x10400003, 0x104: 0x24630001}
            self.assertEqual(m.instruction(0x100), expected_pc)
            self.assertEqual(m.r[3], 1)

    def test_writes_to_owned_input_and_noncount_field_refused(self):
        m = original.Machine(b'0\0', 0, program=self.program)
        with self.assertRaisesRegex(ValueError, 'read-only'):
            m.write(m.buf, 0, 1)
        m.r[4], m.r[6] = 0xb060, 1
        with self.assertRaisesRegex(ValueError, 'count-only'):
            m.instruction(0x1b64)


def cases():
    fixtures = [b'', b'\n', b'\n\n', b'\r', b'\r\n', b'0', b'1', b'-1', b'2',
                b',', b'word', b'"1",x', b'0\r1', b'1\r0\n0', b'1\n\n0\n',
                b'0\0\n1\n', b'2147483647', b'-2147483648', b'2147483648',
                b'-2147483649', b'+' + b'0' * 240 + b'1', b'x' * 255, b'x' * 256]
    prefixes = [b'', b' ', b'\t', b'\v', b'\f', b'  +', b'-', b'+-']
    for prefix, body, suffix in itertools.product(prefixes, [b'0', b'1', b'2147483647', b'2x'], [b'', b',tail', b'\r5']):
        fixtures.append(prefix + body + suffix)
    rng = random.Random(0x23441b64)
    alphabet = b'01239,+-x #"\r\n\t\v\f' + bytes([0x80, 0xff])
    fixtures.extend(bytes(rng.choice(alphabet) for _ in range(rng.randrange(0, 120))) for _ in range(350))
    # One-byte non-NUL fixtures verify every signed LB/LBU first-field value.
    fixtures.extend(bytes([i]) for i in range(1, 256))
    requested = [0, 1, -1, 2, 3, 9, 2147483647, -2147483648]
    return [(raw + b'\0', kind) for index, raw in enumerate(fixtures)
            for kind in (requested if index < 23 else (0, requested[index % len(requested)]))]


def differential(output):
    output.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ)
    env['PATH'] = str(COMPILER.parent) + os.pathsep + env.get('PATH', '')
    executable = output / 'count_driver.exe'
    command = [str(COMPILER), '-std=c++17', '-O2', '-Wall', '-Wextra', '-Werror',
               str(NATIVE / 'count_driver.cpp'), '-o', str(executable)]
    compile_result = subprocess.run(command, text=True, capture_output=True, env=env)
    (output / 'compile.log').write_text(compile_result.stdout + compile_result.stderr)
    compile_result.check_returncode()
    fixtures = cases()
    fixtures += [(b'not-terminated', 0)]
    data = ''.join(f'{kind} {raw.hex()}\n' for raw, kind in fixtures)
    (output / 'input.txt').write_text(data)
    actual = subprocess.run([str(executable)], input=data, capture_output=True, text=True, env=env, check=True)
    (output / 'native.jsonl').write_text(actual.stdout)
    lines = [json.loads(line) for line in actual.stdout.splitlines()]
    if len(lines) != len(fixtures):
        raise AssertionError('Native response count differs')
    visited, steps, interpretations, bounded = set(), 0, 0, 0
    programs = {base: original.source(base) for base in (0, 0x100000, 0x108000)}
    references = []
    for index, ((raw, requested), native) in enumerate(zip(fixtures, lines)):
        for base, program in programs.items():
            alignment = index % 4
            expected = original.execute(raw, requested, base, alignment, program=program)
            if native_result(expected) != native:
                raise AssertionError((index, raw.hex(), requested, base, native, expected))
            interpretations += 1
            steps += expected['steps']
            visited.update(expected.get('visited', []))
            if base == 0:
                bounded += expected['status'] == 'boundary'
                references.append({'hex': raw.hex(), 'type': requested,
                                   **{k: v for k, v in expected.items() if k not in ('visited', 'calls')}})
    (output / 'original.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in references))
    # Count-only must not enter any field>0 or record-writing instructions.
    excluded = set(range(0x23f4, 0x2454, 4)) | set(range(0x1b70, 0x1be4, 4))
    if visited & excluded:
        raise AssertionError('Count-only crossed an excluded record path')
    source_paths = [Path(__file__), HERE / 'original_count.py', NATIVE / 'index_count.hpp',
                    NATIVE / 'count_driver.cpp']
    report = {'status': 'passed', 'native_cases': len(fixtures), 'interpretations': interpretations,
              'original_instructions_executed': steps, 'visited_words': len(visited),
              'differences': 0, 'native_boundary_cases': bounded,
              'original_success_cases': len(fixtures) - bounded,
              'module_bases': list(programs), 'buffer_alignments': [0, 1, 2, 3],
              'inputs': {str(p): original.sha(p.read_bytes()) for p in source_paths},
              'compiler': str(COMPILER), 'compiler_sha256': original.sha(COMPILER.read_bytes()),
              'driver_sha256': original.sha(executable.read_bytes()),
              'reference_sha256': original.sha((output / 'original.jsonl').read_bytes()),
              'native_output_sha256': original.sha((output / 'native.jsonl').read_bytes()),
              'source': programs[0][1], 'original_external_services': False, 'original_hardware': False,
              'limit': 'Original IOP count control/byte extraction only; file/path/cleanup and representable decimal strtol are explicit fixtures. Domain boundary cases are native restrictions, not recovered original returns. Not a full callgraph or PS2 runtime check.'}
    (output / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    return report


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True, help='New owned evidence directory')
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ContractTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        raise SystemExit(1)
    report = differential(args.output.resolve())
    print(json.dumps({k: v for k, v in report.items() if k not in ('inputs', 'source')}))
