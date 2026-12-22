// SPDX-License-Identifier: AGPL-3.0-or-later
package handlers

import (
	"crypto/sha256"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"maps"
	"sort"

	"github.com/eqoa/server/internal/database"
)

// A character's logical quest ID never changes. This preserves prerequisite,
// journal, unlock and completion keys. The revision selects only the immutable
// definition. New offers always read the current catalog.
//
// Pin progress in the same SQLite transaction as the engine's first write.
// This also covers a hand-in saved directly through InventoryStore. A repeat
// starts on the newest revision except when resuming a previously paid run.
// The stored catalog survives a crash between an editor commit and reload.
const xboxRevisionSchema = `
CREATE TABLE IF NOT EXISTS xbox_quest_definitions (
    questid INTEGER NOT NULL,
    revision INTEGER NOT NULL,
    digest BLOB NOT NULL,
    body BLOB NOT NULL,
    PRIMARY KEY(questid,revision)
);
CREATE TABLE IF NOT EXISTS xbox_quest_heads (
    questid INTEGER PRIMARY KEY,
    revision INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS xbox_quest_runs (
    serverid INTEGER NOT NULL,
    questid INTEGER NOT NULL,
    revision INTEGER NOT NULL,
    PRIMARY KEY(serverid,questid)
);
CREATE INDEX IF NOT EXISTS xbox_quest_runs_by_revision ON xbox_quest_runs(questid,revision);
CREATE TRIGGER IF NOT EXISTS xbox_quest_accepted AFTER INSERT ON charquests BEGIN
    INSERT OR IGNORE INTO xbox_quest_runs(serverid,questid,revision)
    SELECT NEW.serverid,NEW.questid,revision FROM xbox_quest_heads WHERE questid=NEW.questid;
END;
CREATE TRIGGER IF NOT EXISTS xbox_quest_repeated AFTER UPDATE OF step ON charquests
WHEN OLD.step=0 AND NEW.step>0
AND NOT EXISTS(SELECT 1 FROM charquestresume WHERE serverid=NEW.serverid AND questid=NEW.questid)
BEGIN
    INSERT INTO xbox_quest_runs(serverid,questid,revision)
    SELECT NEW.serverid,NEW.questid,revision FROM xbox_quest_heads WHERE questid=NEW.questid
    ON CONFLICT(serverid,questid) DO UPDATE SET revision=excluded.revision;
END;
CREATE TRIGGER IF NOT EXISTS xbox_quest_forgotten AFTER DELETE ON charquests
WHEN NOT EXISTS(SELECT 1 FROM charquestresume WHERE serverid=OLD.serverid AND questid=OLD.questid)
BEGIN
    DELETE FROM xbox_quest_runs WHERE serverid=OLD.serverid AND questid=OLD.questid;
END;
CREATE TRIGGER IF NOT EXISTS xbox_resume_forgotten AFTER DELETE ON charquestresume
WHEN NOT EXISTS(SELECT 1 FROM charquests WHERE serverid=OLD.serverid AND questid=OLD.questid)
BEGIN
    DELETE FROM xbox_quest_runs WHERE serverid=OLD.serverid AND questid=OLD.questid;
END;`

type xboxRun struct {
	character uint32
	quest     int
}

type xboxDefinition struct {
	id, revision int
}

type xboxVersions struct {
	head map[int]int
	// Only rows which refer to earlier definitions need a runtime override.
	pins       map[xboxRun]*database.Quest
	older      []*database.Quest
	number     map[*database.Quest]int
	encounters map[*database.Quest][]encounterLink
	texts      map[*database.Quest]*questText
	slots      map[*database.Quest]pathRewardSlot
}

// RowName is a resolved spawn label deliberately omitted from the upstream
// wire JSON for an event. Store it alongside, preserving the event order.
type xboxSnapshot struct {
	Data   database.Quest
	Labels []string
}

