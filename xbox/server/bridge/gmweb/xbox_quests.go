// SPDX-License-Identifier: AGPL-3.0-or-later
package gmweb

import (
	"bytes"
	"crypto/sha256"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"strings"

	"github.com/eqoa/server/internal/database"
)

// A draft edits the definition, never the character records or the journal.
// Compare only definition fields. A player taking a quest is not a GM edit.
func xboxFingerprint(m map[string]any) string {
	b, _ := json.Marshal([]any{m["quest"], m["steps"], m["unlocks"]})
	return fmt.Sprintf("%x", sha256.Sum256(b))
}

// All identifiers supplied to this helper come from fixed field lists.
// Convert with the same column metadata used by the other GM tools.
func xboxValues(t *Table, cols []string, row map[string]any) ([]string, []any, error) {
	var names []string
	var values []any
	for _, key := range cols {
		if v, ok := row[key]; ok {
			col := t.col(key)
			if col == nil {
				return nil, nil, fmt.Errorf("missing quest column %s", key)
			}
			val, err := toSQL(col, v)
			if err != nil {
				return nil, nil, fmt.Errorf("%s: %w", key, err)
			}
			names = append(names, key)
			values = append(values, val)
		}
	}
	return names, values, nil
}
func xboxInsert(tx *sql.Tx, t string, names []string, values []any) (sql.Result, error) {
	return tx.Exec("INSERT INTO "+t+" ("+strings.Join(names, ",")+") VALUES (?"+strings.Repeat(",?", len(names)-1)+")", values...)
}

// Check the definition as one unit, write all rows plus the audit event in
// one transaction and reload once. Preserve any published revision still in use.
func (s *Server) xboxQuestSave(a *actor, args map[string]any) (any, error) {
	var req struct {
		Quest    map[string]any
		Steps    []map[string]any
		Unlocks  []questUnlock
		Revision string
	}
	b, err := json.Marshal(args)
	if err != nil {
		return nil, err
	}
	d := json.NewDecoder(bytes.NewReader(b))
	d.UseNumber()
	if err = d.Decode(&req); err != nil {
		return nil, err
	}
	name, _ := req.Quest["name"].(string)
	id := int64(0)
	if v, ok := req.Quest["questid"]; ok {
		id = int64(xboxInt(v))
	}
	if strings.TrimSpace(name) == "" || id < 0 {
		return nil, errors.New("choose a quest and enter a name")
	}
	if len(req.Steps) > 256 {
		return nil, errors.New("too many steps")
	}
	var old map[string]any
	if id != 0 {
		x, err := s.questGet(id)
		if err != nil {
			return nil, err
		}
		old = x.(map[string]any)
		if req.Revision != xboxFingerprint(old) {
			return nil, errors.New("quest changed since opening, reload it before editing")
		}
	}
	for _, u := range req.Unlocks {
		if strings.TrimSpace(u.NPC) == "" || strings.TrimSpace(u.Dest) == "" {
			return nil, errors.New("unlock needs both an NPC and a destination")
		}
	}
	for i, step := range req.Steps {
		step["step"] = i + 1
		kind, _ := step["kind"].(string)
		if !containsStr(database.StepKinds, kind) {
			return nil, fmt.Errorf("unknown action in step %d", i+1)
		}
		if v, ok := step["world"]; ok && kind == "reach" && (xboxInt(v) < 0 || xboxInt(v) > 5) {
			return nil, fmt.Errorf("step %d uses a world outside the Xbox game", i+1)
		}
		if _, ok := namesOf(step["also"]); !ok {
			return nil, fmt.Errorf("invalid extra targets on step %d", i+1)
		}
	}
	problems := s.questProblems(req.Quest, req.Steps, req.Unlocks)
	if xboxInt(req.Quest["enabled"]) != 0 && len(problems) > 0 {
		return nil, fmt.Errorf("resolve issues before publishing: %s", strings.Join(problems[:min(4, len(problems))], ". "))
	}
	qt, err := s.table("quests")
	if err != nil {
		return nil, err
	}
	st, err := s.table("queststeps")
	if err != nil {
		return nil, err
	}
	header, vals, err := xboxValues(qt, append(append([]string(nil), questCols...), "marks"), req.Quest)
	if err != nil {
		return nil, err
	}
	stepFields := append(append([]string(nil), stepCols...), "height")
	snap, err := s.xboxSnapshot(a, "before-quest")
	if err != nil {
		return nil, err
	}
	tx, err := s.d.DB.Begin()
	if err != nil {
		return nil, err
	}
	defer tx.Rollback()
	if id == 0 {
		result, err := xboxInsert(tx, "quests", header, vals)
		if err != nil {
			return nil, err
		}
		id, err = result.LastInsertId()
		if err != nil {
			return nil, err
		}
	} else {
		_, err := tx.Exec("UPDATE quests SET "+strings.Join(header, "=?,")+"=? WHERE questid=?", append(vals, id)...)
		if err != nil {
			return nil, err
		}
		for _, table := range []string{"queststeptargets", "queststeps", "questunlocks"} {
			if _, err = tx.Exec("DELETE FROM "+table+" WHERE questid=?", id); err != nil {
				return nil, err
			}
		}
	}
	for i, step := range req.Steps {
		fields, params, err := xboxValues(st, stepFields, step)
		if err != nil {
			return nil, err
		}
		if _, err = xboxInsert(tx, "queststeps", append(fields, "questid", "step"), append(params, id, i+1)); err != nil {
			return nil, err
		}
		additional, _ := namesOf(step["also"])
		for _, target := range additional {
			if _, err = tx.Exec("INSERT INTO queststeptargets(questid,step,target) VALUES (?,?,?)", id, i+1, target); err != nil {
				return nil, err
			}
		}
	}
	for _, u := range req.Unlocks {
		if _, err = tx.Exec("INSERT INTO questunlocks(questid,npc,dest) VALUES (?,?,?)", id, u.NPC, u.Dest); err != nil {
			return nil, err
		}
	}
	note := fmt.Sprintf("Quest %d • %s • %d steps • %s", id, name, len(req.Steps), snap["path"])
	if _, err = s.auditTx(tx, a, "publish", "quests", map[string]any{"questid": id}, nil, nil, note); err != nil {
		return nil, err
	}
	if err = tx.Commit(); err != nil {
		return nil, err
	}
	live := s.liveQuests()
	return map[string]any{"questid": id, "live": live, "problems": problems, "backup": snap["path"]}, nil
}
