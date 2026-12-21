"""Reconcile exactly the open 14b findings. Preserve the previous evidence."""
from pathlib import Path
from collections import Counter
import csv,hashlib,json,struct
here=Path(__file__).resolve().parent
x=here.parent
out=here/'reference14c'
out.mkdir(exist_ok=True)
with (here/'reference14b/findings.csv').open(encoding='utf-8-sig',newline='') as fp:
    prior=[r for r in csv.DictReader(fp) if r['14b']=='Open']
# Status describes the change in this preview, never proof of a PS2 match.
notes="""T07|Partial|host/src/combat.rs|Console swings keep the prior due time after a weapon swap. A body without animation data suspends local swings. Test clock wrap passed. Confirm type 5 correspondence, form changes and stun with video.
T10|Partial|host/src/bin/session.rs|A cast carries the active selection revision. The listener forwards the selected target and accepts an early zero cooldown. Current timed self casts guard repeat input. Interrupted, resisted and resource timing still need a matched fight.
D01|Partial|src/fishing.inc|Start, power, release, water test, list, take and exit wired. The two sweeps use a 0.01 radius. Compare splash, cast cues, catch and full bags on hardware.
D04|Changed|src/roster_actions.inc|X selects delete. A advances. White plus a fresh X confirms the named roster entry. The host waits for the refreshed list. No actual character was deleted to test this.
D05|Changed|src/roster_actions.inc|Play or edit face, style, length and color. The private host logged three altered fields. Check orbit and a second login.
D06|Changed|src/pack_actions.inc|Arrange sends both keys. A private pair exercised a real reorder. Verify reverse order, full bags and persistence.
D07|Changed|host/src/commerce.rs|Separate count, confirm and fresh X. Worn items must be removed first. The private world rejected a stale request after Arrange. A successful destruction was intentionally not attempted.
D08|Changed|src/quick_bars.hpp|Four authoritative keys refresh after inventory updates. Types follow weapon-set availability. The two clients received belt records. Verify a saved potion after reconnect.
D10|Changed|host/src/market.rs|Start opens lot bidders. Host correlates ID and generation, sorts by displayed price and sends the highest 128 with the full count. Verify a populated lot.
D12|Partial|host/src/bin/session.rs|255 reply indices, exit reserved at 255. Punctuation and some Latin letters are folded for the Xbox font. Full localized glyphs and text beyond 2047 or 127 bytes remain unresolved.
D13|Partial|src/field_hud.inc|All eight effects can draw at native icon dimensions with the PS2 final-cell trim. Verify overlapping menus and remaining mode visibility.
D14|Open|src/walk_bridge.cpp|The camera fixture passed. It does not compare stairs, swimming or persistent collision recovery against the same PS2 route.
D15|Open|src/sound.cpp|No aligned source and hardware recording of cue boundaries or overlapping battle transitions in this pass.
D16|Open|src/progress.inc|Two new warriors entered Halas. Rewards across all classes, training limits and quest gates remain unverified.
D17|Open|src/creation.inc|Returning-character options changed. The full boot, login failure, controller and reconnect timing comparison remains open.
D18|Open|src/services.inc|Manual bug notes are separate from ticket status, expiry, inbox replies and support reconnect.
L01|Partial|host/src/bin/session.rs|Both private peers received 0x1B and a live auction offer. Group picker, pricing and duel controls consult the feature word. Check stripped-down hosts and menu gating.
L02|Partial|src/field_hud.inc|Set replies enable four named weapon sets and bare hands. Both peers received the records. Equip first, then save. Verify all five icons, persistence and badges.
L03|Partial|host/src/arena.rs|Real invitation, acceptance, two empty wagers and cancellation passed. A stale challenge was ignored. Opponent and pet gating passed the input fixture. Tunar is supported. Item wagering and arena compass remain open.
L04|Changed|src/reports.inc|Live group and player searches support class, race, level, registration and withdrawal. One empty search returned. Check a populated result, ordering and a tell.
L05|Changed|src/market.inc|Both sides check the per-item mode and quote. An empty world negotiated the mode. Verify a one-unit listing, partial fulfillment, refund and fee with disposable inventory.
W04|Open|src/workshop.inc|No new crafting, interrupted repair or bank settlement trace. Auction mode negotiation cannot verify those transactions.
W06|Limits checked|host/src/navigation.rs|The decoder accepted exact capacities and rejected one extra or a partial row. Existing limits remain eight records, eight goals and 144 pins. Overflow paging remains open.
W07|Limits checked|src/session.cpp|The decoder accepted 24 shard, 32 character and 256 skill rows and rejected oversized buffers. No paging beyond those host limits.
C01|Partial|src/reports.inc|A separate optional focus displays name and HP while the matching actor remains visible. No tracking through despawn or zone transfer.
C02|Open|src/life.inc|No automatic casting profiles. Keep optional rotations separate from the PS2 controls.
C03|Changed|host/src/reports.rs|Combat Record requested and received six rows on a clean character. Compare populated kill and duel rows.
C04|Partial|host/src/reports.rs|Opt-in combat meter lists damage, DPS and healing on refresh. A fresh profile showed the waiting row. Validate ranked totals, pet and mercenary rows.
C05|Changed|host/src/reports.rs|Bestiary request and page decoding added. The private character had no recorded encounters. Check a populated page turn.
C06|Changed|src/progress.inc|Y on a faction requests or clears a readout from a supporting host. Verify it through a standing change and rejoin.
C07|Partial|host/src/reports.rs|Optional timed player and pet list. No remove confirmation or duration picker yet.
C08|Partial|host/src/reports.rs|Refresh reads group and current enemy effects. Initial pages were empty. Verify durations and several members in combat.
C09|Open|host/src/contacts.rs|Chat link composition and selection remain separate from equipment inspection.
C10|Open|host/src/contacts.rs|No item or tunar claim flow. Needs duplicate-claim and full inventory recovery cases.
C11|Open|src/contacts.inc|No Board of Memories window or submission protocol yet.
C12|Open|src/team.inc|No mercenary hire or equipment management panel. Pet combat controls are separate.
C13|Open|src/roster_actions.inc|Character selection hair and face changes do not provide an in-world dye or grooming service.
C14|Changed|src/pack_actions.inc|Y in a worn item menu asks the host to show or hide supported slots. Check that another player sees the result.
C15|Open|src/settings.inc|Named account settings import and export remain unavailable.
C16|Partial|src/roster_actions.inc|Triggers reorder the current local character list. Order resets with a fresh list. Persistent per-shard order remains open.
C17|Open|src/roster_actions.inc|The ordinary appearance editor excludes custom races. Need server option descriptions and suitable meshes.
C18|Open|src/walk_bridge.cpp|No community jump protocol added to the original ground motion.
C19|Changed|src/presence.inc|An optional toggle requests eligible quest head marks. Draw yellow ! and ? beside visible labels. Verify distances and overlapping NPCs.
C20|Changed|src/navigation.inc|Only an explicitly offered GM session sees travel to the map cursor. The listener checks world and finite coordinates. No GM session tested.
C21|Open|src/walk_bridge.cpp|No host-driven instance camera sequence player.
C22|Open|src/pack_display.inc|The new item actions do not provide paired attribute differences or a sortable icon grid.
C23|Partial|host/src/reports.rs|Combat Statistics can request melee, ranged and defence ranges. The initial page was empty. Verify refreshed numbers against gear changes.
C24|Open|src/spells.cpp|Community number tags and extended spell visuals still lack a verified Xbox rendering path.
C25|Partial|src/reports.inc|Y opens a manual note editor on an offering server. No note was sent. Structured crash uploads and reply handling remain open.
C26|Open|host/src/reports.rs|The live LFG protocol is distinct. S2 directory dispatch still needs separate negotiation because message IDs overlap duels.
C29|Open|src/navigation.inc|Persistent multi-quest preferences and character-specific opt-outs remain open.
C30|Changed|src/presence.inc|Name labels append supplied player surnames separately from the canonical first name used by group and tell requests. Verify a populated offer."""
byid={}
for line in notes.splitlines():
    key,state,src,note=line.split('|')
    assert key not in byid,key
    assert (x/src).is_file(),src
    byid[key]=(state,src,note)
