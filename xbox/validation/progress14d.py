"""Refresh the 14d ledger from the unchanged 14c review. Run from any directory."""
from pathlib import Path
from collections import Counter
import csv

here=Path(__file__).resolve().parent
x=here.parent
out=here/'reference14d'
out.mkdir(exist_ok=True)
with (here/'reference14c/findings.csv').open(encoding='utf-8-sig',newline='') as fp:
    prior=[r for r in csv.DictReader(fp) if r['14c'] in ('Partial','Open')]
assert Counter(r['14c'] for r in prior)=={'Open':20,'Partial':15}
notes="""T07|Changed|src/actors.cpp|The swing gate now uses an animated pose for this entity and body, including the hidden first-person pose. Compare real weapon changes, forms, stuns and missed frames to the PS2 clock.
T10|Partial|src/life.inc|Manual presses on shaded memorized skills go to the host with the active selection. Server power and recovery decide the result. Compare interrupt, resist and retarget timing in a matched fight.
D01|Changed|src/fishing.inc|The water hit starts the splash at the contact point with disc particle parameters and the shipped texture. Compare the cast, splash and full-bag catch on hardware.
D12|Partial|src/session.cpp|Long conversations now allow 8191 text bytes and 207 per choice on 14d, with 255 indices checked. Latin transliteration still loses some glyphs.
D13|Changed|src/field.cpp|The effect strip stays up through specific mail, friend, guild and party prompts. Verify all eight icons and overlaps on a television.
D14|Open|src/walk_bridge.cpp|Across six worlds, 8640 desktop frames of ordinary movement matched 14c byte for byte. A matched PS2 route for stairs, swimming and collision recovery is still missing.
D15|Partial|src/field.cpp|Battle music follows the first group member or the solo player as in LeaderByte263. Compare cue boundaries, fades and competing sounds with a second player.
D16|Partial|validation/transactions14d.py|A private warrior with one point could spend one but could not spend two. The balance persisted. Quest gates and class-specific rewards still need coverage.
D17|Partial|src/field.cpp|Disconnection clears repeats and held inputs. Reconnect prompts require release. Match boot, login failure and return timings on the console.
D18|Partial|host/src/services.rs|Inbox and category reads can be refreshed. An interrupted change prompts a status check before trying again. Only empty status was exercised. Test a pending ticket and expiry on a private host.
L01|Changed|host/src/market.rs|Auction gating now respects the explicit feature word even if a legacy bank flag exists. Tested feature bits and both private players received 0x1B. Check a host without auctions.
L02|Changed|host/src/commerce.rs|Inventory changes refresh weapon-set icon records. Both clients received 196-byte replies. Compare the five icons and badges after re-equipping and logging back in.
L03|Changed|src/duel.inc|Item stakes, both offers, tunar, a separate review and the arena compass are wired. Mixed clients tested an empty offer and cancellation only. Check real settlement with expendable test items.
W04|Partial|validation/transactions14d.py|A private bank went from 5000/0 to 4000/1000 to 4400/600 and stayed there after shutdown. Repair quotes are invalidated on stale input. No available recipes, interrupted smithing or craft result trace.
C01|Changed|src/reports.inc|Focus remembers the ID and name out of view. A mismatching identity or new world clears it. Check despawn and reuse in a busy zone.
C02|Changed|src/community.inc|Two three-skill profiles with target, level, range, cost and cooldown checks. Explicit opt-in each visit. Test changing targets, death and unplugging. No automatic healing chains.
C04|Changed|host/src/reports.rs|The active meter refreshes rankings, shares, damage, healing, power, damage taken, pets and mercenaries. Only empty results observed in the lab. Validate totals in a group.
C07|Partial|host/src/reports.rs|Timed stacks support confirmed removal with owner, icon, revision and label checks. A duration picker and live removal test remain.
C08|Changed|src/reports.inc|Party and target effect pages refresh while visible. Compare timers and multiple active debuffs on a populated host.
C09|Changed|host/src/community.rs|Send an inventory link and inspect recent chat links separately from regular gear inspection. Retains up to 32. Check a peer receiving a real linked item.
C10|Changed|src/contacts.inc|Compose and review tunar and one eligible stack, then confirm a claim without automatic retry. Eligibility tests passed. Check full inventory and repeated claims on a private mail server.
C11|Partial|host/src/community.rs|Board of Memories requests and reassembles listing pages. The world manages enrollment. No submission form.
C12|Partial|host/src/community.rs|Three mercenary slots and revision-checked options are available when offered. Full hiring and gear changes remain unverified.
C13|Partial|src/community.inc|Server palette, swatch, removal and cancellation use the current offer. A live 3D appearance preview is missing.
C15|Changed|src/community.inc|Named Xbox account presets require explicit application. A validated 16-byte settings record round-tripped on loopback. Volume uses ten steps.
C16|Changed|src/player_notes.inc|Character order now persists on this console by host, shard and account using stable roster IDs. Check a new character and deleted slot after reboot.
C17|Partial|host/src/community.rs|Paged race descriptions and appearance choices respect the server list. Custom body meshes and playable custom characters are missing.
C18|Changed|src/walk_bridge.cpp|Hold Back and click the left stick on hosts that offer jumping. Ground and liquid checks gate takeoff. Check landing and corrections with a second player. No frog variant.
C21|Changed|src/instance.inc|The host validates two to 24 camera marks. Playback interpolates or cuts and can be skipped. Check a real instance trigger and return to player control.
C22|Partial|host/src/community.rs|Comparison uses upstream slot rules on a copy of inventory. Paired weapons and stale inventory were tested. A sortable icon grid remains.
C23|Changed|src/reports.inc|Stat ranges poll while open and unsubscribe on close. Compare populated values before and after swapping equipment.
C24|Partial|src/combat_view.hpp|Tagged damage and healing for pets and mercenaries use community colors. The Xbox retains 24 spell slots. Check colors and longer effect sequences on hardware.
C25|Partial|host/src/community.rs|Manual bug and crash descriptions support a host reply. No automatic logs or structured crash dumps. Sending to a real service was excluded.
C26|Partial|host/src/reports.rs|S2 is a separate opt-in directory mode and is blocked with the duel bit active. Parser tested. No S2 host tested. The bundled world uses live LFG.
C29|Changed|src/player_notes.inc|Pin or unpin up to three quest objectives per character on this console. Check persistence across logout, completion and a character swap."""
byid={}
for row in notes.splitlines():
    k,state,src,note=row.split('|')
    assert k not in byid and state in ('Open','Partial','Changed')
    assert (x/src).is_file(), src
    byid[k]=(state,src,note)
