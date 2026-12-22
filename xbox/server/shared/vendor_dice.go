// SPDX-License-Identifier: AGPL-3.0-or-later
package handlers

import (
	"fmt"
	"log"
	"strings"
	"time"

	"github.com/eqoa/server/internal/database"
	"github.com/eqoa/server/internal/entity"
	"github.com/eqoa/server/internal/protocol"
	"github.com/eqoa/server/internal/session"
)

// The starter DB uses 8769 for "dice" and 960076 for "Rolling Dice".
// Match the exact normal item. Equipment, copies with different meanings
// and custom items named Dice must keep their own interaction paths.
func isVendorDice(p *database.ItemPatternRecord) bool {
	return p != nil && p.PatternID == 8769 && p.EquipSlot == -1 &&
		strings.EqualFold(strings.TrimSpace(p.ItemName), "dice")
}

// The item description specifies two independent six-sided rolls. The
// public line and cooldown follow the community server's Rolling Dice.
// Resolve the pair once on the server, then send both faces to all hearers.
func (h *ChatHandler) rollVendorDice(sess *session.Session, player *entity.Player, now time.Time) {
	if !h.reserveDice(player, now) {
		return
	}
	a, b := 1+rollDice(6), 1+rollDice(6)
	line := fmt.Sprintf("%s rolls %d and %d (two dice).", player.Name, a, b)
	hear := h.rollHearers(sess, player)
	for _, l := range hear {
		msg := protocol.NewMessage(protocol.MessageTypeReliable, protocol.OpcodeColoredChat)
		msg.SetData(coloredChatPayload(lineFor(l.p, line), diceRGB[0], diceRGB[1], diceRGB[2]))
		l.s.Queue().AddWithSequence(msg)
	}
	log.Printf("Dice: %q to %d players", line, len(hear))
}
