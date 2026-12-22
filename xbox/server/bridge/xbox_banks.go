// SPDX-License-Identifier: AGPL-3.0-or-later
package main

import "database/sql"

// Five starter griffawns with an explicit land-only rule already have
// their bodies under water before their first movement tick. The locations
// below pass stand, leg and shore checks against the baked original ground.
// Do not move a player, an edited spawn, or an operator's patrol.
func xboxDryBanks(tx *sql.Tx) error {
	for _, r := range []struct {
		id               int
		x, z, dx, dy, dz float64
	}{
		{142940, 20335.185, 30093.33, 20331.0879, 49.9877, 30072.7344},
		{142941, 20339.82, 30108.527, 20339.8203, 49.9540, 30071.0273},
		{142942, 20329.191, 30123.833, 20303.9121, 50.1147, 30086.0},
		{146154, 19878.473, 30323.443, 19901.3379, 49.7904, 30308.1660},
		{157195, 19520.834, 30505.628, 19534.9766, 49.7879, 30519.7715},
	} {
		if _, err := tx.Exec(`UPDATE npcs SET x_coord=?,y_coord=?,z_coord=?
            WHERE id=? AND npc_name='griffawn' AND world=0 AND modelid=1599632433
              AND x_coord=? AND z_coord=? AND y_coord=48.844
              AND NOT EXISTS(SELECT 1 FROM npcpaths WHERE npcid=npcs.id)
              AND NOT EXISTS(SELECT 1 FROM npcwander WHERE npcid=npcs.id)
              AND EXISTS(SELECT 1 FROM npcmove WHERE name='griffawn' AND water='land')
              AND NOT EXISTS(SELECT 1 FROM npcs AS near WHERE near.world=0 AND near.id!=npcs.id
                  AND abs(near.x_coord-?)<4 AND abs(near.z_coord-?)<4)`, r.dx, r.dy, r.dz, r.id, r.x, r.z, r.dx, r.dz); err != nil {
			return err
		}
	}
	return nil
}
