"""Flag limitations in Ghidra text exports; emitted text is not proof of correctness."""
import argparse
import json
from pathlib import Path
import re


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('directory',type=Path)
    a=ap.parse_args()
    code=(a.directory/'decompiled.c').read_text(encoding='utf-8')
    blocks=re.split(r'(?=/\* ===== [0-9a-fA-F]+ )',code)[1:]
    rows=[]
    for b in blocks:
        m=re.match(r'/\* ===== ([0-9a-fA-F]+) (.*?) ===== \*/',b)
        if not m: raise ValueError('Unrecognized export marker')
        rows.append({'address':m[1], 'name':m[2], 'warning_comments':len(re.findall(r'WARNING:',b)),
                     'bad_instruction_halts':len(re.findall(r'\bhalt_baddata\s*\(',b)),
                     'unimplemented_halts':len(re.findall(r'\bhalt_unimplemented\s*\(',b)),
                     'unresolved_zero_calls':len(re.findall(r'\bfunc_0x00000000\s*\(',b))})
    stats={key:sum(bool(r[key]) for r in rows) for key in ('warning_comments','bad_instruction_halts','unimplemented_halts','unresolved_zero_calls')}
    report={'pseudocode_function_sections':len(rows), 'functions_with':stats,
            'interpretation':'Counts of emitted function sections and visible textual caveats only. Not verified function boundaries, source recovery, behavioral equivalence, or compilation success.',
            'flagged_functions':[r for r in rows if any(r[k] for k in stats)]}
    (a.directory/'quality_audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    keys=['address','name']+list(stats)
    (a.directory/'quality_audit.tsv').write_text('\t'.join(keys)+'\n'+'\n'.join('\t'.join(str(r[k]) for k in keys) for r in report['flagged_functions']),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='flagged_functions'},indent=2))


if __name__=='__main__': main()
