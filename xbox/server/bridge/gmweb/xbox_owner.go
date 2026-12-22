// SPDX-License-Identifier: AGPL-3.0-or-later
// Narrow local control channel for the Windows world manager. The upstream
// web panel and its unrelated endpoints never listen on the Xbox build.
package gmweb

import (
	"context"
	"crypto/subtle"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"

	"github.com/eqoa/server/internal/entity"
	"github.com/eqoa/server/internal/handlers"
)

func (s *Server) XboxManager(token string, shutdown chan<- os.Signal) (func(), error) {
	if b, err := hex.DecodeString(token); err != nil || len(b) != 32 {
		return nil, errors.New("expected a fresh 32-byte manager secret")
	}
	dir, err := filepath.Abs("backups")
	if err != nil {
		return nil, err
	}
	s.cfg.BackupDir = dir
	ln, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		return nil, err
	}
	address := ln.Addr().String()
	var lock sync.Mutex
	closing := false
	api := &http.Server{ReadHeaderTimeout: 3 * time.Second, ReadTimeout: 12 * time.Second,
		WriteTimeout: 100 * time.Second, IdleTimeout: 4 * time.Second, MaxHeaderBytes: 8192}
	api.Handler = http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Cache-Control", "no-store")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		if r.RequestURI != "/manage" || r.Method != "POST" || r.Host != address || r.Header.Get("Origin") != "" ||
			r.Header.Get("Content-Type") != "application/json" ||
			subtle.ConstantTimeCompare([]byte(r.Header.Get("Authorization")), []byte("Bearer "+token)) != 1 {
			http.NotFound(w, r)
			return
		}
		var req struct {
			Op   string
			Args map[string]any
		}
		d := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<20))
		d.UseNumber()
		if d.Decode(&req) != nil || d.Decode(&struct{}{}) != io.EOF || req.Args == nil {
			http.Error(w, "invalid manager request", 400)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		enc := json.NewEncoder(w)
		lock.Lock()
		defer lock.Unlock()
		if closing || r.Context().Err() != nil {
			http.Error(w, "stopping", 503)
			return
		}
		if req.Op == "shutdown" {
			closing = true
			enc.Encode(map[string]any{"stopping": true})
			select {
			case shutdown <- os.Interrupt:
			default:
			}
			return
		}
		v, err := s.xboxOperation(req.Op, req.Args, r)
		if err != nil {
			w.WriteHeader(400)
			enc.Encode(map[string]string{"error": err.Error()})
			return
		}
		enc.Encode(v)
	})
	go func() {
		if e := api.Serve(ln); e != nil && e != http.ErrServerClosed {
			fmt.Println("Local manager stopped:", e)
		}
	}()
	fmt.Println("EQOAX_MANAGER http://" + address)
	var once sync.Once
	return func() {
		once.Do(func() {
			lock.Lock()
			closing = true
			lock.Unlock()
			ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
			defer cancel()
			api.Shutdown(ctx)
			s.Stop()
		})
	}, nil
}

func (s *Server) xboxSnapshot(a *actor, label string) (map[string]any, error) {
	path, size, err := s.backup(label)
	if err != nil {
		return nil, fmt.Errorf("backup failed, no edit was made: %w", err)
	}
	path = filepath.Join("backups", filepath.Base(path))
	s.audit(a, "backup", "", nil, nil, nil, "Database snapshot "+path)
	return map[string]any{"path": path, "bytes": size}, nil
}

var xboxColumns = map[string]string{
	"accountinfo":  "accountid username acctstatus acctlevel acctcreation lastlogin",
	"characters":   "serverid charName accountid level tunar bankTunar world x y z",
	"itempattern":  "patternid itemname levelreq maxstack itemdesc",
	"spellpattern": "spellid spellname abilitylvl spelldesc",
	"npcs":         "id npc_name world npc_level hp modelid x_coord y_coord z_coord facing size npc_type",
	"npcrespawn":   "npc_row seconds max_seconds note source",
	"loottables":   "id tablename patternid weight minlevel maxlevel source",
	"npcloot":      "npc_name tablename chance rolls chances note source",
}

func xboxInt(v any) int {
	n, ok := asFloat(v)
	if !ok || float64(int(n)) != n {
		return -1
	}
	return int(n)
}
func (s *Server) xboxAudit(args map[string]any) (any, error) {
	offset := max(0, xboxInt(args["offset"]))
	search, _ := args["search"].(string)
	q := " FROM gm_audit WHERE (username LIKE ? OR tbl LIKE ? OR detail LIKE ? OR action LIKE ?)"
	key := "%" + search + "%"
	var total int
	if err := s.d.DB.QueryRow("SELECT COUNT(*)"+q, key, key, key, key).Scan(&total); err != nil {
		return nil, err
	}
	rows, err := s.rowsOf("SELECT id,at,username,action,tbl,rowkey,detail"+q+" ORDER BY id DESC LIMIT 60 OFFSET ?", key, key, key, key, offset)
	return map[string]any{"rows": rows, "total": total}, err
}

