package handlers

import (
	"fmt"
	"log"
	"strings"
	"time"

	"github.com/eqoa/server/internal/database"
	"github.com/eqoa/server/internal/entity"
)

// Two spells share this scroll. Do not raise the Warrior's level to the
// Alchemist's, or let a low-level Alchemist bypass a level 60 spell.
func xboxScrollLevel(p *database.ItemPatternRecord, class int) int {
	if p.PatternID == 8638 && p.ItemName == "Concentration" && p.ClassUse == 16385 && class == 14 && p.LevelReq == 4 {
		return 60
	}
	return p.LevelReq
}

// Only validate proven spell scrolls. Recipes, quest notes and other items
// sharing the artwork must stay available, as must trading between classes.
func xboxScrollPurchase(player *entity.Player, p *database.ItemPatternRecord) string {
	id := 0
	switch p.PatternID {
	case 8638:
		id = 100180
		if player.Class == 14 {
			id = 900127
		}
	case 8792:
		id = 900480
	case 700003:
		id = 901419
	case 700108:
		id = 700806
	case 716239:
		id = 900429
	case 716244:
		id = 900616
	case 960243:
		id = 701262
	default:
		return ""
	}
	if !isScroll(p) || p.ClassUse&(1<<uint(player.Class)) == 0 {
		return ""
	}
	q := Quests()
	if q == nil || q.spells == nil {
		return ""
	}
	sp, err := q.spells.SpellPattern(id)
	if err != nil || sp == nil || spellKey(p.ItemName) != spellKey(sp.SpellName) {
		return scribeNoSpell
	}
	req := max(xboxScrollLevel(p, player.Class), sp.AbilityLvl)
	if player.Level < req {
		return fmt.Sprintf("You must be level %d to learn %s.", req, p.ItemName)
	}
	return ""
}

const xboxRewardMissing = "A reward is unavailable. You have kept your items and progress. Please contact the host."

func xboxConfirmCustom(p *entity.Player, st *database.QuestStep) bool {
	if p == nil || p.Class != 15 || (st.Kind != database.StepGive && st.Tunar <= 0) {
		return false
	}
	return len(st.ByClass[8].Spells) > 0 && len(st.ByClass[15].Spells) == 0
}

func xboxFood(p *database.ItemPatternRecord) bool {
	switch p.PatternID {
	case 1014:
		return p.ItemName == "weak roots"
	case 1080:
		return p.ItemName == "bitter roots"
	case 700381:
		return p.ItemName == "Wailing Root"
	case 701460:
		return p.ItemName == "scuzz toad stew"
	case 716105:
		return p.ItemName == "Harvest Feast Platter"
	}
	return false
}

func xboxChargedGem(id int) bool {
	return id == 1095 || id == 1096 || id == 701482 || id == 1175
}

// The spell JSON parser supports experience bonuses, but the plain-text
// potion parser does not. Only bridge the exact effects we define.
func xboxPotionRules(pe *entity.PotionEffect, row database.ItemEffectRow) {
	add, duration := 0, time.Duration(0)
	switch {
	case xboxChargedGem(row.PatternID) && row.Line == "Self, Increase experience by 30%, 1hr":
		add, duration = 30, time.Hour
	case row.PatternID == 1175 && row.Line == "Self, Increase experience by 100%, 48hr":
		add, duration = 100, 48*time.Hour
	case row.PatternID == 1179 && row.Line == "Self, Increase experience by 5%, 30min":
		add, duration = 5, 30*time.Minute
	default:
		return
	}
	pe.Def.Effects = []entity.SpellEffect{{Kind: entity.EffectXPBonus, Amount: add, AmountMax: add}}
	pe.Def.Unread = nil
	pe.Def.Duration = duration
}

// Check both the selected choice and the class-specific rewards before paying,
// taking items, starting the encounter or advancing the journal. Existing
// spellbook rows are valid, including rows learned before a repair.
func (q *QuestEngine) xboxRewardReady(p *entity.Player, qu *database.Quest, st *database.QuestStep, extra *database.ClassReward) bool {
	if p == nil {
		return true
	}
	rw := st.RewardFor(p.Class)
	if extra != nil {
		rw = rw.Plus(*extra)
	}
	if q.spells != nil {
		for _, id := range rw.Spells {
			sp, err := q.spells.SpellPattern(id)
			if err != nil || sp == nil || strings.TrimSpace(sp.SpellName) == "" {
				log.Printf("Quest %d step %d needs spell %d: %v", qu.ID, st.Step, id, err)
				return false
			}
		}
	}
	if q.items != nil {
		for _, it := range stepGains(p, qu, st, extra) {
			pat, err := q.items.GetItemPattern(it.PatternID)
			if err != nil || pat == nil || strings.TrimSpace(pat.ItemName) == "" {
				log.Printf("Quest %d step %d needs item %d: %v", qu.ID, st.Step, it.PatternID, err)
				return false
			}
		}
	}
	return true
}
