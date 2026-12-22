// Optional S2 wire format, using the world's ordinary group eligibility.
// Search travels up on 0x1502 and reset down on 0x1501, opposite to duels.
package handlers

import (
	"encoding/binary"
	"github.com/eqoa/pkg/pkg/buffer"
	"github.com/eqoa/server/internal/entity"
	"github.com/eqoa/server/internal/protocol"
	"github.com/eqoa/server/internal/session"
	"github.com/eqoa/server/internal/weather"
	"os"
)

// Keep the ordinary S2 projection. The private Xbox query is opt-in and
// carries the real identity, including race IDs that do not fit a uint32 mask.
func writePlayerRow(w *buffer.Writer, p entity.LFGRow, native bool) {
	race, class := p.Race, p.Class
	if !native {
		race, class = entity.WireRace(race), entity.WireClass(class)
	}
	w.WriteByte(byte(race))
	w.WriteByte(byte(class))
	w.WriteByte(byte(p.Level))
	var name [12]byte
	copy(name[:], p.Name)
	for _, c := range name {
		w.WriteByte(c)
	}
	w.WriteUint32(p.ID)
	w.WriteByte(p.World)
	w.WriteByte(byte(min(255, max(0, int(p.X/weather.ZoneSize)))))
	w.WriteByte(byte(min(255, max(0, int(p.Z/weather.ZoneSize)))))
	w.WriteByte(p.XboxGroupSize)
}

func (h *LFGHandler) xboxDirectory(r *Registry) {
	r.Register(0x1510, func(s *session.Session, msg *protocol.Message) error {
		b := msg.Data()
		if h.world == nil || len(b) != 8 {
			return nil
		}
		id, tag := binary.LittleEndian.Uint32(b), binary.LittleEndian.Uint32(b[4:])
		name := h.world.XboxVisibleName(s, id)
		if name != "" {
			data := build(0x1510, 10+len(name), func(w *buffer.Writer) {
				w.WriteUint32(id)
				w.WriteUint32(tag)
				for _, c := range []byte(name) {
					w.WriteByte(c)
				}
			})
			queueReliable(s, 0x1510, data)
		}
		return nil
	})
	// Version check, then one complete roster per request. A sequence number
	// prevents delayed rows from appearing under another filter.
	r.Register(0x1512, func(s *session.Session, msg *protocol.Message) error {
		b := msg.Data()
		if h.world == nil { return nil }
		if len(b) == 1 && b[0] == 1 {
			queueReliable(s, 0x1512, build(0x1512, 3, func(w *buffer.Writer) { w.WriteByte(1) }))
			return nil
		}
		if len(b) != 9 || b[4] > 1 || b[5] > 16 || b[6] > 64 || b[7] < 1 || b[7] > b[8] || b[8] > 60 { return nil }
		tag := binary.LittleEndian.Uint32(b)
		if tag == 0 { return nil }
		rows := h.world.LFGSearch(s, entity.LFGQuery{
			Type: b[4], Classes: ^uint32(0), Races: ^uint32(0),
			XboxClass: b[5], XboxRace: b[6], MinLevel: int(b[7]), MaxLevel: int(b[8]),
		})
		result := rows[:0]
		for _, p := range rows {
			if len(p.Name) > 0 && len(p.Name) <= 12 && p.Class >= 0 && p.Class < 16 && p.Race >= 0 && p.Race < 64 {
				result = append(result, p)
			}
		}
		data := build(0x1512, 7+23*len(result), func(w *buffer.Writer) {
			w.WriteUint32(tag)
			w.WriteByte(byte(len(result)))
			for _, p := range result { writePlayerRow(w, p, true) }
		})
		queueReliable(s, 0x1512, data)
		return nil
	})
	if os.Getenv("FRONTIERS_PLAYER_SEARCH") != "s2" {
		return
	}
	for _, op := range []protocol.GameOpcode{0x1503, 0x1504} {
		on := op == 0x1503
		r.Register(op, func(s *session.Session, msg *protocol.Message) error {
			if h.world != nil && len(msg.Data()) == 0 {
				lfgRegister(h.world, s, on)
			}
			return nil
		})
	}
	r.Register(0x1502, func(s *session.Session, msg *protocol.Message) error {
		b := msg.Data()
		if h.world == nil || len(b) != 4 {
			return nil
		}
		mask := func(i byte) uint32 {
			if i == 255 {
				return ^uint32(0)
			}
			return uint32(1) << i
		}
		lo, hi := int(b[2]), int(b[3])
		if lo == 255 {
			lo = 1
		}
		if hi == 255 {
			hi = 60
		}
		if lo < 1 || hi > 60 || lo > hi {
			return nil
		}
		rows := h.world.LFGSearch(s, entity.LFGQuery{Races: mask(b[0]), Classes: mask(b[1]), MinLevel: lo, MaxLevel: hi})
		queueReliable(s, 0x1501, build(0x1501, 2, func(w *buffer.Writer) {}))
		for _, p := range rows {
			if len(p.Name) < 1 || len(p.Name) > 12 {
				continue
			}
			data := build(0x1500, 25, func(w *buffer.Writer) {
				writePlayerRow(w, p, false)
			})
			queueReliable(s, 0x1500, data)
		}
		return nil
	})
}
