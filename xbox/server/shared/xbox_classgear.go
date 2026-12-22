// SPDX-License-Identifier: AGPL-3.0-or-later
package database

// Project wearable rewards from the class whose equipment Totemcaller can
// use. Leave authored branches alone. Never copy spells, scrolls, consumables,
// money, experience or class gates. This only operates on the loaded catalog.
func (s *QuestStore) xboxClassGear(catalog []Quest) error {
	var enabled int
	if err := s.db.QueryRow("SELECT count(*) FROM sqlite_master WHERE type='table' AND name IN ('classdefs','itempattern')").Scan(&enabled); err != nil {
		return err
	}
	if enabled != 2 {
		return nil
	}
	if err := s.db.QueryRow("SELECT count(*) FROM classdefs WHERE id=15 AND name='Totemcaller' AND wire_class=8").Scan(&enabled); err != nil {
		return err
	}
	if enabled == 0 {
		return nil
	}
	canWear := map[int]bool{}
	for i := range catalog {
		for j := range catalog[i].Steps {
			st := &catalog[i].Steps[j]
			if _, ok := st.ByClass[15]; ok || len(st.ByClass[8].Items) == 0 {
				continue
			}
			var rw ClassReward
			for _, item := range st.ByClass[8].Items {
				ok, known := canWear[item.PatternID]
				if !known {
					if err := s.db.QueryRow(`SELECT EXISTS(SELECT 1 FROM itempattern WHERE patternid=?
                        AND equipslot>=0 AND (classuse=0 OR (classuse & 256)<>0))`, item.PatternID).Scan(&ok); err != nil {
						return err
					}
					canWear[item.PatternID] = ok
				}
				if ok {
					rw.Items = append(rw.Items, item)
				}
			}
			if len(rw.Items) != 0 {
				st.ByClass[15] = rw
			}
		}
	}
	return nil
}
