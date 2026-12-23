"""Build the community world with an Xbox entry point, keeping upstream source untouched."""
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess

from prepare import SERVER_DIR, LOCAL, ROOT, go_env, windows_overlay
from versions import apply as version_quests

def xbox_session_keys(server, changes):
    """Different consoles can open distinct datagram sockets in one millisecond."""
    source = server/'internal/handlers/security.go'
    text = source.read_text(encoding='utf-8')
    def replace(old, new, count=1):
        nonlocal text
        if text.count(old) != count:
            raise ValueError(f'Unexpected session limiter layout in pinned source ({old!r})')
        text = text.replace(old, new)
    replace('map[uint32]*sessionRateState','map[session.SessionKey]*sessionRateState',2)
    replace('instanceID := sess.InstanceID()', 'key := sess.Key()')
    replace('instanceID → state','instance and endpoint → state')
    replace('sm.sessions[instanceID]', 'sm.sessions[key]',3)
    replace('GetViolations returns the violation count for a session.',
            'GetViolations reports all endpoints with this instance number for diagnostics.')
    replace('if state, ok := sm.sessions[key]; ok {\n\t\treturn state.violations\n\t}\n\treturn 0',
            '''total := 0
    for key, state := range sm.sessions {
        if key.InstanceID == instanceID { total += state.violations }
    }
    return total''')
    target = LOCAL/'xbox_session_keys.go'
    target.write_text(text, encoding='utf-8')
    changes[str(source)] = str(target)
    for test in (ROOT/'tests').glob('*_test.go'):
        changes[str(source.parent/test.name)] = str(test)

