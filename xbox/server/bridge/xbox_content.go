package main

import (
	"database/sql"
	"fmt"
	"log"
)

// Patch the affected records on an installed world before caches are populated.
// Player records never enter this migration. A revision is stamped inside the
// transaction so later edits by the operator (including re-hiding Bage) win.
type xboxPatch struct {
	revision string
	apply    func(*sql.Tx) error
}

func xboxRepairContent(db *sql.DB) error {
	tx, err := db.Begin()
	if err != nil {
		return err
	}
	defer tx.Rollback()
	var tables int
	if err = tx.QueryRow(`SELECT count(*) FROM sqlite_master WHERE type='table' AND name IN
        ('spellpattern','spelleffect','itempattern','itemeffect','classspells','spellascended','npcitem','npcs','npchidden','spellgates')`).Scan(&tables); err != nil {
		return err
	}
	if tables != 10 {
		return nil
	} // minimal developer fixture
	var known int
	if err = tx.QueryRow(`SELECT count(*) FROM spellpattern WHERE
        (spellid=900616 AND spellname='Eldrich Rune') OR
        (spellid=913212 AND spellname='Ascended Stormlord''s Touch') OR
        (spellid=900429 AND spellname='Dead Hills Port') OR
        (spellid=100180 AND spellname='Concentration')`).Scan(&known); err != nil {
		return err
	}
	if known < 3 {
		return nil
	} // not the community records
	if _, err = tx.Exec(`CREATE TABLE IF NOT EXISTS xbox_content_updates (
        revision TEXT PRIMARY KEY, installed TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)`); err != nil {
		return err
	}
	var installed []string
	for _, patch := range []xboxPatch{
		{"rewards-1", xboxRewards},
		{"uses-1", xboxUses},
		{"quest-actors-1", xboxQuestActors},
		{"scouts-1", xboxGreaterScouts},
		{"tiers-1", xboxMissingTiers},
		{"paladin-lines-1", xboxPaladin},
		{"dry-banks-1", xboxDryBanks},
		{"sign-labels-1", xboxSignLabels},
	} {
		r, err := tx.Exec("INSERT OR IGNORE INTO xbox_content_updates(revision) VALUES(?)", patch.revision)
		if err != nil {
			return err
		}
		num, err := r.RowsAffected()
		if err != nil {
			return err
		}
		if num == 0 {
			continue
		}
		if err := patch.apply(tx); err != nil {
			return fmt.Errorf("%s: %w", patch.revision, err)
		}
		installed = append(installed, patch.revision)
	}
	if err = tx.Commit(); err == nil && len(installed) > 0 {
		log.Printf("Xbox: installed community content repairs %v", installed)
	}
	return err
}

// The encounter in Debts and Favors still requests two henchmen by name.
// Recover its level 27 model from open-db-20261120 row 795, only as a
// template. Don't place a third guard or reuse today's bandit at row 3003.
func xboxQuestActors(tx *sql.Tx) error {
	_, err := tx.Exec(`
    INSERT INTO npcs(id,npc_name,zone,unk_a,unk_b,x_coord,y_coord,z_coord,facing,world,dt_kill,hp,hp_percent,modelid,size,
        unk_d,unk_f,unk_g,primary_weapon,secondary_weapon,shield,unk_h,torso,forearm,gloves,legs,feet,head,hair_color,
        hair_length,hair_style,face,robe_style,race,unk_j,npc_level,npc_type,npc_id,unk_k,unk_i,pd_icon,unk_m,unk_n,unk_o)
    SELECT 795,'bandit henchman',0,0,0,14809.9,54.1,14546.8,42,0,NULL,100,255,223572789,1.0,
        0,0,0,0,0,0,0,2,2,2,2,2,2,0,0,0,0,'255','0',0,27,128,0,0,'',0,0,0,0
    WHERE EXISTS(SELECT 1 FROM queststeps WHERE questid=101361 AND step=11 AND target='Cogwhisker'
        AND events LIKE '%bandit henchman%')
      AND NOT EXISTS(SELECT 1 FROM npcs WHERE id=795 OR lower(npc_name)='bandit henchman')
      AND NOT EXISTS(SELECT 1 FROM npchidden WHERE npc_row=795);
    INSERT OR IGNORE INTO npcspawnonly(name,note,source)
        SELECT 'bandit henchman','Debts and Favors, step 11','EQOA-X restoration of the 20261120 template'
        WHERE changes()=1;
    DELETE FROM npchidden WHERE npc_row=122885 AND "by"='dab''s sessions' AND "at"='2026-11-29T07:10:00Z'
        AND note='shard sync 2026-11-29 (owner, one way Live to Heirloom): a Live GM''s /delete, hidden here (rows kept)'
        AND EXISTS(SELECT 1 FROM queststeps WHERE questid=101214 AND step=3 AND target='Zombie #22'
            AND items='701261' AND kind='loot')
        AND EXISTS(SELECT 1 FROM npcs WHERE id=122885 AND world=1 AND npc_name='Zombie #22' AND npc_level=50)
        AND NOT EXISTS(SELECT 1 FROM npcs WHERE lower(npc_name)='zombie #22' AND id!=122885);
    `)
	return err
}

