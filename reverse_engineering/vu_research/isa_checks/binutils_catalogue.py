# SPDX-License-Identifier: GPL-3.0-or-later
# Field encodings adapted from PS2dev GNU binutils (FSF); see primary/binutils.
"""Independent static VU opcode classification from the pinned GNU table.

This is an audit helper, not an assembler/emulator. It reads the unchanged
PS2dev binutils table and evaluates only its integer mask/value expressions.
It does not import the PCSX2 disassembler or execute downloaded source.
"""
from pathlib import Path
import ast
import re

HERE = Path(__file__).resolve().parent


def field(value, bits, shift):
    return (value & ((1 << bits) - 1)) << shift


FIELDS = {
    'VT': (5, 16), 'VS': (5, 11), 'VD': (5, 6), 'VDEST': (4, 21),
    'VUF': (5, 27), 'VURES': (2, 25), 'VUOP4': (4, 2),
    'VUOP6': (6, 0), 'VUOP9': (9, 2), 'VUOP11': (11, 0),
    'VUBC': (2, 0), 'VLOP6': (6, 0), 'VLOP7': (7, 25),
    'VLOP11': (11, 0), 'VLIMM11': (11, 0), 'VLFTF': (2, 23),
    'VLFSF': (2, 21), 'VLUIMM12TOP': (1, 21), 'VLUIMM15TOP': (4, 21),
}
MASK_NAMES = {
    'MT': 'VT', 'MS': 'VS', 'MD': 'VD', 'MDEST': 'VDEST',
    'MURES': 'VURES', 'MUOP4': 'VUOP4', 'MUOP6': 'VUOP6',
    'MUOP9': 'VUOP9', 'MUOP11': 'VUOP11', 'MLOP6': 'VLOP6',
    'MLOP7': 'VLOP7', 'MLOP11': 'VLOP11', 'MLIMM11': 'VLIMM11',
    'MLUIMM12TOP': 'VLUIMM12TOP', 'MLUIMM15TOP': 'VLUIMM15TOP',
}
CONSTANTS = {name: field(-1, *FIELDS[f]) for name, f in MASK_NAMES.items()}
CONSTANTS.update(MLB24=1 << 24, MLUIMM12UNUSED=7 << 22)


def evaluate(expression):
    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return node.value
        if isinstance(node, ast.Name) and node.id in CONSTANTS:
            return CONSTANTS[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Invert):
            return ~visit(node.operand)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return visit(node.left) + visit(node.right)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            args = [visit(a) for a in node.args]
            if node.func.id == 'V' and len(args) == 3:
                return field(*args)
            if node.func.id in FIELDS and len(args) == 1:
                return field(args[0], *FIELDS[node.func.id])
        raise ValueError(f'unsupported table expression: {expression}')
    return visit(ast.parse(expression.strip(), mode='eval').body)


def catalogue():
    source = HERE / 'primary/binutils/dvp-opc.c'
    text = source.read_text(encoding='utf-8')
    tables = {}
    row = re.compile(r'\{\s*"([a-z0-9]+)"\s*,\s*\{(.*?)\},\s*(.*?)\s*\},?\s*$')
    for half in ('upper', 'lower'):
        block = text.split(f'const struct dvp_opcode vu_{half}_opcodes[] =', 1)[1].split('\n};', 1)[0]
        entries = []
        for line in block.splitlines():
            if not line.lstrip().startswith('{ "'):
                continue
            match = row.search(line)
            assert match, line
            mnemonic, syntax, expressions = match.groups()
            fields, start, depth = [], 0, 0
            for i, c in enumerate(expressions):
                if c == '(':
                    depth += 1
                elif c == ')':
                    depth -= 1
                elif c == ',' and depth == 0:
                    fields.append(expressions[start:i].strip())
                    start = i + 1
            fields.append(expressions[start:].strip())
            assert len(fields) == 4 and fields[2:] == ['0', '0'], fields
            mask, value = fields[:2]
            entries.append({'mnemonic': mnemonic, 'syntax': syntax.strip(),
                            'mask': evaluate(mask), 'value': evaluate(value),
                            'source_line': text[:text.index(line)].count('\n') + 1})
        assert entries
        tables[half] = entries
    return tables


def classify(word, half, tables):
    for row in tables[half]:
        if row['mnemonic'] == 'loi':
            continue  # LOI is selected by the OTHER word's I flag, never mask 0.
        if word & row['mask'] == row['value']:
            result = dict(row)
            mnemonic = row['mnemonic'].upper()
            if 'UBC,' in row['syntax']:
                mnemonic += 'xyzw'[word & 3]
            result['canonical'] = mnemonic
            return result
    return None


def signed(value, bits):
    value &= (1 << bits) - 1
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def decode_pair(lower, upper, byte_pc, tables):
    result = {'lower_word': f'0x{lower:08x}', 'upper_word': f'0x{upper:08x}',
              'byte_pc': byte_pc, 'flags': [f for bit, f in enumerate('T D M E I'.split(), 27) if upper >> bit & 1]}
    up = classify(upper, 'upper', tables)
    result['upper'] = up['canonical'] if up else None
    if up:
        result['upper_syntax'] = up['syntax']
        if 'DOTDEST' in up['syntax']:
            result['upper_components'] = ''.join(c for bit, c in zip((24, 23, 22, 21), 'xyzw') if upper >> bit & 1)
        if 'UACCDEST' in up['syntax']:
            result['upper_destination'] = 'ACC'
        elif 'VFDREG' in up['syntax']:
            result['upper_destination'] = f'VF{upper >> 6 & 31}'
        elif 'VFTREG' in up['syntax']:
            result['upper_destination'] = f'VF{upper >> 16 & 31}'
    if upper & 0x80000000:
        result.update(lower='LOI', literal_bits=f'0x{lower:08x}')
        return result
    lo = classify(lower, 'lower', tables)
    result['lower'] = lo['canonical'] if lo else None
    if not lo:
        return result
    syntax = lo['syntax']
    result['lower_syntax'] = syntax
    for token, name, shift in [('LITREG', 'it', 16), ('LISREG', 'is', 11), ('LIDREG', 'id', 6)]:
        if token in syntax:
            result[name] = lower >> shift & 15
    if 'LFSFFSREG' in syntax:
        result.update(fs=lower >> 11 & 31, fs_component='xyzw'[lower >> 21 & 3])
    if 'LFTFFTREG' in syntax:
        result.update(ft=lower >> 16 & 31, ft_component='xyzw'[lower >> 23 & 3])
    if 'LUIMM15' in syntax:
        result['imm15_unsigned'] = ((lower >> 21 & 15) << 11) | (lower & 2047)
    if 'LUIMM12' in syntax:
        result['imm12_unsigned'] = ((lower >> 21 & 1) << 11) | (lower & 2047)
    if 'LUIMM24' in syntax:
        result['imm24_unsigned'] = lower & 0xffffff
    if 'LIMM5' in syntax:
        result['imm5_signed'] = signed(lower >> 6, 5)
    if 'LIMM11' in syntax:
        result['imm11_signed'] = signed(lower, 11)
    if 'LPCREL11' in syntax:
        displacement = signed(lower, 11)
        result.update(displacement_pairs=displacement,
                      target_byte=(byte_pc + 8 + displacement * 8) & 0x3fff,
                      delay_byte=(byte_pc + 8) & 0x3fff)
        if lo['mnemonic'] in ('bal',):
            result['normal_link_index'] = (byte_pc + 16) // 8
    return result
