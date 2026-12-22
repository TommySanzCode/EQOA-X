// SPDX-License-Identifier: AGPL-3.0-or-later
package main

import (
	"crypto/sha256"
	"database/sql"
	"encoding/json"
	"fmt"
	"strings"
)

// The starter offers all three lines at 20, but omits Secure and Bolster
// from the next two tiers. Its 49 dialogue advertises Iron and Steel Barrier
// without any eligibility tags, which makes both choices unreachable.
// This is a reconstruction from classspells, spelleffect and the Archivist
// lines. Preserve option indices and leave custom menus completely alone.
func xboxPaladin(tx *sql.Tx) error {
	var found int
	if err := tx.QueryRow(`SELECT count(*) FROM spellpattern s JOIN spelleffect USING(spellid)
      WHERE (s.abilitylvl,s.spellid,s.spellname) IN (
      (30,700343,'Secure'),(40,700450,'Bolster'),(49,901064,'Iron Barrier'),(49,901067,'Steel Barrier'),
      (49,700576,'Bulwark'),(49,700636,'Reinforce'))
      AND EXISTS(SELECT 1 FROM classspells c WHERE c.spellid=s.spellid AND c.class=2)`).Scan(&found); err != nil || found != 6 {
		return err
	}
	for _, tier := range []struct {
		quest                     int
		hash, ability, id, prompt string
	}{
		{100951, "ed0bf6f642c691bc325a2acf19167add7471c594e647bb5fcbfe38f7adb22639", "Secure", "700343",
			"Secure: gives a friend +400 armor at the cost of 200 of yours for 12 seconds."},
		{100956, "03d5a89f515368c7c360cd6f3c48fb5f6389950731b13d1153b9e86f87e0295a", "Bolster", "700450",
			"Bolster: gives a friend +500 armor at the cost of 250 of yours for 12 seconds."},
		{100961, "4e269b460b18b4261e79c851dc28235fd69a8ffeb17987948b02d0db87261dc6", "", "",
			"Bulwark: gives a friend +1000 armor at the cost of 500 of yours for 18 seconds. Reinforce: +600 for your friend at the cost of 300 of yours for 18 seconds."},
	} {
		var raw string
		err := tx.QueryRow(`SELECT choices FROM queststeps WHERE questid=? AND step=1 AND kind='talk' AND target='Sir Arik Lightfire'`, tier.quest).Scan(&raw)
		if err == sql.ErrNoRows {
			continue
		}
		if err != nil {
			return err
		}
		if fmt.Sprintf("%x", sha256.Sum256([]byte(raw))) != tier.hash {
			continue
		}
		var menu struct {
			Ask     string              `json:"ask"`
			Options []map[string]string `json:"options"`
		}
		if err = json.Unmarshal([]byte(raw), &menu); err != nil {
			return err
		}
		menu.Ask = strings.Replace(menu.Ask, "\nWhich", " "+tier.prompt+"\nWhich", 1)
		if tier.quest == 100961 {
			// Match the other two lines. A mixed path may claim the weaker variant.
			menu.Options[2]["for"] = "Gleaming Bastion, Secure, mixed"
			menu.Options[3]["for"] = "Marble Barrier"
		} else {
			for _, opt := range menu.Options[:2] {
				_, weapon, ok := strings.Cut(opt["answer"], " and ")
				if !ok {
					return fmt.Errorf("missing weapon on paladin reward %d", tier.quest)
				}
				menu.Options = append(menu.Options, map[string]string{"answer": tier.ability + " and " + weapon, "says": opt["says"],
					"items": opt["items"], "spells": tier.id, "path": "Secure"})
			}
		}
		encoded, err := json.Marshal(menu)
		if err != nil {
			return err
		}
		if _, err = tx.Exec("UPDATE queststeps SET choices=? WHERE questid=? AND step=1 AND choices=?", string(encoded), tier.quest, raw); err != nil {
			return err
		}
	}
	return nil
}
