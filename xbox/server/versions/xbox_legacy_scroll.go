// SPDX-License-Identifier: AGPL-3.0-or-later
package handlers

import (
	"github.com/eqoa/server/internal/database"
	"strings"
)

func xboxPattern(p *database.ItemPatternRecord) bool {
	return p.PatternID >= 997892 && p.PatternID <= 998014 && strings.HasSuffix(p.ItemName, " Pattern") &&
		strings.HasPrefix(p.ItemDesc, "A master craftsman's pattern for ")
}

// Some early scrolls have the suffix printed on the item, or use an
// older spelling of the ability. Resolve only these records on actual Use.
// Leave the Archivist, shop tables and generated class/path lists alone.
// A local spell of the original name takes precedence.
func xboxScribeSpell(names []database.SpellName, p *database.ItemPatternRecord, class int, has func(int) bool) (database.SpellName, bool) {
	level := xboxScrollLevel(p, class)
	if sp, ok := scrollSpellFor(names, p.ItemName, level, has); ok {
		return sp, true
	}
	var key string
	switch p.PatternID {
	case 8463, 8467, 8469, 8479, 8483, 8488, 8489, 8493, 8496, 8499, 8506, 8510, 8511, 8539, 8543:
		key, _ = strings.CutSuffix(strings.ToLower(p.ItemName), " scroll")
	case 8680:
		if p.ItemName == "Summon Arch Familiar" {
			key = "Arch Familiar"
		}
	case 8682:
		if p.ItemName == "Focus2" && strings.Contains(p.ItemDesc, "scribe Focus into") {
			key = "Focus"
		}
	case 8698:
		if p.ItemName == "Stoneburnt Portal" {
			key = "Stonebrunt Portal"
		}
	case 8709:
		if p.ItemName == "Pillar of Deads" {
			key = "Pillar of Deeds"
		}
	}
	var match database.SpellName
	if key != "" && has != nil && p.ClassUse == (1<<uint(class)) {
		for _, sp := range names {
			if sp.Level == level && strings.EqualFold(sp.Name, key) && has(sp.SpellID) {
				if match.SpellID != 0 {
					return database.SpellName{}, false
				}
				match = sp
			}
		}
	}
	return match, match.SpellID > 0
}