assert len(byid)==len(prior)==35 and set(byid)=={r['ID'] for r in prior}
counts=Counter(v[0] for v in byid.values())
with (out/'findings.csv').open('w',encoding='utf-8',newline='') as fp:
    w=csv.writer(fp)
    w.writerow(['ID','Priority','Baseline','Feature','14d','Source under xbox','What changed and remaining check','Reference','14c','14c gap'])
    for r in prior:
        w.writerow([r['ID'],r['Priority'],r['Baseline'],r['Feature'],*byid[r['ID']],r['Reference'],r['14c'],r['What changed and remaining check']])
report=['# Build 14d review','', '[Hardware notes](../BUILD14D.md) · [35 findings](findings.csv) · [Previous 52 findings](../reference14c/STATUS.md) · [Original 71 findings](../reference14b/STATUS.md)','',
    'This review carries forward all 20 open and 15 partial rows from 14c. Changed means the specific feature has an implementation to try. Partial means only part is implemented or critical evidence is missing. Open means the central comparison remains outstanding. No label certifies a PS2 match. Earlier findings outside this set retain their previous status.','',
    ' · '.join(f'**{v} {k}**' for k,v in counts.items()),'']
for base in ['Disc','Live','World','Community']:
    report+=['## '+base,'','| ID | Finding | 14c | 14d | Evidence and next check |','|---|---|---|---|---|']
    for r in prior:
        if r['Baseline']!=base:continue
        k=r['ID']
        state,path,note=byid[k]
        report.append(f"| {k} | [{r['Feature']}](../../{path}) | {r['14c']} | {state} | {note} |")
    report+=['']
(out/'STATUS.md').write_text('\n'.join(report),encoding='utf-8')
print(counts)