func xboxEvents(qu *database.Quest, visit func(*database.QuestEvent)) {
	for i := range qu.Events {
		visit(&qu.Events[i])
	}
	for i := range qu.Steps {
		for j := range qu.Steps[i].Events {
			visit(&qu.Steps[i].Events[j])
		}
	}
}

type xboxImage struct {
	id   int
	hash [32]byte
	body []byte
}

func xboxFreeze(all []*database.Quest) ([]xboxImage, error) {
	images := make([]xboxImage, 0, len(all))
	for _, qu := range all {
		frozen := xboxSnapshot{Data: *qu}
		xboxEvents(qu, func(e *database.QuestEvent) { frozen.Labels = append(frozen.Labels, e.RowName) })
		body, err := json.Marshal(frozen)
		if err != nil {
			return nil, fmt.Errorf("snapshot quest %d: %w", qu.ID, err)
		}
		images = append(images, xboxImage{qu.ID, sha256.Sum256(body), body})
	}
	return images, nil
}

func xboxDecode(id int, body, digest []byte) (*database.Quest, error) {
	h := sha256.Sum256(body)
	if string(digest) != string(h[:]) {
		return nil, fmt.Errorf("invalid saved definition for quest %d", id)
	}
	var snap xboxSnapshot
	if err := json.Unmarshal(body, &snap); err != nil {
		return nil, err
	}
	if snap.Data.ID != id {
		return nil, errors.New("saved quest ID mismatch")
	}
	n := 0
	xboxEvents(&snap.Data, func(e *database.QuestEvent) {
		if n < len(snap.Labels) {
			e.RowName = snap.Labels[n]
		}
		n++
	})
	if n != len(snap.Labels) {
		return nil, errors.New("saved quest events are incomplete")
	}
	return &snap.Data, nil
}

