// SPDX-License-Identifier: AGPL-3.0-or-later
package handlers

import (
	"fmt"
	"github.com/eqoa/server/internal/database"
	"github.com/eqoa/server/internal/entity"
	"github.com/eqoa/server/internal/session"
)

// Repeatable exchanges have no automatic substitution for a unique item.
// Check while the transaction can still leave payment, picks and journal intact.
// A non-repeatable quest keeps the upstream set replacement or tunar rule.
func (q *QuestEngine) xboxLoreRefusal(sess *session.Session, p *entity.Player, qu *database.Quest, st *database.QuestStep, extra *database.ClassReward) string {
	if p == nil || q.items == nil || (!qu.Repeatable && !qu.Daily) || (st.Kind != database.StepGive && st.Tunar <= 0) {
		return ""
	}
	l := sessionInvList(sess)
	if l == nil {
		return ""
	}
	rw := st.RewardFor(p.Class)
	if extra != nil {
		rw = rw.Plus(*extra)
	}
	var plan *handIn
	for i, it := range rw.Items {
		pat, err := q.items.GetItemPattern(it.PatternID)
		if err != nil || pat == nil {
			return xboxRewardMissing
		}
		if pat.Lore == 0 {
			continue
		}
		if plan == nil && st.Kind == database.StepGive {
			h := q.planHandInLocked(p, st)
			plan = &h
			if h.ascended {
				rw = q.ascendRewardLocked(rw, p.Name)
			}
		}
		if it.PatternID != rw.Items[i].PatternID {
			it = rw.Items[i]
			pat, err = q.items.GetItemPattern(it.PatternID)
			if err != nil || pat == nil {
				return xboxRewardMissing
			}
		}
		if pat.Lore == 0 || !l.loreHeld(it.PatternID) {
			continue
		}
		// Exchanging the very same item makes room for the replacement.
		exchanged := false
		if plan != nil {
			for _, take := range plan.takes {
				if take.row.Pattern.PatternID == it.PatternID && take.n >= take.row.StackLeft {
					exchanged = true
					break
				}
			}
		}
		if !exchanged {
			return fmt.Sprintf("You already have %s. You may only own one. I have taken nothing.", pat.ItemName)
		}
	}
	return ""
}
