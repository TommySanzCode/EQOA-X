"""Assemble usable recovered SETUP source facts without running original code."""
from pathlib import Path
import csv, hashlib, json, re, struct
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[2]
code_path=HERE/'decompiled_callbacks/decompiled.c'
code=code_path.read_text(encoding='utf-8')
parts=re.split(r'(?=/\* ===== [0-9a-f]{8} )',code)
functions={int(re.search(r'/\* ===== ([0-9a-f]{8}) ',p)[1],16):p for p in parts if re.search(r'/\* ===== ([0-9a-f]{8}) ',p)}
index={int(r['address'],16):r for r in csv.DictReader((HERE/'decompiled_callbacks/functions.tsv').open(),delimiter='\t')}
raw_path=ROOT/'module_research/recovered_AUT/SETUP.REL';raw=raw_path.read_bytes()
words_path=HERE.parent/'asset_work/WORDS.original.txt'
words=words_path.read_text(encoding='utf-8-sig').splitlines()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
roles={0x400100:'setup exported main',0x400d38:'setup constructor',0x401000:'resource/core initialization',
 0x4014f0:'resource/core teardown',0x4015d0:'movie skip callback',0x401658:'setup frame and phase transitions',
 0x403868:'start looping splash music',0x403910:'stop splash music',0x406720:'pad edge dispatch and active root draw',
 0x4078f0:'connect constructor',0x4079f0:'connect initialize',0x407a88:'connect draw',0x408528:'connect key down',
 0x4087b8:'connect message',0x408b98:'connect network start',
 0x40f2d8:'options constructor',0x40f3d0:'options initialize',0x40f4c8:'options draw',0x40fa18:'options key down',
 0x40fca0:'options save',0x40fd98:'options message',0x410a78:'options common UI',0x410dc0:'options tab0 draw',
 0x4110d0:'options tab1 draw',0x411580:'options tab2 draw',
 0x4146a0:'splash constructor',0x414770:'splash initialize',0x4148b8:'splash draw',0x414e38:'splash key down',
 0x414fd0:'splash empty key up',0x414fd8:'splash messages/focus initialization',
 0x4151d0:'splash child close',0x4152d8:'Play memory-card/config gates',0x415590:'scan network configurations'}
selected=[]
for addr,role in roles.items():
    assert addr in functions,hex(addr)
    item={'analysis_address':hex(addr),'original_rel_offset':hex(addr-0x400000),'role':role,**index[addr]}
    ids=[]
    for m in re.finditer(r'VIStringTable::GetString(?:(?!;).)*?,\s*(0x[0-9a-f]+|[0-9]+)\s*,\s*\*\(int',functions[addr],re.S):
        ident=int(m[1],0);assert 1<=ident<=len(words)
        ids.append({'id':ident,'id_hex':hex(ident),'text':words[ident-1]})
    item['literal_word_references']=ids;selected.append(item)
(HERE/'frontend_focus.c').write_text('/* Selected original-analysis pseudocode; not buildable native source. */\n'+''.join(functions[a] for a in roles),encoding='utf-8')
def text_at(off):return raw[off:raw.index(0,off)].decode('ascii')
menu=[{'index':0,'word_id':0x316,'text':words[0x316-1],'textbox_x':-10,'textbox_width':166},
      {'index':1,'word_id':0x663,'text':words[0x663-1],'textbox_x':126,'textbox_width':166},
      {'index':2,'word_id':0x1a6,'text':words[0x1a6-1],'textbox_x':282,'textbox_width':166}]
