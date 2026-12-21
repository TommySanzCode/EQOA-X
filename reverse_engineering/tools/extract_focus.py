"""Extract selected address-tagged functions from the Ghidra pseudocode export."""
import argparse
import pathlib
import re


def main():
    p=argparse.ArgumentParser()
    p.add_argument('input',type=pathlib.Path)
    p.add_argument('output',type=pathlib.Path)
    p.add_argument('pattern',help='Regex matched against address and name in each section marker')
    a=p.parse_args()
    text=a.input.read_text(encoding='utf-8')
    sections=re.split(r'(?=/\* ===== [0-9a-fA-F]+ )',text)
    selected=[s for s in sections[1:] if re.search(a.pattern,s.splitlines()[0])]
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text('/* Selected Ghidra analysis pseudocode; not original or buildable source. */\n'+''.join(selected),encoding='utf-8')
    print('Selected functions:',len(selected))


if __name__=='__main__': main()
