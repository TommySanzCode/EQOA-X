// SPDX-License-Identifier: AGPL-3.0-or-later
package handlers

import (
	"encoding/binary"
	"fmt"

	"github.com/eqoa/pkg/pkg/buffer"
	"github.com/eqoa/server/internal/entity"
	"github.com/eqoa/server/internal/protocol"
	"github.com/eqoa/server/internal/session"
)

// The legacy spell-window command names a slot. An Xbox may keep the page
// open while a hire is dismissed, replaced, called or put on standby.
// Envelope the usual request with the identity from the native menu.
const xboxHireReply protocol.GameOpcode = 0x1511

func (h *MercWindowHandler) xboxMerc(sess *session.Session, p *entity.Player, slot int, data []byte) {
	// slot, 2, hire generation, entity, Xbox page revision, command, name
	if len(data) < 20 || h.askPlayer(sess) != p {
		return
	}
	token := binary.LittleEndian.Uint64(data[2:10])
	entityID := binary.LittleEndian.Uint32(data[10:14])
	rev := binary.LittleEndian.Uint32(data[14:18])
	op := data[18]
	at := 19
	name, valid := menuReadString(data, &at)
	if !valid || rev == 0 {
		return
	}
	m := h.mercs
	row, exists, err := m.db.Merc(p.CharServerID, slot)
	var current uint32
	active := false
	for _, info := range h.world.MercInfosOf(sess) {
		if info.Slot == slot {
			current = info.EntityID
			active = true
			break
		}
	}
	var result, flags byte
	var list []string
	total := 0
	switch {
	case err != nil || !exists || uint64(row.Hired.UnixNano()) != token || row.Name != name || (entityID != 0 && current != 0 && current != entityID):
		result = 2
	case op >= 1 && op <= 8:
		// Use the same checks, class-specific sets and book as 0x7E76.
		if active && m.spellsAsk(sess, p, slot, op, data[at:]) {
			result = 1
		}
	case op >= 10 && op <= 15 && len(data) == at && m.lootH != nil:
		words := map[byte][]string{11: {"on"}, 12: {"off"}, 13: {"full", "stop"}, 14: {"full", "delete"}, 15: {"take"}}
		if op != 10 {
			m.lootCommand(sess, p, words[op])
		}
		pref := m.lootPref(p.CharServerID)
		if pref.On {
			flags |= 1
		}
		if pref.Delete {
			flags |= 2
		}
		if items, err := m.db.MercLooted(p.CharServerID); err == nil {
			total = len(items)
			for _, item := range items[:min(245, len(items))] {
				list = append(list, fmt.Sprintf("%d   %s x%d", item.Slot, item.Pattern.ItemName, max(item.Stack, 1)))
			}
			result = 1
		}
	}
	queueReliable(sess, xboxHireReply, build(xboxHireReply, 32+256*len(list), func(w *buffer.Writer) {
		w.WriteByte(byte(slot))
		w.WriteByte(op)
		w.WriteUint32(rev)
		w.WriteByte(result)
		w.WriteByte(flags)
		w.WriteUint32(uint32(total))
		w.WriteByte(byte(len(list)))
		for _, v := range list {
			writeName8(w, v)
		}
	}))
}
