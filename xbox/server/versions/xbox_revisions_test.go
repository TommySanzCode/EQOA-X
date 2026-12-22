// SPDX-License-Identifier: AGPL-3.0-or-later
package handlers

import (
	"net"
	"os"
	"reflect"
	"strings"
	"testing"

	"github.com/eqoa/server/internal/database"
	"github.com/eqoa/server/internal/entity"
)

func xboxReload(t *testing.T, f *questFixture) {
	t.Helper()
	if err := f.qe.Reload(); err != nil {
		t.Fatal(err)
	}
}

func xboxGive(t *testing.T, q *QuestEngine, sid uint32, id int) {
	t.Helper()
	if _, err := q.SetCharacterQuest(sid, id, QuestGive, 0); err != nil {
		t.Fatal(err)
	}
}

func TestXboxRevisionRestartAndRepeat(t *testing.T) {
	f := newQuestFixture(t)
	f.exec("UPDATE quests SET repeatable=1 WHERE questid=10010")
	xboxReload(t, f)
	xboxGive(t, f.qe, f.sid, 10010)
	if _, err := f.qe.SetCharacterQuest(f.sid, 10010, QuestSetStep, 2); err != nil {
		t.Fatal(err)
	}
	// A step was removed by an editor after this player left. Rebuild
	// from disk without publishing first to simulate interruption.
	f.qe.Stop()
	f.exec("DELETE FROM queststeps WHERE questid=10010 AND step=2")
	f.exec("UPDATE queststeps SET journal='New objectives.' WHERE questid=10010")
	again, err := NewQuestEngine(f.db, f.tw.w, f.tw.mgr, f.inv, nil)
	if err != nil {
		t.Fatal(err)
	}
	got := again.CharacterQuests(f.sid)
	if len(got) != 1 || got[0].Step != 2 || got[0].Steps != 2 || got[0].Revision != 2 || got[0].Journal != "Bring Kellina two cracked ant pincers." {
		t.Fatalf("pinned: %+v", got)
	}
	xboxGive(t, again, f.sid+1, 10010)
	newest := again.CharacterQuests(f.sid + 1)
	if len(newest) != 1 || newest[0].Revision != 3 || newest[0].Journal != "New objectives." {
		t.Fatalf("new player: %+v", newest)
	}
	if _, err := again.SetCharacterQuest(f.sid, 10010, QuestComplete, 0); err != nil {
		t.Fatal(err)
	}
	xboxGive(t, again, f.sid, 10010)
	if err := again.Reload(); err != nil {
		t.Fatal(err)
	}
	r := again.CharacterQuests(f.sid)[0]
	if r.Done != 1 || r.Revision != 3 || r.Journal != "New objectives." {
		t.Fatalf("repeat: %+v", r)
	}
}

func TestXboxRevisionChoiceDuringPublish(t *testing.T) {
	f := newQuestFixture(t)
	m := f.tw.add(1, &entity.NPC{ServerID: 701, Name: "Malsis", SpawnX: 25403.5, SpawnY: 54.1, SpawnZ: 15725.5})
	k := f.tw.add(2, &entity.NPC{ServerID: 702, Name: "Kellina", SpawnX: 25404, SpawnY: 54.1, SpawnZ: 15726})
	f.tw.talk(m)
	stale := boxID(f.msgs())
	f.exec("UPDATE quests SET offer='Changed offer' WHERE questid=10010")
	xboxReload(t, f)
	f.tw.pick(stale, 0)
	if step, _ := f.progress(10010); step != -1 {
		t.Fatal("answered an old offer against a replacement")
	}
	f.msgs()
	f.tw.talk(m)
	f.tw.pick(boxID(f.msgs()), 0)
	f.tw.talk(k)
	f.msgs()
	f.own(f.pincer, 2)
	f.tw.talk(k)
	turnin := boxID(f.msgs())
	if turnin == 0 {
		t.Fatal("missing hand-in question")
	}
	f.exec("UPDATE queststeps SET rewarditems=?, target='New name' WHERE questid=10010 AND step=2", f.bone)
	xboxReload(t, f)
	f.tw.pick(turnin, 0)
	f.tw.pick(turnin, 0)
	if f.held(f.aura) != 1 || f.held(f.bone) != 0 || f.held(f.pincer) != 0 {
		t.Fatal("wrong reward or repeat payout")
	}
	if s, d := f.progress(10010); s != 0 || d != 1 {
		t.Fatalf("turn-in %d/%d", s, d)
	}
	f.qe.Stop()
	again, err := NewQuestEngine(f.db, f.tw.w, f.tw.mgr, f.inv, nil)
	if err != nil {
		t.Fatal(err)
	}
	if !again.FinishedBy(f.sid)[10010] {
		t.Fatal("completion was lost")
	}
}

