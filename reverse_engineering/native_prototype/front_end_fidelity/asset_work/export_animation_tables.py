"""Export code-derived SETUP frame rectangles and source behavior metadata."""
from pathlib import Path
import hashlib,json,struct
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
proof=json.loads((HERE/'initializer_word_proof.json').read_text())
assert proof['all_decompiled_literal_assignments_matched']
mem={s['destination_rel_offset']:s['value_u32'] for s in proof['matching_stores']}
raw=(ROOT/'module_research/recovered_AUT/SETUP.REL').read_bytes()
def words(off,count):return [mem[off+i*4] for i in range(count)]
def frame_table(off,count,rid,name):
    result=[]
    for i in range(count):
        x,y,w,h=words(off+i*16,4)
        assert 0<=x<x+w<=128 and 0<=y<y+h<=128
        result.append({'index':i,'source_rect_xywh':[x,y,w,h],
                       'source_uv_bounds':[x/128,y/128,(x+w)/128,(y+h)/128],
                       'same_size_destination':[w,h],'initializer_destination_rel_offset':off+i*16})
    return {'name':name,'resource_hex':rid,'texture_size':[128,128],'frames':result}
tables=[frame_table(0x933e8,8,'7203c226','atlas1_eight_frame_sequence'),
        frame_table(0x93480,3,'7203c226','atlas1_three_layer_burst'),
        frame_table(0x934b0,3,'951f2ec8','atlas3_crossfade_sequence'),
        frame_table(0x934e0,12,'a6ace519','atlas4_twelve_stored_frames')]
