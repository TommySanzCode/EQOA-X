// SPDX-License-Identifier: AGPL-3.0-or-later
package handlers

import (
	"net"
	"testing"
	"time"

	"github.com/eqoa/server/internal/protocol"
	"github.com/eqoa/server/internal/session"
)

func TestXboxSameMillisecondDoesNotShareChatLimits(t *testing.T) {
	m := NewSecurityMiddleware()
	const id = 0xcfbf79d
	op := protocol.OpcodeClientSayChat
	if m.policies[op].MinInterval != 500*time.Millisecond {
		t.Fatal("Unexpected baseline chat policy")
	}
	fresh := func(port int) *session.Session {
		s := session.NewSession(&net.UDPAddr{IP: net.IPv4(127, 0, 0, 1), Port: port}, id, id, 1, 2, false)
		s.SetCharacterInWorld(true)
		return s
	}
	a, b := fresh(57433), fresh(57435)
	if !m.Check(a, op) || !m.Check(b, op) {
		t.Fatal("a legitimate reply from a different console was dropped")
	}
	if m.Check(a, op) || m.Check(b, op) || m.Check(fresh(57433), op) {
		t.Fatal("same session must still respect the rate limit")
	}
	if got := m.GetViolations(id); got != 3 {
		t.Fatalf("got %d expected violations, want 3", got)
	}
	m.forgetIdle(time.Now().Add(15 * time.Minute))
	if m.GetViolations(id) != 0 || !m.Check(a, op) || !m.Check(b, op) {
		t.Fatal("expired session state carried forward")
	}
}
