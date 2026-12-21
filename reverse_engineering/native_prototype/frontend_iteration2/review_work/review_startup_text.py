"""Read-only original TextBox replay for the new EULA integration."""
from pathlib import Path
import ast,hashlib,json,re,struct
HERE=Path(__file__).resolve().parent;M=HERE.parent
metrics=json.loads((M.parent/'frontend_runtime/assets/packed_assets.json').read_text())['font']['glyphs']
advance={x['codepoint']:x['advance'] for x in metrics}
# Reuse only the already source-reviewed independent layout functions. Do not
# import/execute the old script's top level or overwrite its sealed MCERR report.
old=ast.parse((HERE/'wrap_compare.py').read_text())
functions=ast.Module(body=[n for n in old.body if isinstance(n,ast.FunctionDef) and n.name in ('width','original','runtime')],type_ignores=[])
space={'advance':advance};exec(compile(functions,'source_reviewed_textbox_functions','exec'),space)
words={int(k):json.loads(v) for k,v in re.findall(r'case (\d+):return ("(?:[^"\\]|\\.)*");',(M/'native/startup_assets.cpp').read_text())}
notice=words[0x63a]+'\n\n'+words[0x63b]
expected=space['original'](notice,420);actual=space['runtime'](notice,420)
assert expected==actual
assert all('%' not in words[k] for k in (0x63a,0x63b))
assert space['original'](notice,420,len(expected))==space['runtime'](notice,420,len(expected))==expected
text=(M/'startup_assets/EULA.display.utf16le').read_bytes().decode('utf-16le').rstrip('\0')
spans=list(struct.iter_unpack('<II',(M/'startup_assets/eula_lines.bin').read_bytes()))
assert len(spans)==416
max_length=max_width=0
for offset,length in spans:
    line=text[offset:offset+length];display=line.split('\n',1)[0]
    assert len(display)<256 and all(ord(c)<128 and ord(c) in advance for c in display)
    original=space['original'](line,640,1)
    assert original==([display] if display or '\n' in line else []),(line,original)
    max_length=max(max_length,len(display));max_width=max(max_width,space['width'](display))
inputs=[M/'native/runtime.cpp',M/'native/startup_assets.cpp',M/'startup_assets/eula_lines.bin',M/'startup_assets/EULA.display.utf16le',HERE/'wrap_compare.py',HERE/'008c5770.mips.bin']
report={'status':'PASS','eula_spans':len(spans),'max_display_characters':max_length,'max_display_width':max_width,
        'notice_lines':expected,'notice_line_count':len(expected),'notice_window_rows':len(expected)+3,
        'notice_window_height':(len(expected)+3)*17+36,
        'original_title_substitution_inert_for_packaged_english':True,
        'inputs':{str(p.relative_to(M)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}}
(HERE/'startup_text_review.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