func TestXboxRevisionGroupedKills(t *testing.T) {
	f := newQuestFixture(t)
	rec := &database.CharacterRecord{CharName: "Companion", AccountID: 2}
	if err := database.NewSQLiteCharacterStore(f.db).Create(rec); err != nil {
		t.Fatal(err)
	}
	second := f.tw.mgr.CreateSession(&net.UDPAddr{IP: net.IPv4(10, 0, 0, 10), Port: 7010}, 10, 2, 3, 4, true)
	member := &entity.Player{ServerID: 1010, Name: rec.CharName, Level: 5, Class: 10, CharServerID: rec.ServerID}
	f.tw.w.Players[member.ServerID] = member
	second.SetECSEntity(member)
	second.SetCharacterInWorld(true)
	second.SetInventoryList(newInvList(nil))
	f.exec("INSERT INTO quests (questid,name,enabled,giver) VALUES (40,'Trail',1,'Malsis')")
	f.exec("INSERT INTO queststeps (questid,step,kind,target,count,journal) VALUES (40,1,'kill','ant',2,'Kill two ants.')")
	f.exec("INSERT INTO queststeps (questid,step,kind,target,journal) VALUES (40,2,'talk','Kellina','Return to Kellina.')")
	xboxReload(t, f)
	xboxGive(t, f.qe, f.sid, 40)
	f.exec("UPDATE queststeps SET target='beetle',count=1,journal='Kill a beetle.' WHERE questid=40 AND step=1")
	xboxReload(t, f)
	xboxGive(t, f.qe, rec.ServerID, 40)
	hit := func(name string) {
		f.qe.killed(entity.KillCredit{NPCName: name, NPCSpawn: 900, Players: []entity.KillPlayer{
			{Session: f.tw.s, ServerID: f.sid, Name: "Talker"}, {Session: second, ServerID: rec.ServerID, Name: rec.CharName}, {ServerID: rec.ServerID + 1, Name: "Helper"},
		}})
	}
	hit("ant")
	hit("beetle")
	a, b := f.qe.CharacterQuests(f.sid)[0], f.qe.CharacterQuests(rec.ServerID)[0]
	if a.Count != 1 || a.Step != 1 || a.Revision != 1 || b.Step != 2 || b.Revision != 2 {
		t.Fatalf("mixed kill credit %+v / %+v", a, b)
	}
	hit("ant")
	if s, _ := f.progress(40); s != 2 {
		t.Fatal("first quest stranded")
	}
	if len(f.qe.CharacterQuests(rec.ServerID+1)) != 0 {
		t.Error("helper gained a quest")
	}
}

func TestXboxRevisionResume(t *testing.T) {
	f := newQuestFixture(t)
	giver := f.tw.add(1, &entity.NPC{ServerID: 701, Name: "Malsis", SpawnX: 25403, SpawnY: 54.1, SpawnZ: 15726})
	keeper := f.tw.add(2, &entity.NPC{ServerID: 702, Name: "Kellina", SpawnX: 25404, SpawnY: 54.1, SpawnZ: 15726})
	f.exec("UPDATE queststeps SET rewardtunar=10 WHERE questid=10010 AND step=1")
	xboxReload(t, f)
	before := f.tw.p.Tunar
	f.take(giver)
	f.tw.talk(keeper)
	f.msgs()
	if step, _ := f.progress(10010); step != 2 || f.tw.p.Tunar != before+10 {
		t.Fatal("initial payment missing")
	}
	f.giveUp(10010)
	f.exec("UPDATE quests SET giver='Stranger', enabled=0 WHERE questid=10010")
	f.exec("DELETE FROM queststeps WHERE questid=10010 AND step=2")
	xboxReload(t, f)
	f.relog()
	f.take(giver)
	xboxReload(t, f)
	state := f.qe.CharacterQuests(f.sid)
	if len(state) != 1 || state[0].Revision != 2 || state[0].Step != 2 || f.tw.p.Tunar != before+10 {
		t.Fatalf("moved giver, lost checkpoint or repeated payment: %+v, balance %d", state, f.tw.p.Tunar)
	}
	f.own(f.pincer, 2)
	f.tw.talk(keeper)
	f.tw.pick(boxID(f.msgs()), 0)
	if step, done := f.progress(10010); step != 0 || done != 1 || f.held(f.aura) != 1 || f.tw.p.Tunar != before+10 {
		t.Fatalf("failed to finish old run: %d/%d, balance %d", step, done, f.tw.p.Tunar)
	}
}

