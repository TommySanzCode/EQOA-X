"""Cross-reference gameplay entry points. Build after audit14.py. Offline."""
import collections,csv,json,re
from pathlib import Path
OUT=Path(__file__).resolve().parent/'reference14'
BASE=OUT.parents[2]
def read(n):
    with (OUT/(n+'.csv')).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def emit(n,header,rows):
    with (OUT/(n+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(header.split())
        for row in rows:w.writerow(row)
def lines(p):return (BASE/p).read_text(encoding='utf8',errors='replace').splitlines()
def short(p):return p.split('/')[-1].split('.')[0]
def joined(rows):return ' | '.join(dict.fromkeys(rows))
files=read('files')
byfile={r['File']:r for r in files}
ps='xbox/references/eqoa-decomp/'
rs='xbox/references/eqoa-rust-client-vanilla/crates/'
go='xbox/server/local/eqoa-server/'
app=rs+'eqoa/src/'
pc=ps+'modules/client/src/'
h='xbox/host/src/'
x='xbox/src/'
net=rs+'net/src/session.rs'
bridge=h+'bin/session.rs'
# This map scopes comparisons. It deliberately never declares behavioral equivalence.
groups={}
def group(title,touch,client='',windows='',extra=''):
    for root,names,prefix,suffix in [(app,client,'','.rs'),(pc,windows,'viwnd','.cpp'),(pc,extra,'','.cpp')]:
        for name in names.split():
            p=root+prefix+name+suffix
            assert p in byfile,p
            assert p not in groups,p
            assert touch in byfile,touch
            groups[p]=(title,touch)
group('Targeting and hit feedback',x+'combat_display.inc','rings damage numcolor numsize npctint','', 'viclientpart4fd28 vitargetword')
group('Swing timing and combat',h+'combat.rs','attackclock death','', 'viswing viweapontype')
group('HUD and effects',x+'field_hud.inc','hud hudlayout hudmenu hudpad influence infotext hideui groupmark','hudmenu influence','viinfotext')
group('Character, origin and appearance',x+'creation.inc','racebody raceopts racelabel raceemote classlabel charorder preview_actor dressview era','characterselect charcreateblank charcreateclass charcreatemisc charcreatename charcreaterace charcreatereview charcustfrontiers','vicharacter vinetcharacter')
group('Connect, worlds and loading',x+'connection.inc','servers serverworlds loading arrival discs discart saveicon','login serverselect disconnect initfrommc idle','vishardentry vishardinfo')
group('Auction',h+'market.rs','auction auctionwnd','auction auctionsearch','vibankcontrol')
group('Inventory and equipment',x+'pack_display.inc','bags bag_view_test compare inventory itemmenu itemquickbar gear quantity','itemmenu quantity','vinetitem viwearslot')
group('Merchant and vault',x+'counter.inc','merchant mercplay mercwnd bank bankplay','merchant mercmenu bank bankitem bankmenu bankmoney deposit moneymenu')
group('Recipe and repair',x+'workshop.inc','craft craftwnd blacksmith','recipe experiment blacksmith')
group('Fishing',x+'field.cpp','fishing fishplay','fishing','viclientpart3fc10')
group('Loot, rolls and assignment',x+'loot_display.inc','loot masterloot rollwnd','loot')
group('Trade',x+'trade.inc','trade','trade tradelist')
group('Guild and group',x+'party.inc','group guild wholist groupsearch playersearch searchwnd raidlist raidplay readywnd','guild wholist','viclientguild')
group('Contacts and mail',x+'contacts.inc','mail mailattach gram social','buddy ignorelist composegram graminbox readgram')
group('Account and support',x+'services.inc','acctplay acctsettings bugnote support cs crashfile','csinbox csrequest readcs reply response')
group('Chat, channels and links',x+'chat.inc','chat itemlink itemlink_test linkplay emoteview','chat privchat tell','vichattext')
group('Quick chat and macros',x+'field.cpp','quickchat macrogems macropage macroplay macros','menu4 menu4edit','vitextset')
group('Advancement and factions',x+'progress.inc','classmastery faction factiontrack trainer statplay statwnd','trainer classmastery classmasteryinspect classmasterypoints classmasteryrequire faction','viexperience')
group('Casting and gems',x+'book_display.inc','spells spellbook spellgems spelling autocast autoplay','spellbook')
group('Quests and travel',x+'navigation.inc','questlog questtrack mapsuggest tracker gotownd minimapcolor ride','goto questlog','vijournal')
group('Dialogs and inspection',x+'target_details.inc','npcw dialog mobwnd','inspect')
group('Options and preferences',x+'settings.inc','alarm options settings presets netstat','netstat optionlist options','vialarm')
group('Controls and camera',x+'pad.c','bindpage binds controls input padmap hidpad xinput camreach camstyle freecam mouse pointer touch clipboard')
group('Movement and world streaming',x+'walk_bridge.cpp','feet walker jump ground stream zones')
group('Start menu and widgets',x+'start_menu.inc','startmenu ui pages editbox listbox textlist scrollbar wndlist icon icon_art tips','startmenu mainmenu menu edit list message mbox minimenu','vimenudefs vifont vistringtable vitextlist')
group('Music and sound',x+'audio_bus.hpp','arenamusic audio bgm sound')
group('Effects and rendering',x+'effects.cpp','particles fx fxview footprints trails shadows aura cape hat hidelook petart petdye')
group('Environment',x+'sky.cpp','sky skyisles skyisles_gen flora water_surfaces darkzones fog weather weather_zones cinderpool seabody wisp rimemark sanddust lights decorlights decorfit surface')
group('Scene and graphics backend',x+'region.cpp','bc7 display frames gpustart gpulost lod scene texcache texpack')
group('Duel and live service rules',bridge,'duel duelplay duelwnd live liveplay livewords s2')
group('Field mode and session',x+'field.cpp','main play modules client_image','game','viclient viclientgrid viclientaccess viclienttext viclientutil vicreatureentity vientity vicommandsender')
group('Community panels',x+'field.cpp','dpsmeter record recordplay focus bestiary bestiaryplay buffwnd buffplay mercenarymenu mercenaryplay mercsets memoryboard memoryform toys dyepicker dyeplay')
group('Community staff tools',x+'services.inc','admin adminplay buffpc','buffpc','viadmin')
group('Platform, utilities and optional windows',x+'field.cpp','android androidmap fpsmeter logfile macos mem multibox nothrottle offline_hud_test openurl pc_window_test pcwindows resized_hud_test slotless stall update updatewnd viewer winplace')
group('Cinematics',x+'media.cpp','cutscene finale')
# Include setup, station and error screens even when a filename occurs
# in more than one executable. Keep each original path independently.
for path in byfile:
    if not path.startswith(ps+'modules/') or '/src/viwnd' not in path or not path.endswith('.cpp') or path in groups:continue
    module=path[len(ps+'modules/'):].split('/')[0]
    name=short(path)[5:]
    if module=='station':touch=x+('services.inc' if name in ('csrequest','csinbox','readcs') else 'field.cpp')
    elif module=='mcerr':touch=x+'disk.cpp'
    elif name=='options':touch=x+'settings.inc'
    elif name=='controller':touch=x+'pad.c'
    elif name in ('splash','presents'):touch='xbox/boot/intro.inc'
    elif name=='connect':touch=x+'servers.inc'
    else:touch=x+'lobby.cpp'
    groups[path]=('PS2 · '+module+' screens',touch)
ref=[r for r in files if r['Tree'] in ('World','Rust','PS2')]
def classify(p):
    if p in groups:return groups[p]
    if p==app+'tips.txt':return 'Start menu and widgets',x+'start_menu.inc'
    if p.startswith(app):
        folder=p[len(app):].split('/')[0]
        if folder in ('pregame','serverworlds'):return 'Front end',x+'lobby.cpp'
        if folder in ('map','questguide'):return 'Map and objectives',x+'navigation.inc'
        if folder in ('cutscene','finale'):return 'Cinematics',x+'media.cpp'
        if folder in ('viewer','web','patcher'):return 'Platform and tools',''
        return 'Other game client',''
    if p.startswith(rs):
        crate=p[len(rs):].split('/')[0]
        return 'Rust · '+crate,{'net':bridge,'vi':x+'walk_bridge.cpp','snd':x+'audio_bus.hpp','render':x+'region.cpp'}.get(crate,'')
    if p.startswith(ps):
        path=p[len(ps):].split('/')
        if path[0]=='modules':return 'PS2 · '+path[1],{'client':x+'field.cpp','station':x+'connection.inc','snddrv':x+'audio_bus.hpp','setup':x+'lobby.cpp'}.get(path[1],'')
        if path[0]=='src':return 'PS2 · engine',x+'walk_bridge.cpp'
        if path[0]=='vu':return 'PS2 · VU',x+'region.cpp'
        return 'PS2 · notes and tools',''
    if p.startswith(go):
        part=p[len(go):].split('/')
        return 'Go · '+('/'.join(part[:2]) if len(part)>2 else part[0] if len(part)==2 else 'project'),''
    return 'Rust · distribution and tools',''
for r in ref:
    title,touch=classify(r['File'])
    if title=='Other game client':print('unassigned',r['File'])
    if touch:assert touch in byfile,touch
print('Explicit modules',len(groups))

# Prefixes below are strictly path aliases, line numbers are resolved against this checkout.
roots={'U':ps+'modules/setup/src/','S':ps+'modules/station/src/','B':'xbox/boot/','C':pc,'R':app,'G':go+'internal/handlers/','E':go+'internal/entity/','N':rs+'net/src/','X':x,'H':h,'P':ps+'src/','D':'xbox/validation/'}
def site(spec):
    file,_,needle=spec.partition('@')
    key,name=file.split('/',1)
    p=roots[key]+name
    loc=lines(p)
    number=next((i for i,l in enumerate(loc,1) if needle in l),None)
    if number is None:raise ValueError(spec)
    return p+':'+str(number)
gaps=[]
refs=collections.defaultdict(list)
for line in (OUT.parent/'gaps14.txt').read_text(encoding='utf8').splitlines():
    if not line.strip() or line.startswith('#'):continue
    num,rank,kind,status,area,desc,origin,port,check=line.split('|')
    orig=list(map(site,origin.split(';')))
    our=list(map(site,port.split(';')))
    gaps.append((num,rank,kind,status,area,desc,joined(orig),joined(our),check))
    for n in orig:refs[n.rsplit(':',1)[0]].append(num)
assert len(set(r[0] for r in gaps))==len(gaps)
emit('gaps','ID Priority Baseline Finding Feature Difference Reference Port Next',gaps)
modules=[]
for f in ref:
    p=f['File']
    title,touch=classify(p)
    if p.startswith(app) and p.endswith('.rs'):kind='Rust client'
    elif p.startswith(ps+'modules/') and '/src/viwnd' in p and p.endswith('.cpp'):kind='PS2 window'
    elif p.startswith(pc) and p.endswith('.cpp'):kind='PS2 client'
    elif p.startswith(go+'internal/handlers/') and p.endswith('.go') and not p.endswith('_test.go'):kind='World handler'
    else:kind='Other'
    linked=joined(refs[p])
    modules.append([kind,title,p,linked,touch,f['Inclusion'],f['Functions'],f['Comment']])
modules.sort(key=lambda r:({'PS2 window':0,'Rust client':1,'PS2 client':2,'World handler':3,'Other':4}[r[0]],r[1],r[2]))
emit('components','Kind Area File Issues StartingPoint Inclusion Definitions Heading',modules)
host=[bridge]+[h+n+'.rs' for n in 'team services combat commerce market guild progress navigation climate gateway contacts barter social workshop'.split()]
hostsrc=[(p+':'+str(i),l.partition('//')[0]) for p in host for i,l in enumerate(lines(p),1)]
def sites(rx,src=hostsrc):
    pattern=re.compile(rx)
    return joined([loc for loc,l in src if pattern.search(l)])
special={
'Time':'Indirect · combat.rs:34 and climate.rs:33 consume Session.time_of_day.',
'Version':'No explicit listener action · net/session.rs:3669 emits the server version. Audit compatibility before treating as missing gameplay.',
'Expansion':'Indirect · net/session.rs:3680 retains the mask used in the workshop.',
'GearSet':'Missing live equipment set page and updates.',
'DpsMeter':'Community feature · no meter panel found.',
'FactionTrack':'Community feature · faction standings exist, tracked HUD value missing.',
'ChatLinks':'Text path exists. Link metadata has no listener branch.',
'ProfanityFilter':'No Xbox toggle or setting acknowledgement found.',
'PlayerP2C':'No forwarded self status field for icon 211.',
'TargetInfo':'Partial · title and face forwarded. The extra difficulty byte and guild are dropped.',
'Opcode':'Generic envelope · check each opcode and subcommand independently.'}
ev=read('events')
emit('event_review','Event Review Definition NamedReferences ReferenceNotes',
     [(e['Event'],special.get(e['Event'],'Named use · payload and display need comparison'),e['Definition'],e['NamedReferences'],e['ReferenceNotes']) for e in sorted(ev,key=lambda r:bool(r['NamedReferences']))])
# Distinguish an exact registration from a numerical coincidence in bridge code.
codes=read('opcodes')
named={c['Name']:c for c in codes}
calls=[];registered=collections.defaultdict(list);const={}
for f in files:
    p=f['File']
    if not p.startswith(go+'internal/handlers/') or p.endswith('_test.go') or not p.endswith('.go'):continue
    for i,l in enumerate(lines(p),1):
        line=l.split('//')[0]
        m=re.search(r'^\s*(?:const\s+)?(\w+)\s+(?:protocol\.GameOpcode\s+)?=\s*(?:protocol\.GameOpcode\()?0x([a-fA-F0-9]+)\b',line)
        if m:const[m[1]]='0x%04x'%int(m[2],16)
        m=re.search(r'\.Register\(\s*(?:protocol\.)?(\w+),\s*([^(, )]+)',line)
        if m:
            loc=p+':'+str(i)
            registered[m[1]].append(loc)
            calls.append([m[1],m[2],loc])
def literal(code):
    if not code:return ''
    return sites(r'(?i)\b0x0*'+format(int(code,16),'x')+r'\b')
actions=[]
for key,handler,loc in calls:
    if key=='op' and '/combat.go:' in loc:
        # This registration is in a loop over emoteActions.
        for i,line in enumerate(lines(loc.rsplit(':',1)[0]),1):
            m=re.match(r'\s*protocol\.(OpcodeEmote\w+):\s*entity\.(\w+)',line)
            if not m:continue
            k,act=m.groups()
            reg=loc+' | '+loc.rsplit(':',1)[0]+':'+str(i)
            registered[k].append(reg)
            code=named[k]['Code']
            actions.append((k,code,'HandleEmote · '+act,reg,literal(code)))
        continue
    code=named.get(key,{}).get('Code',const.get(key,''))
    actions.append((key,code,handler,loc,literal(code)))
emit('handlers','Argument Code Handler Registration ListenerLiteral',actions)
emit('wire','Name Code Definition Registration NumericCandidates Notes',[(r['Name'],r['Code'],r['Definition'],joined(registered[r['Name']]),r['NumericCandidates'],r['Notes']) for r in codes])
# Public method calls on the Session API, not just matching wire numbers.
api=[]
clientcalls=collections.defaultdict(list)
for row in ref:
    p=row['File']
    if not p.startswith(app) or not p.endswith('.rs'):continue
    for i,l in enumerate(lines(p),1):
        for name in re.findall(r'\.(\w+)\s*\(',l.partition('//')[0]):
            clientcalls[name].append(p+':'+str(i))
active=False
for i,l in enumerate(lines(net),1):
    if re.match(r'impl(?:<[^>]+>)? Session\b',l):active=True
    if l.startswith('}'):active=False
    if not active:continue
    m=re.match(r'    pub fn (\w+)',l)
    if not m:continue
    nm=m[1]
    found=sites(r'(?<!\w)'+nm+r'\s*\(')
    other=clientcalls[nm]
    api.append([nm,net+':'+str(i),found,len(other),joined(other[:10])])
emit('session_calls','Method Definition ListenerCalls ClientCount ExampleClientCalls',api)
print('Kinds',collections.Counter(r[0] for r in modules),'issues',collections.Counter(r[1] for r in gaps))
print('Registrations',len(actions),'API',len(api),'client-only names',[r[0] for r in api if not r[2] and r[3]])
print('unresolved',[(a,d) for a,b,c,d,e in actions if not b])