// xboxPublish runs under defMu and q.mu. All expensive JSON encoding occurs
// beforehand. One transaction switches the heads and attaches legacy rows.
// No database writes occur after a failed validation. Remove no history.
func (q *QuestEngine) xboxPublish(images []xboxImage) (xboxVersions, error) {
	v := xboxVersions{head: make(map[int]int), pins: make(map[xboxRun]*database.Quest), number: make(map[*database.Quest]int), encounters: make(map[*database.Quest][]encounterLink)}
	tx, err := q.db.Begin()
	if err != nil {
		return v, err
	}
	defer tx.Rollback()
	if _, err = tx.Exec(xboxRevisionSchema); err != nil {
		return v, err
	}
	// Take the writer lock before loading the previous heads. Existing
	// installations may have unversioned rows on first use.
	if _, err = tx.Exec("UPDATE xbox_quest_heads SET revision=revision WHERE 0"); err != nil {
		return v, err
	}
	previous := make(map[int][32]byte)
	rs, err := tx.Query(`SELECT h.questid,h.revision,d.digest FROM xbox_quest_heads h
        LEFT JOIN xbox_quest_definitions d USING(questid,revision)`)
	if err != nil {
		return v, err
	}
	for rs.Next() {
		var id, n int
		var b []byte
		if err = rs.Scan(&id, &n, &b); err != nil {
			rs.Close()
			return v, err
		}
		if len(b) != 32 {
			rs.Close()
			return v, fmt.Errorf("missing active definition for quest %d", id)
		}
		previous[id] = [32]byte(b)
		v.head[id] = n
	}
	if err = rs.Err(); err != nil {
		return v, err
	}
	if err = xboxAssociate(tx); err != nil {
		return v, err
	}
	put, err := tx.Prepare("INSERT INTO xbox_quest_definitions(questid,revision,digest,body) VALUES (?,?,?,?)")
	if err != nil {
		return v, err
	}
	defer put.Close()
	move, err := tx.Prepare(`INSERT INTO xbox_quest_heads(questid,revision) VALUES (?,?)
        ON CONFLICT(questid) DO UPDATE SET revision=excluded.revision`)
	if err != nil {
		return v, err
	}
	defer move.Close()
	for _, image := range images {
		if old, ok := previous[image.id]; ok && old == image.hash {
			continue
		}
		n := v.head[image.id] + 1
		if _, err = put.Exec(image.id, n, image.hash[:], image.body); err != nil {
			return v, err
		}
		if _, err = move.Exec(image.id, n); err != nil {
			return v, err
		}
		v.head[image.id] = n
	}
	if err = xboxAssociate(tx); err != nil {
		return v, err
	}
	// Load each historical definition once, regardless of character count.
	old := map[xboxDefinition]*database.Quest{}
	rs, err = tx.Query(`SELECT d.questid,d.revision,d.body,d.digest FROM xbox_quest_definitions d
        JOIN xbox_quest_heads h USING(questid)
        WHERE d.revision<>h.revision AND EXISTS(SELECT 1 FROM xbox_quest_runs r
            WHERE r.questid=d.questid AND r.revision=d.revision) ORDER BY d.questid,d.revision`)
	if err != nil {
		return v, err
	}
	for rs.Next() {
		var k xboxDefinition
		var b, h []byte
		if err = rs.Scan(&k.id, &k.revision, &b, &h); err != nil {
			rs.Close()
			return v, err
		}
		qu, err := xboxDecode(k.id, b, h)
		if err != nil {
			rs.Close()
			return v, err
		}
		old[k] = qu
		v.older = append(v.older, qu)
		v.number[qu] = k.revision
		v.encounters[qu] = encounterLinks([]*database.Quest{qu})
	}
	if err = rs.Err(); err != nil {
		return v, err
	}
	rs, err = tx.Query(`SELECT r.serverid,r.questid,r.revision FROM xbox_quest_runs r
        LEFT JOIN xbox_quest_heads h USING(questid)
        WHERE h.revision IS NULL OR r.revision<>h.revision`)
	if err != nil {
		return v, err
	}
	for rs.Next() {
		var k xboxRun
		var n int
		if err = rs.Scan(&k.character, &k.quest, &n); err != nil {
			rs.Close()
			return v, err
		}
		def := old[xboxDefinition{k.quest, n}]
		if def == nil {
			rs.Close()
			return v, fmt.Errorf("missing definition for quest %d revision %d", k.quest, n)
		}
		v.pins[k] = def
	}
	if err = rs.Err(); err != nil {
		return v, err
	}
	return v, tx.Commit()
}

func xboxAssociate(tx *sql.Tx) error {
	_, err := tx.Exec(`INSERT OR IGNORE INTO xbox_quest_runs(serverid,questid,revision)
        SELECT c.serverid,c.questid,h.revision FROM charquests c JOIN xbox_quest_heads h USING(questid)
        UNION ALL SELECT r.serverid,r.questid,h.revision FROM charquestresume r JOIN xbox_quest_heads h USING(questid)`)
	return err
}

// These accessors run under q.mu. Only look up an old definition for an
// existing row or saved resume. Never use its step index against a new offer.
func (q *QuestEngine) xboxFor(serverID uint32, questID int) *database.Quest {
	if old := q.xbox.pins[xboxRun{serverID, questID}]; old != nil {
		return old
	}
	return q.cat.byID[questID]
}
func (q *QuestEngine) xboxRunQuest(cq *database.CharQuest) *database.Quest {
	if cq == nil {
		return nil
	}
	return q.xboxFor(cq.ServerID, cq.QuestID)
}
func (q *QuestEngine) xboxActive(c *questChar, quest int) *database.Quest {
	if cq := c.quests[quest]; cq != nil && cq.Active() {
		return q.xboxRunQuest(cq)
	}
	if _, ok := c.resume[quest]; ok {
		return q.xboxFor(c.serverID, quest)
	}
	return q.cat.byID[quest]
}
func (q *QuestEngine) xboxRevision(qu *database.Quest) int {
	if qu == nil {
		return 0
	}
	if n := q.xbox.number[qu]; n > 0 {
		return n
	}
	return q.xbox.head[qu.ID]
}