assert [m['text'] for m in menu]==['Play','Network Setup','Options']
contract={'scope':'Recovered original SETUP title and frontend boundaries, not an authored menu or running port.',
 'input_pins':{'SETUP.REL':sha(raw_path),'SETUP.analysis.elf':sha(HERE/'SETUP.analysis.elf'),
               'decompiled_callbacks/decompiled.c':sha(code_path),'WORDS.original.txt':sha(words_path)},
 'functions':selected,
 'splash':{'constructor':'0x146a0','initialize':'0x14770','draw':'0x148b8','keydown':'0x14e38','keyup':'0x14fd0','on_message':'0x14fd8',
   'original_resolution':[640,448],
   'backgrounds':[{'resource_name':text_at(0x837b8),'position':[0,0],'opacity':1,'flags':0},
                  {'resource_name':text_at(0x837c8),'position':[320,0],'opacity':1,'flags':0}],
   'animation_call':{'offset':'0x4ca8','argument':1,'order':'after background pair, before menu text'},
   'menu_window':{'object_offset':'0x30','Init_pointA':[0,350],'Init_pointB':[304,360],'width':440,'line_count':1,'style':0,'Open_immediate':True},
   'items':menu,'textbox_y':0,'textbox_lines':1,'textbox_flags':9,
   'selected_rgba':[1,1,0,1],'unselected_rgba':[1,1,1,1],
   'selected_prefix':text_at(0x837d8),'selected_suffix':text_at(0x837e0),
   'selection_offset':'0x1b0','initial_selection':0,'selection_domain':[0,2],'wrap':False,
   'ready_offset':'0x2650','ready_initial':False,
   'navigation_events':{'0x11':'keyboard left','0x88':'pad left','0x12':'keyboard right','0x89':'pad right'},
   'confirm_events':['0x0d','0x86'],'ignored_start_event':'0x90','keyup_behavior':'empty',
   'selection_move_sound':11,
   'actions':[{'index':0,'sound_id':15,'behavior':'call source offset0x152d8; check memory card session and network configurations before connect child'},
              {'index':1,'sound_id':13,'behavior':'SetFocus(null,true); setup frame eventually returns2 after fade for external PS2 network configuration app'},
              {'index':2,'sound_id':15,'behavior':'make child+0x9b0 visible, SetFocus(child,true)'}]},
 'pad_dispatch':{'function_offset':'0x6720','float_count':20,'event_base':128,'order':'ascending component index; focus re-read for each event',
   'edge_condition':'previous_nonzero != current_nonzero','keydown':'new value nonzero','keyup':'new value zero',
   'held_repeat':False,'failed_read':'previous cached state preserved; no synthetic releases',
   'relevant_components':[{'index':4,'pad_offset':'0x14','event':'0x84','meaning':'Triangle'},
                          {'index':6,'pad_offset':'0x1c','event':'0x86','meaning':'Cross'},
                          {'index':8,'pad_offset':'0x24','event':'0x88','meaning':'D-pad left'},
                          {'index':9,'pad_offset':'0x28','event':'0x89','meaning':'D-pad right'},
                          {'index':16,'pad_offset':'0x44','event':'0x90','meaning':'Start'}]},
 'music':{'start_offset':'0x3868','resource':text_at(0x81f40),'set_repeat':1,'play_extra_arguments':[0,0],
          'playback_handle_offset':'0x218b8','stop_offset':'0x3910','stopped_handle':-1},
 'movie':{'startup_resolution':[640,448],'path':text_at(0x819c0),'skip_callback_offset':'0x15d0',
          'skip_events':['Escape','pad Start','pad Cross'],'then':'Shutdown; reload core/resources; phase3; focus splash; start looping splash_screen'},
 'unrecovered_or_adapter_dependencies':['PS2 memory-card/session state must have a truthful Xbox storage adapter.',
  'PS2 ezNetCnf/ezNetCtl and external network utility are not provided by original Xbox hardware.',
  'Actual online authentication, server state and game client are beyond this title extraction.',
  'MIPS pseudocode contains mis-typed floating point calling conventions; consult retained instruction listing.',
  'SUPPORT TextBox/rich-text/alpha and animation contracts are owned by independent parallel reviewers.']}
(HERE/'source_contract.json').write_text(json.dumps(contract,indent=2)+'\n')
print(json.dumps({'functions':len(selected),'menu':menu,'music':contract['music'],'movie':contract['movie']},indent=2))
