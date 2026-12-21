// Optional S2 wire format, using the world's ordinary group eligibility.
// Search travels up on 0x1502 and reset down on 0x1501, opposite to duels.
package handlers

import (
	"github.com/eqoa/pkg/pkg/buffer"
	"github.com/eqoa/server/internal/entity"
	"github.com/eqoa/server/internal/protocol"
	"github.com/eqoa/server/internal/session"
	"github.com/eqoa/server/internal/weather"
	"os"
)

func (h *LFGHandler) xboxDirectory(r *Registry) {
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
				w.WriteByte(byte(entity.WireRace(p.Race)))
				w.WriteByte(byte(entity.WireClass(p.Class)))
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
			})
			queueReliable(s, 0x1500, data)
		}
		return nil
	})
}