func xboxRewards(tx *sql.Tx) error {
	// The base record is absent in both starters. Its ID is documented by
	// spellascended, the hand-in and the original scroll. Use the base guide
	// values, never the increased damage and scaling of the Ascended variant.
	_, err := tx.Exec(`
    INSERT INTO spellpattern(spellid,abilitylvl,unk2,unk3,range,casttime,power,iconColor,icon,scope,recast,eqprequire,spellname,spelldesc)
    SELECT 701262,60,unk2,unk3,range,1,222,iconColor,icon,scope,1,eqprequire,'Stormlord''s Touch',
        'Arcane Offensive Proc. Grants an ally a chance to deal 336 damage plus 10% of their dexterity on attack for 5 minutes.'
    FROM spellpattern WHERE spellid=913212 AND spellname='Ascended Stormlord''s Touch'
        AND EXISTS(SELECT 1 FROM spellascended WHERE spellid=913212 AND base=701262)
        AND NOT EXISTS(SELECT 1 FROM spellpattern WHERE spellid=701262 OR spellname='Stormlord''s Touch')
        AND NOT EXISTS(SELECT 1 FROM spelleffect WHERE spellid=701262);
    INSERT INTO spelleffect(spellid,line,fxdict,source,effects)
    SELECT 701262,'Target, Decrease Hitpoints by 336 ; Increase 10% based on bearer''s DEX, 5min',0,
        'EQOA-X reconstruction, Jadiction Plane of Disease guide and spell 913212',''
    WHERE changes()=1;
    INSERT OR IGNORE INTO classspells(class,spellid,source)
    SELECT 12,701262,'EQOA-X Plane of Disease' WHERE changes()=1;

    INSERT INTO spellpattern(spellid,abilitylvl,unk2,unk3,range,casttime,power,iconColor,icon,scope,recast,eqprequire,spellname,spelldesc)
    SELECT 908034,1,0,0,16544,15,25,-1809115846,2072956978,0,5,-1,'Return to Monastery',
      'This spell will return you to the monastery west of Qeynos, where your journey began.'
    WHERE NOT EXISTS(SELECT 1 FROM spellpattern WHERE spellid=908034 OR spellname='Return to Monastery');
    INSERT OR IGNORE INTO spellgates(spell,kind,place,world,x,y,z,radius,note,source,facing)
    SELECT 'return to monastery','spot','the Monastery',0,5593.73,58.51,17626.63,0.0,
        'Monk start (defaultcharacter tclass 4 rows); spell 908034. Owner 2026-12-18','monk home spell 20261218',4.1563
    WHERE EXISTS(SELECT 1 FROM spellpattern WHERE spellid=908034 AND spellname='Return to Monastery');

    UPDATE itempattern SET itemicon=-607649328,
        itemdesc=CASE WHEN itemdesc='Shields the target from melee damage.' THEN 'Scribe this scroll to shield yourself from melee damage.' ELSE itemdesc END
        WHERE patternid=716244 AND itemname='Eldrich Rune' AND itemicon=414194432 AND equipslot=-1 AND classuse=4096
        AND EXISTS(SELECT 1 FROM spellpattern WHERE spellid=900616 AND spellname='Eldrich Rune');
    UPDATE itempattern SET itemname='Invisibility', itemdesc=replace(itemdesc,'Invisibilty','Invisibility')
        WHERE patternid=700003 AND itemname='Invisibilty' AND levelreq=8 AND classuse=8192 AND itemicon=-607649328
        AND EXISTS(SELECT 1 FROM spellpattern WHERE spellid=901419 AND spellname='Invisibility');
    UPDATE itempattern SET levelreq=60 WHERE levelreq=55 AND itemicon=-607649328 AND
        ((patternid=8792 AND itemname='Cure Mystical Plague' AND classuse=896) OR
         (patternid=700108 AND itemname='Predacious Instinct' AND classuse=2))
        AND EXISTS(SELECT 1 FROM spellpattern WHERE spellname=itemname AND abilitylvl=60);

    DELETE FROM npchidden WHERE npc_row=106186 AND "by"='forestwood' AND "at"='2026-11-29T15:26:35Z'
        AND note='Spiritmaster Bage (row 106186)' AND EXISTS(SELECT 1 FROM npcs WHERE id=106186
        AND npc_id=106186 AND npc_name='Spiritmaster Bage' AND world=0 AND npc_type=384);
    UPDATE npcs SET npc_id=id WHERE npc_id=0 AND npc_type=129 AND
        ((id=3210 AND npc_name='Bowyer Drake' AND world=0) OR
         (id=198081 AND npc_name='Toxxulia outpost merchant' AND world=2))
        AND EXISTS(SELECT 1 FROM npcitem WHERE npcid=npcs.id)
        AND NOT EXISTS(SELECT 1 FROM npcs other WHERE other.npc_id=npcs.id);
    `)
	return err
}