// A paid class-path choice is still a claim at its original tier even if
// the quest's import source, class, options or level are later changed.
func (q *QuestEngine) xboxSlot(qu *database.Quest) pathRewardSlot {
	if qu == nil {
		return pathRewardSlot{}
	}
	if slot, ok := q.xbox.slots[qu]; ok {
		return slot
	}
	return q.cat.pathRewardSlots[qu.ID]
}

func (q *QuestEngine) xboxSlotFor(c *questChar, id int) pathRewardSlot {
	if c != nil {
		if qu := q.xbox.pins[xboxRun{c.serverID, id}]; qu != nil {
			return q.xboxSlot(qu)
		}
	}
	return q.cat.pathRewardSlots[id]
}

func (q *QuestEngine) xboxSlots(c *questChar) map[int]pathRewardSlot {
	slots := q.cat.pathRewardSlots
	if len(q.xbox.older) == 0 {
		return slots
	}
	slots = maps.Clone(slots)
	for id := range c.quests {
		slots[id] = q.xboxSlotFor(c, id)
	}
	for id := range c.resume {
		slots[id] = q.xboxSlotFor(c, id)
	}
	return slots
}

func (q *QuestEngine) xboxAll() []*database.Quest {
	if len(q.xbox.older) == 0 {
		return q.cat.all
	}
	all := make([]*database.Quest, 0, len(q.cat.all)+len(q.xbox.older))
	return append(append(all, q.cat.all...), q.xbox.older...)
}

// A paid journal entry can be put down and picked up again. Keep it at the
// same giver or place even if an editor moves or disables the current offer.
// The ordinary catalog and its inexpensive candidate cache stay shared.
func (q *QuestEngine) xboxOffers(c *questChar, current []*database.Quest, giver string, place bool) []*database.Quest {
	if len(c.resume) == 0 || len(q.xbox.older) == 0 {
		return current
	}
	var kept []*database.Quest
	for id := range c.resume {
		qu := q.xbox.pins[xboxRun{c.serverID, id}]
		if qu == nil || !qu.Enabled {
			continue
		}
		if place && qu.OfferAt != nil && qu.OfferAt.Radius > 0 || !place && giver != "" && foldName(qu.Giver) == giver {
			kept = append(kept, qu)
		}
	}
	for _, qu := range current {
		if _, ok := c.resume[qu.ID]; ok && q.xbox.pins[xboxRun{c.serverID, qu.ID}] != nil {
			continue
		}
		kept = append(kept, qu)
	}
	sort.Slice(kept, func(i, j int) bool { return kept[i].ID < kept[j].ID })
	return kept
}

func (q *QuestEngine) xboxGivers(c *questChar, giver string) []*database.Quest {
	return q.xboxOffers(c, q.cat.givers[giver], giver, false)
}

func (q *QuestEngine) xboxGiverNames(c *questChar, names []string) []string {
	if len(c.resume) == 0 || len(q.xbox.older) == 0 {
		return names
	}
	out := append([]string(nil), names...)
	for id := range c.resume {
		if qu := q.xbox.pins[xboxRun{c.serverID, id}]; qu != nil && qu.Giver != "" {
			giver := foldName(qu.Giver)
			i := sort.SearchStrings(out, giver)
			if i >= len(out) || out[i] != giver {
				out = append(out, giver)
				sort.Strings(out)
			}
		}
	}
	return out
}
func (q *QuestEngine) xboxEncounters(c *questChar) []encounterLink {
	if len(q.xbox.older) == 0 {
		return q.cat.encounters
	}
	var out []encounterLink
	for _, l := range q.cat.encounters {
		if q.xbox.pins[xboxRun{c.serverID, l.quest}] == nil {
			out = append(out, l)
		}
	}
	for _, cq := range c.active() {
		if v := q.xbox.pins[xboxRun{c.serverID, cq.QuestID}]; v != nil {
			out = append(out, q.xbox.encounters[v]...)
		}
	}
	return out
}