func (s *Server) xboxOperation(op string, args map[string]any, r *http.Request) (any, error) {
	// Local owner credentials never double as game accounts or remote GM tokens.
	a := &actor{Username: "Local host", AccountID: 0, Level: 100, Role: roleGM, Scope: scopeWrite, Via: "desktop", IP: "127.0.0.1"}
	for key := range args {
		if strings.ToLower(key) != key {
			return nil, errors.New("invalid argument name")
		}
	}
	table, _ := args["table"].(string)
	write := false
	switch op {
	case "backup":
		label, _ := args["label"].(string)
		return s.xboxSnapshot(a, label)
	case "audit_log":
		return s.xboxAudit(args)
	case "query_rows":
		fields, ok := xboxColumns[table]
		if !ok {
			return nil, errors.New("unknown catalog")
		}
		args = map[string]any{"table": table, "columns": strings.Fields(fields), "limit": 60,
			"offset": max(0, xboxInt(args["offset"])), "search": args["search"]}
	case "online_players", "teleport_destinations", "quest_list", "quest_get", "character_quests":
	case "broadcast", "kick_player", "message_player":
	case "create_account", "set_account_password", "ban_account", "set_character", "give_item", "grant_spell", "teleport_character", "spawn_npc":
		if op == "create_account" {
			args["level"] = 0
		}
		if op == "set_account_password" {
			args["temporary"] = false
		}
		if op == "ban_account" && (xboxInt(args["account"]) <= 0 || args["banned"] == nil) {
			return nil, errors.New("select an account and ban state")
		}
		if op == "teleport_character" || op == "spawn_npc" {
			if v, ok := args["world"]; ok && (xboxInt(v) < 0 || xboxInt(v) > 5) {
				return nil, errors.New("use an Xbox world from 0 through 5")
			}
		}
		write = op != "spawn_npc"
	case "insert_row", "update_row", "clone_row", "delete_row":
		if table != "npcs" && table != "npcrespawn" && table != "npcloot" && table != "loottables" {
			return nil, errors.New("use the dedicated editor for that table")
		}
		if err := s.xboxCheckRow(op, table, args); err != nil {
			return nil, err
		}
		write = true
	case "quest_save":
		return s.xboxQuestSave(a, args)
	default:
		return nil, errors.New("action unavailable to the desktop manager")
	}
	raw, err := json.Marshal(args)
	if err != nil {
		return nil, err
	}
	if write {
		if _, err = s.xboxSnapshot(a, "before-"+op); err != nil {
			return nil, err
		}
		if table == "npcs" && op != "clone_row" && op != "insert_row" {
			if err := s.xboxCheckRow(op, table, args); err != nil {
				return nil, err
			}
		}
	}
	out, err := s.run(a, op, raw, r)
	if err != nil {
		return nil, err
	}
	if op == "quest_get" {
		m := out.(map[string]any)
		m["revision"] = xboxFingerprint(m)
	}
	return out, nil
}

func (s *Server) xboxCheckRow(op, table string, args map[string]any) error {
	vals, _ := args["values"].(map[string]any)
	if op == "clone_row" {
		vals, _ = args["changes"].(map[string]any)
	}
	for col := range vals {
		if col == "id" || !strings.Contains(" "+xboxColumns[table]+" ", " "+col+" ") || strings.Contains(col, " ") {
			return fmt.Errorf("cannot change %q here", col)
		}
	}
	if v, ok := vals["world"]; ok && (xboxInt(v) < 0 || xboxInt(v) > 5) {
		return errors.New("Xbox worlds are numbered 0–5")
	}
	if op == "insert_row" {
		if table == "npcs" {
			return errors.New("copy an existing NPC to preserve its model")
		}
		return nil
	}
	key, ok := args["key"].(map[string]any)
	if !ok {
		return errors.New("choose a row")
	}
	t, err := s.table(table)
	if err != nil {
		return err
	}
	current, err := getRow(s.d.DB, t, key)
	if err != nil {
		return err
	}
	expect, ok := args["expect"].(map[string]any)
	if !ok || len(expect) == 0 {
		return errors.New("reload this record before editing")
	}
	for col, v := range expect {
		if !sameValue(current[col], v) {
			return errors.New("this entry changed, refresh and try again")
		}
	}
	if table != "npcs" || op == "clone_row" {
		return nil
	}
	id := xboxInt(current["id"])
	if s.d.World == nil || s.d.World.NPCFighting(entity.EntityID(id)) {
		return errors.New("wait until this NPC finishes combat")
	}
	if _, changed := vals["npc_name"]; changed || op == "delete_row" {
		prior, _ := current["npc_name"].(string)
		if err := handlers.Quests().XboxNPCGuard(id, prior); err != nil {
			return err
		}
	}
	return nil
}
