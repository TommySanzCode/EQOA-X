// SPDX-License-Identifier: AGPL-3.0-or-later
// Built only in the disposable loopback test folder with route_host.py.
// An isolated world can move its sole test character with the normal warp
// protocol. No listener or game command is added.
package main

import (
	"encoding/json"
	"fmt"
	"math"
	"os"
	"time"

	"github.com/eqoa/server/internal/entity"
	"github.com/eqoa/server/internal/handlers"
	"github.com/eqoa/server/internal/session"
)

type routePoint struct {
	World   byte
	X, Y, Z float32
}

func (p routePoint) move(gw *entity.World, sm *session.Manager) error {
	if p.World > 5 {
		return fmt.Errorf("expected a gameplay world")
	}
	for _, coord := range []float32{p.X, p.Y, p.Z} {
		if math.Abs(float64(coord)) > 65536 {
			return fmt.Errorf("out of bounds")
		}
	}
	actual, err := handlers.ValidateTeleport(p.X, p.Y, p.Z, p.World)
	if err != nil {
		return err
	}
	if actual != p.World {
		return fmt.Errorf("would change world")
	}
	var id entity.EntityID
	var testSession *session.Session
	n := 0
	sm.ForEach(func(s *session.Session) {
		if player := gw.SessionPlayer(s); player != nil {
			id = player.ServerID
			testSession = s
			n++
		}
	})
	if n != 1 {
		return fmt.Errorf("need exactly one test player, saw %d", n)
	}
	// Do not let the level-one test walker die during the camera route.
	// This uses the world's in-memory travel setting only in this local run.
	if !gw.SetSafeMode(testSession, true) {
		return fmt.Errorf("test character is no longer in the world")
	}
	if !handlers.TeleportOnlineCharacter(gw, sm, id, p.X, p.Y, p.Z, p.World) {
		return fmt.Errorf("character unavailable")
	}
	return nil
}

func routeHost(gw *entity.World, sm *session.Manager) {
	for range time.Tick(200 * time.Millisecond) {
		if err := os.Rename("route.json", "route.active"); err != nil {
			continue
		}
		raw, err := os.ReadFile("route.active")
		var p routePoint
		if err == nil {
			err = json.Unmarshal(raw, &p)
		}
		if err == nil {
			err = p.move(gw, sm)
		}
		status := "sent"
		if err != nil {
			status = err.Error()
		}
		os.Remove("route.active")
		if os.WriteFile("route.tmp", []byte(status), 0600) == nil {
			os.Rename("route.tmp", "route.result")
		}
	}
}