func TestXboxRevisionLegacyRows(t *testing.T) {
	f := newQuestFixture(t)
	f.qe.Stop()
	// Remove the extension from this fixture to model an older save.
	f.exec("DROP TRIGGER xbox_quest_accepted; DROP TRIGGER xbox_quest_repeated; DROP TRIGGER xbox_quest_forgotten; DROP TRIGGER xbox_resume_forgotten; DROP TABLE xbox_quest_runs; DROP TABLE xbox_quest_heads; DROP TABLE xbox_quest_definitions;")
	f.exec("INSERT INTO charquests(serverid,questid,step,count,slot,picks) VALUES(?,10010,2,1,3,'1:2')", f.sid)
	q, err := NewQuestEngine(f.db, f.tw.w, f.tw.mgr, f.inv, nil)
	if err != nil {
		t.Fatal(err)
	}
	f.exec("UPDATE queststeps SET target='Someone else',journal='Wait.' WHERE questid=10010 AND step=2")
	if err = q.Reload(); err != nil {
		t.Fatal(err)
	}
	if got := q.CharacterQuests(f.sid)[0]; got.Step != 2 || got.Count != 1 || got.Revision != 1 || got.Journal != "Bring Kellina two cracked ant pincers." {
		t.Fatalf("migrating an old save: %+v", got)
	}
}

func TestXboxRevisionSeed(t *testing.T) {
	path := os.Getenv("EQOAX_DISPOSABLE_SEED")
	if path == "" {
		t.Skip("use check.py --seed with a prepared public database")
	}
	// Never open the supplied file for writes. Operate on a separate copy.
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	copyPath := t.TempDir() + "/fresh.db"
	if err = os.WriteFile(copyPath, data, 0600); err != nil {
		t.Fatal(err)
	}
	db, err := database.NewSQLite(copyPath)
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	q, err := NewQuestEngine(db, nil, nil, database.NewInventoryStore(db), database.NewSpellbookStore(db))
	if err != nil {
		t.Fatal(err)
	}
	if err = q.Reload(); err != nil {
		t.Fatal(err)
	}
	var count, highest int
	if err = db.QueryRow("SELECT count(*),max(revision) FROM xbox_quest_definitions").Scan(&count, &highest); err != nil {
		t.Fatal(err)
	}
	if count != len(q.cat.all) || count == 0 || highest != 1 {
		t.Fatalf("unstable snapshots for %d quests: %d definitions, max revision %d", len(q.cat.all), count, highest)
	}
	t.Logf("verified %d source quests", count)
	images, err := xboxFreeze(q.cat.all)
	if err != nil {
		t.Fatal(err)
	}
	for i, img := range images {
		r, err := xboxDecode(img.id, img.body, img.hash[:])
		if err != nil || !reflect.DeepEqual(q.cat.all[i], r) {
			t.Fatalf("incomplete definition %d: %v", img.id, err)
		}
	}
}

func TestXboxRevisionLoot(t *testing.T) {
	f := newQuestFixture(t)
	belt := f.pattern("belt", 20)
	lootQuest(f, belt, 0.7, 0.7, 0.1, 0.1, 0.1)
	xboxGive(t, f.qe, f.sid, 60)
	f.exec("UPDATE queststeps SET chance=1 WHERE questid=60 AND step=1")
	xboxReload(t, f)
	xboxGive(t, f.qe, f.sid+1, 60)
	roll := func() map[int]*questDrop {
		q := f.qe
		q.mu.Lock()
		defer q.mu.Unlock()
		return q.corpseDropsLocked(entity.KillCredit{NPCName: "Orc Pawn", NPCID: 99, Players: []entity.KillPlayer{
			{ServerID: f.sid}, {ServerID: f.sid + 1}, {ServerID: f.sid + 2},
		}}, []*questChar{q.charLocked(f.sid), q.charLocked(f.sid + 1), q.charLocked(f.sid + 2)})
	}
	got := roll()
	if d := got[belt]; d == nil || d.memberChance[f.sid] != 0.5 || d.memberChance[f.sid+1] != 1 || len(d.got) != 1 || !d.got[f.sid+1] {
		t.Fatalf("mixed drop chances %+v", d)
	}
	f.exec("UPDATE queststeps SET items=? WHERE questid=60 AND step=1", f.bone)
	xboxReload(t, f)
	xboxGive(t, f.qe, f.sid+2, 60)
	got = roll()
	if len(got) != 2 || got[belt] == nil || got[f.bone] == nil || len(got[belt].got) != 2 || got[belt].got[f.sid+2] || len(got[f.bone].got) != 1 || !got[f.bone].got[f.sid+2] {
		t.Fatalf("per-version items %+v", got)
	}
}

