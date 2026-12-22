// SPDX-License-Identifier: AGPL-3.0-or-later
package handlers

import (
	"github.com/eqoa/server/internal/database"
	"github.com/eqoa/server/internal/session"
)

// These are quest props. Use explains the active reach step. Only the world's
// proximity check may wake the encounter, even when Use and a tick coincide.
func xboxReachHint(sess *session.Session, sid uint32, item int, name string) bool {
	var id, step int
	var text, expect string
	switch {
	case item == 700550 && name == "Dwindel's Potion":
		id, step = 100645, 7
		expect = "Drink Merchant Dwindel's potion on top of Whale Hill, where the poachers gather."
		text = "Carry the potion to the top of Whale Hill. You will drink it there."
	case item == 701473 && name == "Guenzi's stew":
		id, step = 101307, 16
		expect = "Walk slowly toward where Aeyinar rests, with the stew."
		text = "Take the stew to Aeyinar's resting place on the fourth isle of snow. Its scent will wake her."
	default:
		return false
	}
	q := questEngine.Load()
	if q == nil {
		return false
	}
	q.mu.Lock()
	defer q.mu.Unlock()
	c := q.chars[sid]
	if c == nil {
		return false
	}
	for _, cq := range c.active() {
		if cq.QuestID != id || cq.Step != step {
			continue
		}
		qu := q.xboxRunQuest(cq)
		if qu == nil {
			return false
		}
		st := qu.Step(step)
		if st == nil || st.Kind != database.StepReach || st.Journal != expect {
			return false
		}
		SendColoredChat(sess, text, 245, 218, 151)
		return true
	}
	return false
}
