package main

import (
	"database/sql"
	"encoding/json"
	"strconv"
)

// Missing archetype rings: https://jadiction.com/en/eqoa/guides/misc/highbourne-for-the-ring
// Bristlebane: https://eqoa.forumotion.com/t157-acolyte-of-bristlebane
// These are local IDs, not recovered server IDs. Inherit appearance, coin
// value, material and unknown fields from the nearest item of that slot.
type xboxGift struct {
	id, like, classes                                                 int
	name                                                              string
	str, sta, agi, wis, dex, cha, intel, hp, power, regen, ac, arcane int
}

func xboxMissingTiers(tx *sql.Tx) error {
	for _, tier := range []struct {
		q, step int
		before  string
		gifts   []xboxGift
	}{
		{101237, 7, `{"0":{"items":"8177"},"2":{"items":"8177"},"3":{"items":"8177"}}`, []xboxGift{
			{id: 1002100, like: 8177, classes: 31744, name: "The Nexus", dex: 20, intel: 20, arcane: 20, hp: 110, power: 105},
			{id: 1002101, like: 8177, classes: 896, name: "The Soulstone", sta: 20, wis: 20, regen: 25, power: 100, ac: 60},
			{id: 1002102, like: 8177, classes: 114, name: "The Wildheart", agi: 20, dex: 20, hp: 25, power: 130, regen: 30},
		}},
		{101277, 3, `{"0":{"items":"7446"},"1":{"items":"7440"},"10":{"items":"7428"},"14":{"items":"7177"}}`, []xboxGift{
			{id: 1002103, like: 7177, classes: 1 << 9, name: "Leggings of the Trickster", wis: 15, power: 165, ac: 233},
			// The guide leaves the Enchanter and Necromancer AC unknown.
			{id: 1002104, like: 7177, classes: 1 << 12, name: "Pants of the Trickster", cha: 15, power: 165},
			{id: 1002105, like: 7177, classes: 1 << 11, name: "Leggings of Trickery", sta: 15, hp: 100, power: 65},
			{id: 1002106, like: 960024, classes: 1 << 2, name: "Gloves of Mischief", str: 15, hp: 165, ac: 177},
			{id: 1002107, like: 7446, classes: 1 << 3, name: "Boots of Trickery", str: 15, hp: 165, ac: 118},
			{id: 1002108, like: 960024, classes: 1 << 13, name: "Gloves of Trickery", dex: 15, power: 165, ac: 45},
			{id: 960024, classes: 1 << 6, name: "Trickster's Gloves"},
		}},
	} {
		var stock bool
		err := tx.QueryRow(`SELECT EXISTS(SELECT 1 FROM quests q JOIN queststeps s USING(questid)
            WHERE q.questid=? AND s.step=? AND s.byclass=? AND q.source LIKE 'EQOA-Data Misc/%')`,
			tier.q, tier.step, tier.before).Scan(&stock)
		if err != nil {
			return err
		}
		if !stock {
			continue
		}
		var branches map[int]map[string]string
		if err = json.Unmarshal([]byte(tier.before), &branches); err != nil {
			return err
		}
		for _, g := range tier.gifts {
			var ok bool
			if g.like != 0 {
				// Never overwrite, or silently bind an unrelated operator's item.
				result, err := tx.Exec(`INSERT OR IGNORE INTO itempattern(
patternid,itemcost,unk1,itemicon,unk2,equipslot,unk3,trade,rent,unk4,attacktype,weapondamage,unk5,levelreq,maxstack,maxhp,duration,classuse,raceuse,procanim,lore,unk6,craft,itemname,itemdesc,model,color,
str,sta,agi,wis,dex,cha,intelligence,HPMAX,POWMAX,PoT,HoT,AC,PR,DR,FR,CR,LR,AR,weaponproc,fish)
SELECT ?,itemcost,unk1,itemicon,unk2,equipslot,unk3,0,rent,unk4,0,0,unk5,levelreq,1,maxhp,
CASE WHEN equipslot=8 THEN 80 ELSE 65 END,?,raceuse,0,CASE WHEN equipslot=8 THEN 1 ELSE lore END,unk6,0,?,'',model,color,
?,?,?,?,?,?,?,?,?,?,0,?,0,0,0,0,0,?,0,0 FROM itempattern
WHERE patternid=? AND ((patternid=8177 AND itemname='The Stoneheart' AND equipslot=8 AND levelreq=60)
OR (patternid=7177 AND itemname='pants of mischief' AND equipslot=10 AND levelreq=51)
OR (patternid=960024 AND itemname='Trickster''s Gloves' AND equipslot=19 AND levelreq=51)
OR (patternid=7446 AND itemname='boots of mischief' AND equipslot=11 AND levelreq=51))`,
					g.id, g.classes, g.name, g.str, g.sta, g.agi, g.wis, g.dex, g.cha, g.intel, g.hp, g.power, g.regen, g.ac, g.arcane, g.like)
				if err != nil {
					return err
				}
				n, err := result.RowsAffected()
				if err != nil {
					return err
				}
				ok = n == 1
			} else {
				err = tx.QueryRow("SELECT EXISTS(SELECT 1 FROM itempattern WHERE patternid=? AND itemname=? AND classuse & ? <> 0 AND levelreq=51 AND equipslot=19)", g.id, g.name, g.classes).Scan(&ok)
				if err != nil {
					return err
				}
			}
			if ok {
				for class := 0; class < 15; class++ {
					if g.classes&(1<<class) != 0 && branches[class] == nil {
						branches[class] = map[string]string{"items": strconv.Itoa(g.id)}
					}
				}
			}
		}
		raw, err := json.Marshal(branches)
		if err != nil {
			return err
		}
		if _, err = tx.Exec("UPDATE queststeps SET byclass=? WHERE questid=? AND step=? AND byclass=?", string(raw), tier.q, tier.step, tier.before); err != nil {
			return err
		}
	}
	return nil
}