// A historical trip remains available to the character who earned it or is
// undertaking its old version. It does not gate a new player's current world.
func (q *QuestEngine) xboxTrip(c *questChar, key string, underway bool) bool {
	if len(q.xbox.older) == 0 {
		return false
	}
	for id, cq := range c.quests {
		old := q.xbox.pins[xboxRun{c.serverID, id}]
		if old == nil || cq == nil || underway && cq.Step <= 1 || !underway && cq.Done == 0 {
			continue
		}
		for _, u := range old.Unlocks {
			if tripKey(u.NPC, u.Dest) == key {
				return true
			}
		}
	}
	return false
}

// XboxNPCGuard checks before changing the identity of a persistent spawn.
// Attribute-only edits need no rebind. Block removals of a named target
// when no other equivalent spawn remains. A fixed spawn ID cannot substitute.
func (q *QuestEngine) XboxNPCGuard(spawnID int, priorName string) error {
	if q == nil {
		return errors.New("quest engine unavailable")
	}
	q.mu.Lock()
	defer q.mu.Unlock()
	name := foldName(priorName)
	if name == "" {
		return errors.New("empty NPC identity")
	}
	var other int
	if err := q.db.QueryRow("SELECT count(*) FROM npcs WHERE id<>? AND lower(trim(npc_name))=? AND NOT EXISTS (SELECT 1 FROM npchidden h WHERE h.npc_row=npcs.id)", spawnID, name).Scan(&other); err != nil {
		return err
	}
	used := map[int]bool{}
	for _, qu := range q.xboxAll() {
		if !qu.Enabled && q.xbox.number[qu] == 0 {
			continue
		}
		if other == 0 && foldName(qu.Giver) == name {
			used[qu.ID] = true
		}
		xboxEvents(qu, func(e *database.QuestEvent) {
			if other == 0 && (foldName(e.NPC) == name || foldName(e.RowName) == name || foldName(e.RetryNPC) == name) {
				used[qu.ID] = true
			}
		})
		for _, st := range qu.Steps {
			if st.NPCID != 0 && st.NPCID == spawnID {
				used[qu.ID] = true
			}
			if other == 0 {
				for _, target := range st.Targets() {
					if foldName(target) == name {
						used[qu.ID] = true
					}
				}
			}
		}
		for _, u := range qu.Unlocks {
			if other == 0 && foldName(u.NPC) == name {
				used[qu.ID] = true
			}
		}
	}
	if len(used) == 0 {
		return nil
	}
	var ids []int
	for id := range used {
		ids = append(ids, id)
	}
	sort.Ints(ids)
	return fmt.Errorf("NPC is required by quest IDs %v. Keep a compatible spawn for existing revisions", ids[:min(len(ids), 5)])
}

func (q *QuestEngine) xboxIndex() {
	if len(q.xbox.older) == 0 {
		return
	}
	q.xbox.texts = make(map[*database.Quest]*questText)
	q.xbox.slots = make(map[*database.Quest]pathRewardSlot)
	for _, old := range q.xbox.older {
		q.xbox.slots[old] = pathRewardSlotOf(old)
		texts, _ := q.questTexts([]*database.Quest{old})
		q.xbox.texts[old] = texts[old.ID]
	}
	for id := range nearQuestsOf(q.xbox.older) {
		q.cat.nears[id] = true
	}
}
func (q *QuestEngine) xboxText(qu *database.Quest) *questText {
	if t := q.xbox.texts[qu]; t != nil {
		return t
	}
	return q.texts[qu.ID]
}
