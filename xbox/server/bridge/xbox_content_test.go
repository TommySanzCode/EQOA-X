package main

import (
	"compress/gzip"
	"database/sql"
	"github.com/eqoa/server/internal/entity"
	"io"
	_ "modernc.org/sqlite"
	"os"
	"path/filepath"
	"testing"
	"time"
)

// Only operates on a fresh decompression in the test's private directory.
func TestXboxStarter(t *testing.T) {
	seed := os.Getenv("EQOAX_TEST_SEED")
	if seed == "" {
		t.Skip("set EQOAX_TEST_SEED to a compressed, unplayed community starter")
	}
	f, e := os.Open(seed)
	if e != nil {
		t.Fatal(e)
	}
	defer f.Close()
	z, e := gzip.NewReader(f)
	if e != nil {
		t.Fatal(e)
	}
	defer z.Close()
	dst := filepath.Join(t.TempDir(), "test.db")
	out, e := os.Create(dst)
	if e != nil {
		t.Fatal(e)
	}
	_, err := io.Copy(out, z)
	if e = out.Close(); e != nil || err != nil {
		t.Fatalf("unpack %v %v", err, e)
	}
	db, e := sql.Open("sqlite", dst)
	if e != nil {
		t.Fatal(e)
	}
	defer db.Close()
	db.SetMaxOpenConns(1)
	check := func(want int, q string, args ...any) {
		t.Helper()
		var got int
		if err := db.QueryRow(q, args...).Scan(&got); err != nil || want != got {
			t.Fatalf("%q %v got %d want %d, err %v", q, args, got, want, err)
		}
	}
	exec := func(q string) {
		t.Helper()
		if _, err := db.Exec(q); err != nil {
			t.Fatal(err)
		}
	}
	check(0, "SELECT count(*) FROM characters")
	check(0, "SELECT count(*) FROM accountinfo")
	check(0, "SELECT count(*) FROM spellpattern WHERE spellid=701262")
	check(0, "SELECT count(*) FROM spelleffect WHERE spellid=901780")
	exec(`CREATE TRIGGER simulate_failure BEFORE UPDATE OF npc_id ON npcs WHEN old.id=3210
        BEGIN SELECT RAISE(ABORT,'interrupted repair'); END`)
	if err := xboxRepairContent(db); err == nil {
		t.Fatal("missing rollback")
	}
	check(0, "SELECT count(*) FROM sqlite_master WHERE name='xbox_content_updates'")
	check(0, "SELECT count(*) FROM spellpattern WHERE spellid=701262")
	check(1, "SELECT count(*) FROM npchidden WHERE npc_row=106186")
	exec("DROP TRIGGER simulate_failure")
	if err := xboxRepairContent(db); err != nil {
		t.Fatal(err)
	}
	check(1, "SELECT count(*) FROM spellpattern WHERE spellid=701262 AND abilitylvl=60 AND power=222 AND casttime=1 AND recast=1")
	check(1, "SELECT count(*) FROM classspells WHERE class=12 AND spellid=701262")
	check(1, "SELECT count(*) FROM spelleffect WHERE spellid=913212 AND line like '%370%'")
	check(1, "SELECT count(*) FROM spellpattern WHERE spellid=908034")
	check(2, "SELECT count(*) FROM npcpets WHERE owner IN ('gertrude','tae ew hierophant') AND template_row=103059")
	check(1, "SELECT count(*) FROM npcpets WHERE owner='blasphemer' AND template_row=109132 AND level_offset=-3")
	check(1, "SELECT count(*) FROM npchidden WHERE npc_row=109126")
	check(0, "SELECT count(*) FROM npcspawnonly WHERE name='#102585'")
	check(1, "SELECT count(*) FROM spellgates WHERE spell='return to monastery' AND world=0 AND x=5593.73")
	check(0, "SELECT count(*) FROM npchidden WHERE npc_row=106186")
	check(0, "SELECT count(*) FROM npchidden WHERE npc_row=122885")
	check(1, "SELECT count(*) FROM npcspawnonly WHERE name='bandit henchman'")
	check(1, "SELECT count(*) FROM npcs WHERE id=795 AND npc_name='bandit henchman' AND npc_level=27")
	check(1, "SELECT count(*) FROM npcs WHERE id=3003 AND npc_name='bandit'")
	check(2, "SELECT count(*) FROM npcitem i JOIN npcs n ON n.npc_id=i.npcid WHERE n.id=3210")
	check(30, "SELECT count(*) FROM npcitem i JOIN npcs n ON n.npc_id=i.npcid WHERE n.id=198081")
	check(1, "SELECT count(*) FROM itempattern WHERE patternid=716244 AND itemicon=-607649328 AND itemcost=5000")
	check(1, "SELECT count(*) FROM itempattern WHERE patternid=700003 AND itemname='Invisibility'")
	check(2, "SELECT count(*) FROM itempattern WHERE patternid in (8792,700108) AND levelreq=60")
	var desc, line, body string
	if err := db.QueryRow("SELECT p.spelldesc,e.line,e.effects FROM spellpattern p JOIN spelleffect e USING(spellid) WHERE p.spellid=901780 AND e.fxdict=3266773242").Scan(&desc, &line, &body); err != nil {
		t.Fatal(err)
	}
	aid := entity.SpellDefFrom("First Aid 1", line, desc, body)
	if aid.Harmful || len(aid.Effects) != 1 || aid.Effects[0].Kind != entity.EffectHP || aid.Effects[0].Amount != 40 || aid.Effects[0].Self {
		t.Fatalf("invalid friendly heal: %+v", aid)
	}
	if err := db.QueryRow("SELECT spelldesc,line FROM spellpattern JOIN spelleffect USING(spellid) WHERE spellid=701262").Scan(&desc, &line); err != nil {
		t.Fatal(err)
	}
	d := entity.ParseSpell(line, desc)
	if d.Harmful || len(d.Unread) != 0 || d.Duration != 5*time.Minute || len(d.Effects) != 1 {
		t.Fatalf("bad proc: %+v", d)
	}
	fx := d.Effects[0]
	if fx.Kind != entity.EffectProc || fx.Amount != 336 || !fx.ScaleBearer || fx.Scale != entity.StatDex || fx.ScalePct != 10 {
		t.Fatalf("wrong scaling: %+v", fx)
	}
	if err := xboxRepairContent(db); err != nil {
		t.Fatal(err)
	}
	check(0, "SELECT count(*) FROM characters")
	check(0, "SELECT count(*) FROM accountinfo")
	check(3, "SELECT count(*) FROM queststeps WHERE questid IN (100951,100956,100961) AND step=1 AND json_array_length(choices,'$.options')=6")
	check(1, "SELECT count(*) FROM queststeps WHERE questid=100961 AND step=1 AND json_extract(choices,'$.options[3].for')='Marble Barrier'")
	check(5, "SELECT count(*) FROM signtext WHERE npcid BETWEEN 200030 AND 200034 AND kind='board' AND length(text)>0")
	check(2, "SELECT count(*) FROM signtext WHERE npcid IN (190979,163616) AND kind='quest' AND text!=''")
	check(3, "SELECT count(*) FROM signtext WHERE npcid IN (162502,137021,199966) AND kind='place' AND text!=''")
	check(4, "SELECT count(*) FROM npcs WHERE npc_id=id AND id IN (163843,163891,163879,163881)")
	check(49, "SELECT count(*) FROM npcitem WHERE npcid IN (163843,163891,163879,163881)")
	check(1, "SELECT count(*) FROM pragma_quick_check WHERE quick_check='ok'")
	// Optional disposable input for the separate handler integration tests.
	if os.Getenv("EQOAX_TEST_OUT") != "" {
		dir := os.Getenv("EQOAX_TEST_OUT")
		copyName := filepath.Join(dir, "repaired-"+filepath.Base(seed)+".db")
		if _, err := os.Stat(copyName); os.IsNotExist(err) {
			if _, err = db.Exec("VACUUM INTO ?", copyName); err != nil {
				t.Fatal(err)
			}
		}
	}
	exec(`INSERT INTO npchidden(npc_row,"by","at",note) VALUES(106186,'forestwood','2026-11-29T15:26:35Z','Spiritmaster Bage (row 106186)');
        DELETE FROM npcitem WHERE npcid=163843;
 UPDATE signtext SET text='Town update' WHERE npcid=200031;
	UPDATE itempattern SET itemicon=414194432 WHERE patternid=716244;
        UPDATE spelleffect SET line='operator effect' WHERE spellid=701262;
    DELETE FROM xbox_content_updates WHERE revision IN ('first-aid-1','pet-templates-1');
    UPDATE npcpets SET template_row=109126,level_offset=-4 WHERE owner='gertrude' AND pet='vigilant spirit';
    UPDATE spelleffect SET line='custom heal' WHERE spellid=901780`)
	if err := xboxRepairContent(db); err != nil {
		t.Fatal(err)
	}
	check(1, "SELECT count(*) FROM npchidden WHERE npc_row=106186")
	check(0, "SELECT count(*) FROM npcitem WHERE npcid=163843")
	check(12, "SELECT count(*) FROM npcitem WHERE npcid=163891")
	check(1, "SELECT count(*) FROM signtext WHERE npcid=200031 AND text='Town update'")
	check(1, "SELECT count(*) FROM itempattern WHERE patternid=716244 AND itemicon=414194432")
	check(1, "SELECT count(*) FROM spelleffect WHERE spellid=701262 AND line='operator effect'")
	check(1, "SELECT count(*) FROM spelleffect WHERE spellid=901780 AND line='custom heal'")
	check(1, "SELECT count(*) FROM npcpets WHERE owner='gertrude' AND template_row=109126 AND level_offset=-4")
}
