// SPDX-License-Identifier: AGPL-3.0-or-later
package entity

import "github.com/eqoa/server/internal/session"

// XboxVisibleName expands a name clipped in the 24-byte channel. Use the
// requesting session's view, never a world row supplied by the client.
func (w *World) XboxVisibleName(s *session.Session, object uint32) string {
	w.mu.RLock()
	defer w.mu.RUnlock()
	if w.sessionPlayerLocked(s) == nil || object&0xff000000 == 0x7f000000 {
		return ""
	}
	n, ok := w.entitySeenByLocked(s, object).(*NPC)
	if !ok || n == nil || len(n.Name) <= 24 {
		return ""
	}
	return n.Name[:min(len(n.Name), 127)]
}