assert len(prior)==len(byid)==52 and set(byid)=={r['ID'] for r in prior}
counts=Counter(row[0] for row in byid.values())
with (out/'findings.csv').open('w',encoding='utf-8',newline='') as fp:
    w=csv.writer(fp)
    w.writerow(['ID','Priority','Baseline','Feature','14c','Source under xbox','What changed and remaining check','Reference','14b gap'])
    for r in prior:
        w.writerow([r['ID'],r['Priority'],r['Baseline'],r['Feature'],*byid[r['ID']],r['Reference'],r['Evidence or remaining gap']])
report=['# Build 14c review','', '[Hardware notes](../BUILD14C.md) · [52 findings](findings.csv) · [Previous 71-row ledger](../reference14b/STATUS.md)','',
    'This review carries forward every row marked Open in 14b. It does not reclassify the other 19 or certify a visual match. Changed means a new working path exists in code. Partial means known behavior is still missing. Limits checked means the decoder was exercised at the original Xbox cap. Open means the requested behavior or evidence is still missing.','',
    ' · '.join(f'**{v} {k}**' for k,v in counts.items()),'']
for baseline in ['Disc','Live','World','Community']:
    report+=['## '+baseline,'','| ID | Finding | Status | Evidence and next check |','|---|---|---|---|']
    for r in prior:
        if r['Baseline']!=baseline:continue
        k=r['ID'];state,path,note=byid[k]
        report.append(f"| {k} | [{r['Feature']}](../../{path}) | {state} | {note} |")
    report+=['']
(out/'STATUS.md').write_text('\n'.join(report),encoding='utf-8')
idx=(x/'dist/playtests/Build-05/EQOA/data/actors.idx').read_bytes()
n=struct.unpack_from('<I',idx,4)[0]
assert len(idx)==16+n*200 and idx[:4]==b'XA06'
models=[struct.unpack_from('<6If3i',idx,16+200*i) for i in range(n)]
sizes={hex(v[0]):v[5] for v in models if v[0] in (0x14bd6456,0x80f533d0)}
assert len(sizes)==2 and min(sizes.values())>0
print(counts,'models',n,'animated',sum(bool(v[5]) for v in models),'animation bytes',sizes)
