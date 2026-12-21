from pathlib import Path
import shutil,json
HERE=Path(__file__).resolve().parent
FRT=HERE.parent/'frontend_iteration5'
shutil.copyfile(HERE/'play_gate.hpp',FRT/'native/play_gate.hpp')
word_path=HERE.parent/'front_end_fidelity/asset_work/WORDS.original.txt'
lines=word_path.read_text(encoding='utf-8-sig').splitlines()
ids=[0x2ff,0x30f,0x326,0x3d8,0x6ee,0x3b7,0x3c2,0x3c3,0x3bb,0x3ca,0x3c9,0x380,0x312,0x70b]
words={k:lines[k-1]for k in ids}
assert words[0x3bb].startswith('%S ') and words[0x3bb].count('%')==1
(FRT/'native/play_words.hpp').write_text('// Original disc dictionary, English. See frontend_next_research/words_evidence.json.\n#pragma once\nnamespace eqoa_frontend {namespace play {inline const char* original_word(unsigned id){switch(id){\n'+''.join('case '+hex(k)+':return '+json.dumps(v)+';\n'for k,v in words.items())+'default:return "";}}}}\n')
print(json.dumps(words,indent=2))
