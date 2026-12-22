// SPDX-License-Identifier: AGPL-3.0-or-later
package handlers

import (
	"testing"
	"time"

	"github.com/eqoa/server/internal/database"
	"github.com/eqoa/server/internal/entity"
	"github.com/eqoa/server/internal/session"
)

func TestXboxVendorDiceIdentity(t *testing.T) {
	for _, tc := range []struct {
		id, slot int
		name     string
		ok       bool
	}{
		{8769, -1, "dice", true}, {8769, -1, " Dice ", true},
		{8769, 18, "Dice", false}, {8769, -1, "Custom Orb", false},
		{960076, -1, "Rolling Dice", false}, {3807, 18, "Quartz Dice", false},
		{100, -1, "Dice", false},
	} {
		p := database.ItemPatternRecord{PatternID: tc.id, EquipSlot: tc.slot, ItemName: tc.name}
		if isVendorDice(&p) != tc.ok {
			t.Errorf("unexpected recognition %+v", tc)
		}
	}
	if isVendorDice(nil) {
		t.Fatal("nil item")
	}
}

func TestXboxVendorDiceUseBothWays(t *testing.T) {
	f := newScribeFixture(t)
	f.potionWorld()
	input := f.item("dice", false, 0, 0, 999)
	if _, err := f.db.Exec("UPDATE itempattern SET patternid=8769,procanim=0 WHERE patternid=?", input); err != nil {
		t.Fatal(err)
	}
	f.own(8769, 2)
	f.loadList()
	pairs, special := 0, 0
	f.h.vendorDice = func(*session.Session, *entity.Player, time.Time) { pairs++ }
	f.h.dice = func(*session.Session, *entity.Player, time.Time) { special++ }
	f.useAs(0, 0xffffffff, 0)
	f.useAs(0, 1234, 1)
	f.useAs(1, 1234, 1)
	f.useAs(0, 1234, 2)
	if pairs != 2 || special != 0 || f.stackOf("dice") != 2 {
		t.Fatalf("pairs %d, special %d, left %d", pairs, special, f.stackOf("dice"))
	}
}

func TestXboxVendorDicePublicPair(t *testing.T) {
	prev := rollDice
	defer func() { rollDice = prev }()
	n := 0
	rollDice = func(sides int) int {
		if sides != 6 {
			t.Fatalf("expected d6, got %d", sides)
		}
		n++
		if n == 1 {
			return 0
		}
		return 5
	}
	c := newChatWorld(t)
	alice, pa := c.join(1, "Alice", 25000, 16000, 0)
	near, pn := c.join(2, "Near", 25050, 16000, 0)
	far, _ := c.join(3, "Far", 25500, 16000, 0)
	now := time.Unix(1800000000, 0)
	c.h.rollVendorDice(alice, pa, now)
	for _, s := range []*session.Session{alice, near} {
		got := heard(t, s)
		if len(got) != 1 || got[0].text != "Alice rolls 1 and 6 (two dice)." || got[0].rgb != diceRGB {
			t.Fatalf("pair %+v", got)
		}
		s.Queue().GetPending()
	}
	if got := heard(t, far); len(got) != 0 {
		t.Fatalf("out of range %+v", got)
	}
	c.h.rollVendorDice(alice, pa, now.Add(diceEvery-time.Millisecond))
	if n != 2 || len(heard(t, near)) != 0 {
		t.Fatal("duplicate or separate roll per receiver")
	}
	c.h.rollVendorDice(near, pn, now.Add(time.Millisecond))
	if n != 4 || len(heard(t, alice)) != 1 {
		t.Fatal("second player incorrectly throttled")
	}
	c.h.rollVendorDice(alice, pa, now.Add(diceEvery))
	if n != 6 {
		t.Fatal("cooldown did not end")
	}
}
