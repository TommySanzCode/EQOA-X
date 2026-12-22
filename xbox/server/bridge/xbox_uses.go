// SPDX-License-Identifier: AGPL-3.0-or-later
package main

import "database/sql"

// Names are checked in addition to IDs. Existing effects and authored charges
// win. The 3 XP stones follow the Zaoran Plateau walkthrough. Other durations
// without an exact record follow comparable consumables on the community host.
func xboxUses(tx *sql.Tx) error {
	_, err := tx.Exec(`INSERT OR IGNORE INTO spellgates(spell,kind,place,world,x,y,z,radius,note,source,facing)
    SELECT 'grobb teleportation rune','spot','Grobb',world,x_coord-2,y_coord,z_coord,0.0,
      'Near the Grobb coach','EQOA-X inferred arrival',0
    FROM npcs WHERE npc_name='Coachman Zuggug' AND world=0 AND abs(x_coord-25223.0)<1 AND abs(z_coord-31175.3)<1
    AND NOT EXISTS (SELECT 1 FROM spellgates WHERE lower(place)='grobb') LIMIT 1`)
	if err != nil {
		return err
	}
	for _, row := range []struct {
		id                 int
		name, line, breaks string
		charges            int
		body               uint32
	}{
		{1095, "Stone of Enlightened Physique", "Self, Increase experience by 30%, 1hr", "", 5, 0},
		{1096, "Spitestone", "Self, Increase experience by 30%, 1hr", "", 5, 0},
		{701482, "Gem of Battle", "Self, Increase experience by 30%, 1hr", "", 5, 0},
		{1175, "The Luck", "Self, Increase experience by 100%, 48hr", "", 3, 0},
		{1166, "Grobb Teleportation Rune", "Self, Teleport to Grobb", "", 0, 0},
		{1179, "Good Fortune", "Self, Increase experience by 5%, 30min", "", 0, 0},
		{1242, "Mystical Potion of Stealth", "Self, Invis, Sow, 5min", "attack,damage", 0, 0},
		{701393, "Breath Potion", "Self, Enduring Breath, 10min", "", 0, 0},
		{1960, "Invisibility", "Self, Invis, 5min", "attack,damage", 0, 0},
		{1945, "Illusion: Rat", "", "", 0, 0x12098de0},
		{1946, "Illusion: Gelatinous Cube", "", "", 0, 0xd81e78e8},
		{1947, "Illusion: Marionette", "", "", 0, 0x2693a556},
		{1948, "Illusion: Brownie", "", "", 0, 0x4376eb52},
		{1949, "Illusion: Lord Nagafen", "", "", 0, 0x28e4ddc6},
		{1950, "Illusion: Owl", "", "", 0, 0x44dc9af0},
		{1951, "Illusion: Snowman", "", "", 0, 0x5541cfd7},
		{1952, "Illusion: Green Wisp", "", "", 0, 0x8143dc70},
		{1953, "Illusion: Sarathet", "", "", 0, 0x44048bf8},
		{1954, "Illusion: Pegasus", "", "", 0, 0x2f8721c0},
		{1955, "Illusion: Red Swarming Death", "", "", 0, 0x6e5e0e2a},
		{1956, "Illusion: Air Elementalkin", "", "", 0, 0xb6203820},
		{1957, "Illusion: Fairy", "", "", 0, 0x7a85646c},
		{1958, "Illusion: Xrag", "", "", 0, 0x084c062f},
		{1959, "Illusion: Sprite", "", "", 0, 0x7a85646c},
	} {
		if row.body != 0 {
			row.line = "Self, 10min"
		}
		if _, err := tx.Exec(`INSERT OR IGNORE INTO itemeffect(patternid,line,name,icon,breaks,source,body,charges)
            SELECT patternid,?,itemname,itemicon & 4294967295,?,'EQOA-X item use',?,?
            FROM itempattern WHERE patternid=? AND itemname=? AND equipslot=-1`,
			row.line, row.breaks, row.body, row.charges, row.id, row.name); err != nil {
			return err
		}
	}
	for _, food := range []struct {
		id    int
		name  string
		drink int
	}{
		{1013, "weak herbs", 1}, {1014, "weak roots", 0}, {1080, "bitter roots", 0},
		{700381, "Wailing Root", 0}, {701460, "scuzz toad stew", 0}, {716105, "Harvest Feast Platter", 0},
	} {
		if _, err := tx.Exec(`INSERT OR IGNORE INTO foodeffect(patternid,duration_s,ends_on_cast,ends_on_contact,source)
            SELECT patternid,120,?,1,'EQOA-X food' FROM itempattern WHERE patternid=? AND itemname=? AND equipslot=-1`,
			food.drink, food.id, food.name); err != nil {
			return err
		}
	}
	return nil
}
