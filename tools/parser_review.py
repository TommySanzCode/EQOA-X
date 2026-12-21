"""Check positional ESF children against the linked parser and actual extents."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.asset_formats import open_archive, require, spell_events, Object
from tools.pose_oracle import PoseEE, BASE, Word

# Exact disk versions encountered. Each format must agree with both the archive
# extent and the sequence of VIObjFile::Read overloads in the EE parser.
HEADERS = {
    0x2001:{0:'Iffffff',1:'Ifffffff'},0x2210:{0:'Iffffff'},
    0x2311:{0:'IIffffff'},0x2321:{0:'IIffffff'},0x2710:{0:'Iffffff',4:'Iffffffifiii'},
    0x2f01:{0:'Iffffff'},0x7010:{0:'Iiii',1:'Iiiii'},0xb101:{0:'i',1:'iff'},
    0xc010:{0:'i'},0xc101:{0:'i',1:'ii'},0xc210:{0:'i'},0xc310:{1:'Iffffff'}
}
READ = {0x8079e8:'i',0x807a80:'I',0x807c48:'f',0x807950:'H',0x807d78:'bytes'}
FIELDS = ('friction birth_rate birth_rate_var lifespan lifespan_var velocity velocity_var '
          'start_size start_size_var end_size end_size_var inherit_velocity delta_spawn').split()
VECTORS = 'inner_offset inner_hpr_var outer_offset outer_hpr_var nozzle_axis nozzle_hpr_var'.split()


def particle(data,version):
    """00858d08. Retain stored floats, including all 32 gradient colors."""
    require(version in (0,1) and len(data)>=24,'particle version or length')
    texture,blend,write,test,config,count = struct.unpack_from('<I5i',data)
    stride = 672+4*version
    require(count >= 0 and len(data)==24+stride+count*(32+stride),'motif extent')
    cursor,sets = 24,[]
    for j in range(count+1):
        row = {}
        if j:
            row['name_hex'] = data[cursor:cursor+32].hex()
            cursor += 32
        row.update(zip(FIELDS,struct.unpack_from('<13f',data,cursor)))
        colors = list(struct.iter_unpack('<4f',data[cursor+52:cursor+596]))
        row['start_color_var'],row['end_color_var'] = colors[:2]
        row['gradient'] = colors[2:]
        row['repeat'], = struct.unpack_from('<f',data,cursor+596)
        row.update(zip(VECTORS,struct.iter_unpack('<3f',data[cursor+600:cursor+672])))
        row['gravity'] = struct.unpack_from('<i',data,cursor+672)[0] if version else 0
        sets.append(row)
        cursor += stride
    return dict(texture=texture,blend=blend,z_write=write,z_test=test,texture_config=config,
                attributes=sets[0],motifs=sets[1:])


def font(header,widths,data):
    """ParseFontObj, only the glyph and palette boundaries."""
    _,count,height,kind,*extra = header
    require(0<count==len(widths) and height>0 and 0<=kind<=3,'font shape')
    pos,colors = 0,0
    if kind<2:
        require(len(data)>=4,'palette count')
        colors, = struct.unpack_from('<I',data)
        pos = 4+4*colors
    glyphs = []
    for width in widths:
        require(pos+6 <= len(data),'glyph header')
        code,stride = struct.unpack_from('<Hi',data,pos)
        pos += 6
        require(stride>=0 and pos+height*stride<=len(data),'glyph row bounds')
        glyphs.append((code,width,pos,stride))
        pos += height*stride
    require(pos==len(data),'glyph tail')
    return dict(count=count,height=height,kind=kind,colors=colors,extra=extra,
                first=glyphs[0],last=glyphs[-1])


class EndChild(Exception):
    pass


class Reader(PoseEE):
    """Trace only up to ReadEnd. File and particle setter services are external."""
    def __init__(self,code,addresses):
        super().__init__()
        self.words.clear()
        self.setters = {int(addr,16) for addr, in code.execute(
            "select address from searchable where target='Frontiers' and name like 'VIParticle%::Set%'")}
        for addr in sorted(addresses|{0x858d08}):
            size, = code.execute("select body_bytes from searchable where target='Frontiers' "
                                 "and address=?",(f'{addr:08x}',)).fetchone()
            for pc in range(addr,addr+size,4):
                self.words[pc] = Word.unpack_from(self.image,pc-BASE)[0]
        self.store(0x1024,0x2000)
        self.store(0x1018,0x3000)
        self.store(0x3000+0x4ba0,1)

    def service(self,pc,r,f):
        r[2] = 0
        site = f'{r[31]-8:08x}'
        if pc==0x8073a8:
            self.store(r[5],self.kind,2)
            self.store(r[6],self.version,2)
            self.begin = site
        elif pc==0x806650: r[2]=self.version
        elif pc==0x8076c8:
            self.end = site
            raise EndChild
        elif pc in READ:
            fmt = READ[pc]
            n = r[6] if fmt=='bytes' else struct.calcsize('<'+fmt)
            require(0<=n<=len(self.payload)-self.cursor,'overread at '+site)
            self.mem[r[5]:r[5]+n] = self.payload[self.cursor:self.cursor+n]
            self.log.append((site,fmt,n))
            self.cursor += n
        elif pc==0x876850: r[2]=0x9800
        elif pc not in self.setters: raise AssertionError(f'unexpected {pc:08x} at {site}')

    def trace(self,addr,kind,version,payload):
        self.kind,self.version,self.payload = kind,version,payload
        self.log,self.cursor,self.begin = [],0,None
        try:
            self.run(addr,0x1000,0x2000,0x9000)
        except EndChild:
            require(self.cursor==len(payload),f'trailing data {kind:04x}')
            if kind in HEADERS:
                require(''.join(x[1] for x in self.log)==HEADERS[kind][version],
                        f'typed overload mismatch {kind:04x} v{version} {self.log}')
            return dict(entry=f'{addr:08x}',begin=self.begin,end=self.end,
                        calls=len(self.log),bytes=self.cursor,
                        read_sites=list(dict.fromkeys(x[0] for x in self.log)))
        raise AssertionError('no child end')


def audit():
    def database(relative):
        return closing(sqlite3.connect((ROOT/relative).as_uri()+'?mode=ro',uri=True))
    with database('analysis/code.sqlite') as code, database('assets/frontiers.sqlite') as db:
        rows = list(db.execute("select kind,parent_kind,name,analysis_va from parser where basis='inferred parent'"))
        require(len(rows)==16,'parent list')
        vm = Reader(code,{x[3] for x in rows})
        lookup = {k:(parent,name,addr) for k,parent,name,addr in rows}
        tags = ','.join(str(k) for k in lookup)
        counts,layouts,fonts,examples = Counter(),Counter(),[],{}
        traces,overloads = {},{}
        for start in (0x856b30,0x859180,0x858b30):
            size, = code.execute("select body_bytes from searchable where target='Frontiers' and address=?",
                                 (f'{start:08x}',)).fetchone()
            calls = {}
            for pc in range(start,start+size,4):
                w = vm.words[pc]
                dst = (w&0x3ffffff)*4
                if w>>26==3 and dst in (*READ,0x8073a8,0x8076c8,0x858d08):
                    calls[f'{pc:08x}']=f'{dst:08x}'
            overloads[f'{start:08x}']=calls
        require('00858d08' in overloads['00858b30'].values(),'particle call')
        require([READ[int(c,16)] for c in overloads['00859180'].values()
                 if int(c,16) in READ] == list('iiIiiiiffffff'),'spell overloads')
        require([READ[int(c,16)] for c in overloads['00856b30'].values()
                 if int(c,16) in READ] == list('Iiiii')+['bytes','i','bytes','H','i','bytes'],'font overloads')
        for ident,path,size,digest in db.execute('select id,path,stored_size,stored_sha256 from archive'):
            query = f"""select o.pos,o.parent,o.kind,o.version,o.children,o.payload,o.end_pos,
                        p.kind,p.version,p.children,p.payload,p.end_pos from object o join object p
                        on p.id=o.id and p.pos=o.parent where o.id=? and o.kind in ({tags}) order by o.pos"""
            objects = list(db.execute(query,(ident,)))
            if not objects: continue
            with open_archive(ROOT/'extracted',dict(path=path,size=size,sha256=digest)) as (buf,_):
                for pos,parent,k,v,n,payload,end,pk,pv,pn,pp,pe in objects:
                    parent_kind,name,addr = lookup[k]
                    require(pk==parent_kind and n==0 and payload==pos+12 and
                            struct.unpack_from('<HHII',buf,pos)==(k,v,end-payload,0),'leaf shape')
                    raw = buf[payload:end]
                    counts[f'{k:04x} v{v}'] += 1
                    key = f'{k:04x} v{v}'
                    if k in HEADERS:
                        require(pos==parent+12 and v in HEADERS[k],'positional header')
                        header = struct.unpack('<'+HEADERS[k][v],raw)
                        if key not in traces:
                            trace = vm.trace(addr,k,v,raw)
                            # Mutate only the simulated tag. The first-child path
                            # must still consume identical reads and reach ReadEnd.
                            require(trace == vm.trace(addr,k^0x1234,v,raw),'tag dependency')
                            traces[key] = trace
                        if k==0x7010: font_header,font_pos,previous = header,parent,end
                    elif k==0x7020:
                        require(parent==font_pos and previous==pos and len(raw)==font_header[1],'width table')
                        widths,previous = raw,end
                    elif k==0x7030:
                        require(parent==font_pos and previous==pos and end==pe,'glyph position')
                        fonts.append(dict(path=path,**font(font_header,widths,raw)))
                    elif k==0xc020:
                        # Optional surface follows the 4-byte resource key.
                        at = parent+28
                        if pos!=at:
                            t,_,size,_ = struct.unpack_from('<HHII',buf,at)
                            require(t==0x1000 and pos==at+12+size,'particle surface position')
                        require(end==pe,'particle end')
                        item = particle(raw,v)
                        key += ' motifs '+str(len(item['motifs']))
                        layouts[key]+=1
                        if key not in traces:
                            traces[key]=vm.trace(0x858d08,k,v,raw)
                            examples[key]=dict(path=path,offset=pos,**item)
                    elif k==0xc220:
                        events = list(spell_events(buf,Object(parent,None,pk,pv,pn,pp,pe)))
                        layouts['spell_events']+=len(events)
        require(sum(counts.values()) == db.execute(f'select count(*) from object where kind in ({tags})').fetchone()[0],
                'missed positional records')
        return dict(total=sum(counts.values()),counts=dict(sorted(counts.items())),
                    parents={f'{k:04x}':dict(parent=f'{p:04x}',name=n,entry=f'{addr:08x}') for k,p,n,addr in rows},
                    fields=layouts,fonts=fonts,traces=traces,call_sites=overloads,examples=examples,
                    interpreted_pcs=len(vm.visited),steps=vm.steps)


if __name__=='__main__':
    report = audit()
    (ROOT/'analysis/parser_review.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf8')
    print(report['total'],report['fields'],report['fonts'],report['interpreted_pcs'])