func TestXboxRevisionPathChoice(t *testing.T) {
	f := newPathRewardRig(t)
	f.exec("UPDATE quests SET source='EQOA-Data 30,40,49/group-2-good/L49-magician (tools/import_quests.py)' WHERE questid=?", qPathReward)
	f.exec("UPDATE quests SET source='EQOA-Data 30,40,49/group-6-evil/L49-magician (tools/import_quests.py)' WHERE questid=?", qPathUntagged)
	f.exec("INSERT INTO queststeps (questid,step,kind,target,journal) VALUES (?,2,'talk','Trainer','Find Trainer.')", qPathReward)
	xboxReload(t, f.questFixture)
	f.take(f.arik)
	f.tw.talk(f.arik)
	prompt := boxID(f.msgs())
	f.exec("UPDATE quests SET source='local' WHERE questid=?", qPathReward)
	f.exec("UPDATE queststeps SET choices='' WHERE questid=?", qPathReward)
	xboxReload(t, f.questFixture)
	f.tw.pick(prompt, 0)
	f.msgs()
	if step, _ := f.progress(qPathReward); step != 2 {
		t.Fatal("the original choice was lost")
	}
	f.giveUp(qPathReward)
	f.relog()
	f.take(f.tessa)
	if step, _ := f.progress(qPathUntagged); step != -1 {
		t.Fatal("a second path reward became available")
	}
	f.take(f.arik)
	var picks string
	if err := f.db.QueryRow("SELECT picks FROM charquests WHERE serverid=? AND questid=?", f.sid, qPathReward).Scan(&picks); err != nil || picks != "1:0" {
		t.Fatalf("path reward choice after resume: %q %v", picks, err)
	}
}

func TestXboxRevisionScroll(t *testing.T) {
	f := newAcctFixture(t, true, 0)
	spell := f.scroll("Arcanic Assault", 0, 1)
	f.spell("Arcanic Assault")
	q := f.loadScrollQuest(spell)
	if _, err := f.db.Exec("INSERT INTO charquests(serverid,questid,step) VALUES(?,42,1)", f.sid["Ash"]); err != nil {
		t.Fatal(err)
	}
	if _, err := f.db.Exec("UPDATE queststeps SET choices='' WHERE questid=42"); err != nil {
		t.Fatal(err)
	}
	if err := q.Reload(); err != nil {
		t.Fatal(err)
	}
	if item, err := q.items.GetItemPattern(spell); err != nil || item == nil || item.Trade != 1 {
		t.Fatalf("a personal spell from an older reward became tradable: %v %v", item, err)
	}
}

func TestXboxRevisionSnapshots(t *testing.T) {
	qu := &database.Quest{ID: 8, Events: []database.QuestEvent{{On: "accept", RowName: "Bram"}}, Steps: []database.QuestStep{{Step: 1, Quest: 8, ByClass: map[int]database.ClassReward{42: {Tunar: 3}}, Events: []database.QuestEvent{{Do: "trigger", RowName: "Fire"}}}}}
	stored, err := xboxFreeze([]*database.Quest{qu})
	if err != nil {
		t.Fatal(err)
	}
	got, err := xboxDecode(8, stored[0].body, stored[0].hash[:])
	if err != nil || !reflect.DeepEqual(qu, got) {
		t.Fatalf("copy: %v %+v", err, got)
	}
	stored[0].body[2] ^= 1
	if _, err := xboxDecode(8, stored[0].body, stored[0].hash[:]); err == nil {
		t.Fatal("corrupt definition was used")
	}
}

func TestXboxRevisionNPCAndRollback(t *testing.T) {
	f := newQuestFixture(t)
	xboxGive(t, f.qe, f.sid, 10010)
	f.exec("UPDATE queststeps SET target='New target' WHERE questid=10010")
	xboxReload(t, f)
	if err := f.qe.XboxNPCGuard(2000, "Kellina"); err == nil || !strings.Contains(err.Error(), "10010") {
		t.Fatalf("missing old dependency %v", err)
	}
	if err := f.qe.XboxNPCGuard(2000, "Unrelated"); err != nil {
		t.Fatal(err)
	}
	f.exec("UPDATE xbox_quest_definitions SET body='broken' WHERE questid=10010 AND revision=1")
	f.exec("UPDATE quests SET name='Third publish' WHERE questid=10010")
	if err := f.qe.Reload(); err == nil {
		t.Fatal("broken historical revision was accepted")
	}
	if got := f.qe.CharacterQuests(f.sid)[0]; got.Revision != 1 || got.Journal != "Go speak to Kellina." {
		t.Fatalf("catalog changed after failure %+v", got)
	}
	var n int
	if err := f.db.QueryRow("SELECT revision FROM xbox_quest_heads WHERE questid=10010").Scan(&n); err != nil || n != 2 {
		t.Fatalf("publication persisted on error %d %v", n, err)
	}
}
