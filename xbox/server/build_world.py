"""Build the community world with an Xbox entry point, keeping upstream source untouched."""
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess

from prepare import LOCAL, ROOT, go_env, windows_overlay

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
    xboxHome()''')
    insert('// What the restart kept, read now', '''worldLock := xboxPrepare(cfg)
    defer worldLock.Close()

    // What the restart kept, read now''')
    insert('for sig := range sigChan {', '''if !*worldOnly {
        stop := xboxStart(sigChan)
        defer stop()
    }
    for sig := range sigChan {''')
    target = LOCAL/'xbox_gameserver.go'
    target.write_text(body, encoding='utf-8')
    changes[str(source)] = str(target)
    for path in (ROOT/'bridge').glob('*.go'):
        changes[str(source.parent/path.name)] = str(path)
    # The normal auction page has no per-lot price basis. Append a small
    # descriptor for the paired listener on this private world link only.
    source = server/'internal/handlers/auction.go'
    body = source.read_text(encoding='utf-8')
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
    # Snapshot group size inside the existing LFGSearch lock.
    source = server/'internal/entity/lfg.go'
    body = source.read_text(encoding='utf-8')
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
    server = LOCAL/'eqoa-server'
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