def overlay(server, windows):
    changes = {}
    if windows:
        changes.update(json.loads(windows_overlay(server).read_text(encoding='utf-8'))['Replace'])
    xbox_session_keys(server, changes)
    source = server/'cmd/gameserver/main.go'
    body = source.read_text(encoding='utf-8')
    def insert(needle, replacement):
        nonlocal body
        if body.count(needle) != 1:
            raise ValueError(f'Cannot locate Xbox insertion point {needle} in pinned source')
        body = body.replace(needle, replacement)
    insert('flag.Parse()', '''worldOnly := flag.Bool("world-only", false, "Run only the private world without the Xbox listener")
    backup := flag.Bool("backup", false, "Create a private archive of a stopped world and exit")
    restore := flag.String("restore", "", "Restore an offline backup into a fresh host and exit")
    flag.Parse()
    if xboxMaintenance(*backup,*restore) { return }
    xboxHome()
    if !*worldOnly { handlers.XboxSpellTextBytes = 1024 }''')
    insert('// What the restart kept, read now', '''worldLock := xboxPrepare(cfg)
    defer worldLock.Close()

    // What the restart kept, read now''')
    initialized = 'log.Printf("SQLite database initialized (%s)", cfg.Server.DBPath)'
    insert(initialized, initialized + '\n    if err := xboxRepairContent(db.DB); err != nil { log.Fatalf("Content repairs: %v",err) }')
    insert('Tattoos: cfg.World.Tattoos,', 'Tattoos: cfg.World.Tattoos, XboxMarkings: cfg.World.Tattoos,')
    insert("the barbarians' tattoo offered (world.tattoos)", "face tattoos offered to all ten original races (world.tattoos)")
    insert('if cfg.GM.Port != 0 {\n\t\tgm, err := gmweb.New(gmweb.Deps{', '''
    ownerToken := os.Getenv("EQOAX_OWNER_TOKEN")
    os.Unsetenv("EQOAX_OWNER_TOKEN")
    var localGM *gmweb.Server
    if ownerToken != "" && os.Getenv("EQOAX_MANAGED") == "1" {
        gm, err := gmweb.New(gmweb.Deps{''')
    insert('if err := gm.Start(); err != nil {\n\t\t\tlog.Fatalf("GM panel: %v", err)\n\t\t}\n\t\tdefer gm.Stop()', 'localGM = gm')
    insert('for sig := range sigChan {', '''xboxWatchOwner(sigChan)
    closeManager := func(){}
    if localGM != nil {
        var err error
        closeManager, err = localGM.XboxManager(ownerToken, sigChan)
        if err != nil { log.Fatalf("Cannot open local manager: %v", err) }
        defer closeManager()
    }
    if !*worldOnly {
        stop := xboxStart(sigChan)
        defer stop()
    }
    for sig := range sigChan {''')
    insert('log.Println("Shutdown signal received, stopping server...")',
           'closeManager()\n    log.Println("Shutdown signal received, stopping server...")')
    target = LOCAL/'xbox_gameserver.go'
    target.write_text(body, encoding='utf-8')
    changes[str(source)] = str(target)
    for path in (ROOT/'bridge').glob('*.go'):
        changes[str(source.parent/path.name)] = str(path)
    for path in (ROOT/'bridge/gmweb').glob('*.go'):
        changes[str(server/'internal/gmweb'/path.name)] = str(path)
    # A fight may have started while the database update was committing.
    source = server/'internal/entity/gmlive.go'
    body = source.read_text(encoding='utf-8')
    insert('\n\tif existing, ok := w.NPCs[fresh.ServerID]; ok {', '''
    if existing, ok := w.NPCs[fresh.ServerID]; ok {
        if !existing.Dead && (len(existing.Threats)>0 || existing.CurrentEnemy!=0) {
            return false, fmt.Errorf("NPC entered combat. Saved edit applies on restart")
        }''')
    insert('w.removeNPCLocked(npc)\n\tdelete(w.affected, id)', '''if !npc.Dead && (len(npc.Threats)>0 || npc.CurrentEnemy!=0){ return "",false }
    w.removeNPCLocked(npc)
    delete(w.affected, id)''')
    target = LOCAL/'xbox_gmlive.go'
    target.write_text(body,encoding='utf-8')
    changes[str(source)] = str(target)
    # The normal auction page has no per-lot price basis. Append a small
    # descriptor for the paired listener on this private world link only.
    source = server/'internal/handlers/auction.go'
    body = source.read_text(encoding='utf-8')
    # Xbox can post loose units while reading existing lots at their actual
    # listed price. Keep the three states under the upstream lock and expiry:
    # absent = disc, true = live, present false = Xbox mixed form.
    insert('a.form[sess] = true', 'a.form[sess] = binary.LittleEndian.Uint32(data[:4]) != 0x5842140d')
    insert('perItem := v.live || count > 1', '''a.formMu.Lock()
    _, v.live = a.form[sess]
    a.formMu.Unlock()
    perItem := v.live || count > 1''')
    insert('\n\t})\n}\n\n// lotColumn is', '''
        // Only the Xbox adapter requests this trailer. Preserve stock pages.
        if page >> 24 != 0x13 { return }
        // XB13. Only a disc-mode page is safe for whole-lot posting.
        w.WriteByte(88)
        w.WriteByte(66)
        w.WriteByte(13)
        if v.live { w.WriteByte(1) } else { w.WriteByte(0) }
        for i := range lots {
            var mode byte
            if lots[i].PerItem { mode |= 1 }
            if lots[i].State != database.AuctionOpen { mode |= 2 }
            if lots[i].Perpetual { mode |= 4 }
            w.WriteByte(mode)
        }
    })
}

// lotColumn is''')
    target = LOCAL/'xbox_auction.go'
    target.write_text(body,encoding='utf-8')
    changes[str(source)] = str(target)
    # The interaction path already supports quest signs. Permit the sign editor
    # to validate one without stripping the quest interaction on save.
    source = server/'internal/database/signtext.go'
    body = source.read_text(encoding='utf-8')
    insert('SignKindBoard, SignKindNews, SignKindGM}', 'SignKindBoard, SignKindNews, SignKindGM, SignKindQuest}')
    target = LOCAL/'xbox_signtext.go'
    target.write_text(body,encoding='utf-8')
    changes[str(source)] = str(target)
    # The community Harbingers portal structures carry one-percent melee.
    # Preserve their HP and authored attack multiplier without relaxing the
    # ordinary creature or GM limits for any other template.
    source = server/'internal/database/classtemplates.go'
    body = source.read_text(encoding='utf-8')
    insert('case t.MeleePct < 10 || t.MeleePct > MaxTemplateMeleePct:',
           '''case t.MeleePct > MaxTemplateMeleePct || t.MeleePct < 10 &&
        !(t.Name == "khal portal structure" && t.Class == 0 && t.HPPct == 261 &&
          t.MeleePct == 1 && t.TakenPct == 100 && len(t.Abilities) == 0):''')
    target = LOCAL/'xbox_classtemplates.go'
    target.write_text(body,encoding='utf-8')
    changes[str(source)] = str(target)
    # Snapshot group size inside the existing LFGSearch lock.
    source = server/'internal/entity/lfg.go'
    changes[str(source.parent/'xbox_visible_name.go')]=str(ROOT/'shared/visible_name.go')
    body = source.read_text(encoding='utf-8')
    # Match native class/race before the standard cap and sort. A zero
    # selector is Any. Leave unextended community queries unchanged.
    insert('type LFGQuery struct {','type LFGQuery struct {\n    XboxClass, XboxRace byte')
    insert('if !lfgBit(q.Classes, WireClass(p.Class))', '''if (q.XboxClass != 0 && p.Class+1 != int(q.XboxClass)) ||
            (q.XboxRace != 0 && p.Race+1 != int(q.XboxRace)) { continue }
        if !lfgBit(q.Classes, WireClass(p.Class))''')
    insert('type LFGRow struct {','type LFGRow struct {\n    XboxGroupSize byte')
    insert('rows = append(rows, LFGRow{Name: p.Name,','''size := 0
        if g := w.groups[p.GroupID]; p.GroupID != 0 && g != nil { size = min(254,len(g.Members)) }
        rows = append(rows, LFGRow{XboxGroupSize:byte(size), Name: p.Name,''')
    target = LOCAL/'xbox_registration.go'
    target.write_text(body,encoding='utf-8')
    changes[str(source)] = str(target)
    source = server/'internal/handlers/lfg.go'
    body = source.read_text(encoding='utf-8')
    insert('r.Register(protocol.OpcodeLFG, h.HandleLFG)','h.xboxDirectory(r)\n    r.Register(protocol.OpcodeLFG, h.HandleLFG)')
    target = LOCAL/'xbox_lfg.go'
    target.write_text(body,encoding='utf-8')
    changes[str(source)] = str(target)
    changes[str(source.parent/'xbox_directory.go')]=str(ROOT/'shared/directory.go')
    # Two distinct items share an icon. The ordinary vendor pair is also a
    # quest ingredient. Let either Use path roll it without spending it.
    source = server/'internal/handlers/equip.go'
    body = source.read_text(encoding='utf-8')
    insert('dice func(*session.Session, *entity.Player, time.Time)',
           'dice func(*session.Session, *entity.Player, time.Time)\n\tvendorDice func(*session.Session, *entity.Player, time.Time)')
    insert('if IsRollingDice(&row.Pattern) && h.dice != nil {', '''if row.EquipLoc < 0 && isVendorDice(&row.Pattern) && h.vendorDice != nil {
            h.vendorDice(sess, player, time.Now())
            return nil
        }
        if IsRollingDice(&row.Pattern) && h.dice != nil {''')
    target = LOCAL/'xbox_equip.go'
    target.write_text(body,encoding='utf-8')
    changes[str(source)] = str(target)
    changes[str(source.parent/'xbox_vendor_dice.go')]=str(ROOT/'shared/vendor_dice.go')
    source = server/'internal/handlers/registry.go'
    body = source.read_text(encoding='utf-8')
    insert('equipHandler.dice = chatHandler.RollTheDice',
           'equipHandler.dice = chatHandler.RollTheDice\n\tequipHandler.vendorDice = chatHandler.rollVendorDice')
    target = LOCAL/'xbox_registry.go'
    target.write_text(body,encoding='utf-8')
    changes[str(source)] = str(target)
    # Keep the community item's two-second per-player limit for both pairs.
    source = server/'internal/handlers/roll.go'
    body = source.read_text(encoding='utf-8')
    insert('h.diceMu.Lock()', '''if h.reserveDice(player, now) {
        h.rollIn(sess, player, rollLeast, rollMostPlain, diceRGB)
    }
}
func (h *ChatHandler) reserveDice(player *entity.Player, now time.Time) bool {
    h.diceMu.Lock()''')
    insert('h.diceMu.Unlock()\n\t\treturn\n', 'h.diceMu.Unlock()\n\t\treturn false\n')
    insert('h.diceMu.Unlock()\n\th.rollIn(sess, player, rollLeast, rollMostPlain, diceRGB)',
           'h.diceMu.Unlock()\n\treturn true')
    target = LOCAL/'xbox_roll.go'
    target.write_text(body,encoding='utf-8')
    changes[str(source)] = str(target)
    # SelectInfo v2 includes editable option rows on the original races too.
    # Return only the character's allowed keys, just as for community bodies.
    # The Xbox can restore the exact values before named looks arrive in-world.
    source = server/'internal/handlers/selectinfo.go'
    body = source.read_text(encoding='utf-8')
    insert('if extended && c.Race >= 10 && len(e.rows) > 0 {',
           'if extended && len(e.rows) > 0 {')
    target = LOCAL/'xbox_selectinfo.go'
    target.write_text(body,encoding='utf-8')
    changes[str(source)] = str(target)
    # Optional Xbox markings. Slot 7 in each original body's converted
    # animation header identifies its face material. Use server race order
    # (the last entry uses wardrobe row 10), then male and female.
    # Keep the Barbarian's separate disc woad and bare chest rules intact.
    # Only the Xbox host opts into the two new designs. A component using
    # the upstream rule alone retains its original Barbarian-only behavior.
    source = server/'internal/entity/creation.go'
    body = source.read_text(encoding='utf-8')
    insert('Tattoos bool', 'Tattoos bool\n\tXboxMarkings bool')
    target = LOCAL/'xbox_creation.go'
    target.write_text(body,encoding='utf-8')
    changes[str(source)] = str(target)
    source = server/'internal/entity/tattoos.go'
    body = source.read_text(encoding='utf-8')
    insert('if race != raceBarbarian || !Creation().Tattoos {', '''
    rules := Creation()
    if race != raceBarbarian && rules.Tattoos && rules.XboxMarkings && isGameRace(race) {
        face := [10][2]uint8{{2,7},{10,8},{5,13},{4,2},{4,2},{9,2},{9,6},{3,4},{10,9},{4,4}}
        b := gameSkins[race]
        return []OptionRow{{Key: tattooRowKey, Label: "Tattoo", Kind: KindColour,
            Parts: []OptionPart{whole(b[0].body,face[race][0]), whole(b[1].body,face[race][1])},
            Male: []OptionStep{
                {"Off", 0, 0},
                {"Twin Marks", Tattoo(1), 0},
                {"Chevron", Tattoo(2), 0},
            }, Answer: 3}}
    }
    if race != raceBarbarian || !Creation().Tattoos {''')
    target = LOCAL/'xbox_tattoos.go'
    target.write_text(body,encoding='utf-8')
    changes[str(source)] = str(target)
    # Community teleporter only. Two stock destinations intersect hostile
    # spawn radii in the paired database. See validation/landing13.py.
    source = server/'internal/handlers/teleporter.go'
    body = source.read_text(encoding='utf-8')
    insert('World: 0, X: 21644, Y: 6.47, Z: 21110',
           'World: 0, X: 21660.264, Y: 6.469, Z: 21093.736')
    insert('World: 5, X: 4750, Y: 147.62, Z: 7380',
           'World: 5, X: 4744.444, Y: 147.625, Z: 7371.686')
    target = LOCAL/'xbox_landings.go'
    target.write_text(body,encoding='utf-8')
    changes[str(source)] = str(target)
    # Halas seed outlier. Leave renamed, relocated or re-skinned community
    # spawns alone. This changes the in-memory record, never the database.
    source = server/'internal/database/npc.go'
    body = source.read_text(encoding='utf-8')
    insert('npcs = append(npcs, n)', '''if n.ID == 137047 && n.World == 0 && n.Zone == 0 && n.NPCName == "spiderling" &&
            n.XCoord == 12923.23 && n.YCoord == 81.9 && n.ZCoord == 4244.38 && uint32(n.ModelID) == 0x80f533d0 {
            n.ModelID = 0x14bd6456
        }
        npcs = append(npcs, n)''')
    target = LOCAL/'xbox_spawn.go'
    target.write_text(body,encoding='utf-8')
    changes[str(source)] = str(target)
    source = server/'internal/database/quests.go'
    body = Path(changes.get(str(source),source)).read_text(encoding='utf-8')
    insert('return out, urs.Err()', '''if err:=urs.Err();err!=nil{return nil,err}
    urs.Close()
    return out, s.xboxClassGear(out)''')
    target = LOCAL/'xbox_database_quests.go'
    target.write_text(body,encoding='utf-8')
    changes[str(source)]=str(target)
    changes[str(source.with_name('xbox_classgear.go'))]=str(ROOT/'shared/xbox_classgear.go')
    version_quests(server, LOCAL, changes)
    out = LOCAL/'host-overlay.json'
    out.write_text(json.dumps({'Replace':changes}), encoding='utf-8')
    return out

def tools(system=False,offline=False):
    if not system and os.name=='nt' and (LOCAL/'go/bin/go.exe').is_file():
        go, env = LOCAL/'go/bin/go.exe', go_env()
    else:
        go, env = shutil.which('go'), os.environ.copy()
        if not go: raise RuntimeError('Install Go for your platform first.')
        env.update(CGO_ENABLED='0', GOWORK='off', GOFLAGS='')
    if offline: env['GOPROXY']='off'
    return go, env

def build(system=False, offline=False):
    server = SERVER_DIR
    go, env = tools(system, offline)
    windows = os.name=='nt'
    patch = overlay(server, windows)
    output = LOCAL/('gameserver.exe' if windows else 'gameserver')
    subprocess.run([go, 'build','-overlay='+str(patch), '-mod=readonly','-buildvcs=false',
                    '-trimpath','-o',output,'./cmd/gameserver'], cwd=server, env=env, check=True)
    return output
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--system',action='store_true',help='use installed Go')
    parser.add_argument('--offline',action='store_true',help='use cached modules only')
    opts=parser.parse_args()
    print(build(opts.system,opts.offline))