def cstr(off):return raw[off:raw.index(0,off)].decode('ascii')
globals_map={f'0x{o:05x}':struct.unpack_from('<I',raw,o)[0] for o in (0x7e160,0x7e164,0x7e168,0x7e16c,0x7e170,0x7e174,0x7e178)}
report={
 'scope':'Source-derived data and formulas for a future faithful renderer; no replacement screen or animation runtime supplied here.',
 'branch':{'dispatcher_rel_offset':0x4ca8,'predicate':'VIGetExpansionFlags() & 2 != 0','frontiers_function_rel_offset':0x53c0,
           'other_branch':'Bird_Animation.tga bird-flight behavior belongs to the clear-bit branch, not the Frontiers branch.'},
 'resource_slots':{'0x7e180':'7203c226','0x7e184':'83917877','0x7e188':'951f2ec8','0x7e18c':'a6ace519','0x7e190':'f0e0b4dd'},
 'tables':tables,
 'draw_order':[
   {'group':'atlas1_three_layer_burst','maximum_instances':8,'frame_countdown_initial':60,
    'positions':'When a free slot is triggered: x=(rand()/17)%51+184; y=(rand()/17)%43+265',
    'trigger':'After updating existing slots: (rand()/17)%30 < 3 selects the first free slot',
    'counter_order':'old=count; count=old-1 for each old!=0',
    'alpha_formulas_using_new_count_c':['c<30 ? (c<15 ? c/15 : 1-(c-15)/15) : 0',
                                     'unsigned(c-15)<30 ? (c<30 ? (c-15)/15 : 1-(c-30)/15) : 0',
                                     'unsigned(c-30)<30 ? (c<45 ? (c-30)/15 : 1-(c-45)/15) : 0'],
    'draw_only_alpha_positive':True,'blit_flags':4,'blend_mode':3},
   {'group':'atlas2_moving_ship_reflection_then_ship','resource_hex':'83917877','source_rect_xywh':[0,95,54,33],
    'initial_count':316,'counter_order':'candidate=count-1; if candidate<216 then restore old count on parity!=0, otherwise retain decrement',
    'x_formula':'direction==0 ? count+93 : 309-count',
    'reflection':{'y':289,'alpha_float_bits':'3e4ccccd','flags_direction0':6,'flags_direction1':7},
    'ship':{'y':269,'alpha_float_bits':'3f800000','flags_direction0':4,'flags_direction1':5},
    'on_count_zero':'toggle direction; count=(rand()/17)%600+516','blend_mode':3},
   {'group':'static_atlas1_overlay','resource_hex':'7203c226','position':[73,234],'source_rect_xywh':[0,0,77,99],'alpha':1,'blit_flags':0,'blend_mode':3,
    'draw_even_when_argument_zero':True},
   {'group':'static_atlas2_overlay','resource_hex':'83917877','position':[293,233],'source_rect_xywh':[56,41,72,87],'alpha':1,'blit_flags':0,'blend_mode':3,
    'draw_even_when_argument_zero':True},
   {'group':'atlas1_eight_frame_sequence','positions':[words(0x93468+i*8,2) for i in range(3)],
    'frame_selection':'(phase+3*instance)&7','phase_advance':'phase=(phase+1)&7 only when parity!=0','alpha':1,'blit_flags':4,'blend_mode':3},
   {'group':'floating_island','resource_hex':'f0e0b4dd','texture_size':[64,64],'destination_size':[64,64],
    'x_formula':'sin((float(phase%4000)/4000 + float(phase%4000)/4000)*float_pi)*17 + 451',
    'y_formula':'sin((float(phase%340)/340 + float(phase%340)/340)*float_pi)*8 + 110',
    'float_pi_bits':'40490fdb','phase_advance':'phase+=1 each call after optional draw','uvs':[[0,0],[1,0],[1,1],[0,1]],
    'primitive':'floating-point-coordinate triangle fan','color_rgba_float':[1,1,1,1],
    'material':{'fill_type':0,'modulate':1,'blend_mode':3,'z_write':0,'z_test':1,'dither':0}},
   {'group':'atlas3_crossfade_sequence','position':[171,100],'layer_frame_indices':[0,1,2,0],
    'alpha':'For phase in [0,120): each 30-call interval ramps next layer from0 to1; prior layers stay1, later layers0; draw positive layers in order',
    'phase_advance':'phase+=1; if phase==120 set phase=30','blit_flags':4,'blend_mode':3},
   {'group':'atlas4_twelve_stored_frames','positions':[words(0x935a0+i*8,2) for i in range(4)],
    'trigger':'When countdown==0: (rand()/17)%100<2 starts countdown22 and selects position=(rand()/17)%4',
    'frame_selection':'frame=(22-countdown)>>1 computed before decrement; decrement only when parity!=0',
    'reachable_frame_indices_from_positive_countdown_22':list(range(11)),
    'note':'Table has12 stored frames but this recovered loop reaches indices0..10. Do not invent use of frame11.',
    'alpha_float_bits':'3f333333','blit_flags':4,'blend_mode':3}
 ],
 'blit_flag_semantics':{'source':'SUPPORT VIRaster::Blit0x81d2c8','bit2':'1 disables material dithering; 0 enables it',
                         'low2bits':{'0':'normal','1':'horizontal mirror','2':'vertical mirror','3':'both mirrors'}},
 'per_call_parity':'Global at SETUP+0x7e170 toggles with xor1 at entry after all four atlas handles valid',
 'initial_stored_counters_u32':globals_map,
 'reset_function':{'rel_offset':0x4bf8,'ship_count':316,'ship_direction':0,'atlas4_countdown':0,'atlas4_position_index':0,'burst_slot_countdowns':'8 zeros',
                   'shared_random_consumption':'Always consumes one rand() value for shared clear-bit branch delay=(rand()&255)+150, even before Frontiers draws.',
                   'note':'Reset does not reset all phase globals; constructor/file initialization and reset are different operations. The shared clock read and bird fields are separate from the Frontiers state subset.'},
 'runtime_limits':['No frame-rate normalization inferred; many phases increment once per original call.',
                   'Random sequence/order, host sinf rounding, alpha blend mode3 and raster sampling require a matching renderer; stored RGBA alone is not full render equivalence.',
                   'Draw formulas include corrected integer destination semantics where Ghidra labels the stack slot float. Original raw stores confirm integer ship coordinates.',
                   'Original shader microcode/GS quantization and audio synchronization are not reproduced by this metadata.'],
 'proof_files':['initializer_word_proof.json','0053c0_words.txt','004bf8_words.txt','004048a0_animation_init.c','00405fc8_animation_init.c'],
 'source_function_sha256':{f'0x{off:x}':hashlib.sha256(raw[off:off+size]).hexdigest() for off,size in ((0x48a0,572),(0x4bf8,172),(0x4ca8,1812),(0x53c0,3080),(0x5fc8,1672))}}
(HERE/'frontiers_animation_tables.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'tables':[{'name':t['name'],'frames':len(t['frames'])} for t in tables],
                  'sequence_positions':report['draw_order'][4]['positions'],'burst_positions':report['draw_order'][-1]['positions'],
                  'initial_stored_counters':globals_map},indent=2))
