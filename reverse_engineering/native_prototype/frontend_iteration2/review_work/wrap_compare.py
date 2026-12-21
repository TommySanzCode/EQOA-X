"""Read-only review of reachable MCERR text against original TextBox control flow."""
from pathlib import Path
import hashlib,json,re
HERE=Path(__file__).resolve().parent
M=HERE.parent; N=M.parent
metric_path=N/'frontend_runtime/assets/packed_assets.json'
metrics=json.loads(metric_path.read_text())['font']['glyphs']
advance={g['codepoint']:g['advance'] for g in metrics}
words_path=M/'native/memory_words.hpp'
words={int(k):json.loads(v) for k,v in re.findall(r'case (\d+): return ("(?:[^"\\]|\\.)*");',words_path.read_text())}
mcerr=(N.parent/'module_research/recovered_AUT/MCERR.REL').read_bytes()
assert mcerr[0x8858:0x885e]==b'%S %S\0'
def width(s):
    # These recovered English strings have no rich tags or control characters.
    assert all(ord(c) in advance for c in s)
    return sum(advance[ord(c)] for c in s)
def original(s,w,maximum=256):
    # Original +8c5770: prefix before current char, last-space absolute index,
    # old measured prefix width persists across both newline and wrap branches.
    out=[];at=0;start=0;space=0;changed=0;old_width=0
    while at<len(s):
        if s[at]=='\n':
            out.append(s[start:at]);at+=1;start=at;space=changed=0
            if len(out)>=maximum:break
        else:
            old=old_width;old_width=width(s[start:at])
            if old_width<w-8:
                if old!=old_width:changed=at
                if s[at]==' ':space=at
                at+=1
            else:
                end=changed if space==0 else space+1
                assert end>start, 'unsupported source nonprogress input'
                out.append(s[start:end]);start=at=end
                if len(out)>=maximum:break
                space=changed=0
    if at!=start:out.append(s[start:at])
    return out
def runtime(s,w,maximum=256):
    out=[];start=at=space=changed=0;previous=0
    while at<len(s) and len(out)<maximum:
        if s[at]=='\n':
            out.append(s[start:at]);at+=1;start=at;space=changed=0;previous=0;continue
        current=width(s[start:at])
        if current<w-8:
            if current!=previous:changed=at
            previous=current
            if s[at]==' ':space=at
            at+=1
        else:
            end=space+1 if space else changed
            if end<=start:end=at if at>start else at+1
            out.append(s[start:end]);start=at=end;space=changed=0;previous=0
    if at>start and len(out)<maximum:out.append(s[start:at])
    return out
records=[]
for name,ids,w in [('check',[951],460),('missing',[1611,1613],510),('replaced',[1612,1613],510)]:
    s=' '.join(words[i] for i in ids)
    expected=original(s,w);actual=runtime(s,w)
    assert expected==actual
    # Renderer repeats TextBox with CountLines() as its limit.
    assert original(s,w,len(expected))==runtime(s,w,len(expected))==expected
    records.append({'name':name,'word_ids':ids,'text_width':w,'lines':expected,
                    'line_widths':[width(x) for x in expected],'line_count':len(expected),
                    'window_height':len(expected)*17+36+(34 if name!='check' else 0)})
def pin(p):return {'path':str(p.relative_to(N)), 'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
report={'result':'PASS','scope':'All three reachable mode1 MCERR paragraphs; source-style and runtime-style wrapping use the same independently decoded ARIALUI advance metadata. No original execution.',
        'pins':[pin(metric_path),pin(words_path),pin(M/'native/runtime.cpp'),pin(HERE/'008c5770.mips.bin')],
        'records':records}
(HERE/'wrap_results.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(records,indent=2))
