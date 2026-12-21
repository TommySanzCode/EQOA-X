// SPDX-License-Identifier: AGPL-3.0-or-later
// Offline operator commands. Only known save files are copied, never
// binaries or paths nominated by an archive.
package main

import (
	"archive/zip"
	"fmt"
	"io"
	"log"
	"os"
	"path/filepath"
	"time"
)

const worldDB = "world.db"
const xboxIdentity = "server-identity.bin"

func xboxMaintenance(backup bool, restore string) bool {
	if !backup && restore == "" {
		return false
	}
	if backup && restore != "" {
		log.Fatal("Choose one maintenance command.")
	}
	if restore != "" {
		path, err := filepath.Abs(restore)
		if err != nil {
			log.Fatal(err)
		}
		xboxHome()
		if err = xboxRestore(path); err != nil {
			log.Fatal("Restore stopped. ", err)
		}
		fmt.Println("Restored the world and its server identity. Copy your host settings before starting it.")
	} else {
		xboxHome()
		path, err := xboxBackup()
		if err != nil {
			log.Fatal("Backup stopped. ", err)
		}
		fmt.Println("Private backup:", path)
		fmt.Println("Contains player accounts and the server's private key. Keep it offline and private.")
	}
	return true
}

func saveFiles() []string {
	// SQLite reconstructs its shared-memory index from a WAL. A journal, if
	// left by an interrupted transaction, must stay beside the database.
	return []string{worldDB, worldDB + "-wal", worldDB + "-journal", xboxIdentity}
}

func writeSnapshot(dst io.Writer) error {
	out := zip.NewWriter(dst)
	for _, name := range saveFiles() {
		src := filepath.Join("save", name)
		info, err := os.Lstat(src)
		if os.IsNotExist(err) && name != worldDB && name != xboxIdentity {
			continue
		}
		if err != nil {
			return fmt.Errorf("cannot include %s: %w", name, err)
		}
		if !info.Mode().IsRegular() || (info.Size() == 0 && (name == worldDB || name == xboxIdentity)) {
			return fmt.Errorf("invalid file %s", src)
		}
		part, err := out.CreateHeader(&zip.FileHeader{Name: name, Method: zip.Deflate, Modified: info.ModTime()})
		if err != nil {
			return err
		}
		file, err := os.Open(src)
		if err != nil {
			return err
		}
		n, err := io.Copy(part, file)
		file.Close()
		if err != nil {
			return err
		}
		if n != info.Size() {
			return fmt.Errorf("%s changed while copying", src)
		}
	}
	return out.Close()
}

func xboxBackup() (string, error) {
	lock, err := os.OpenFile(filepath.Join("save", "world.lock"), os.O_CREATE|os.O_RDWR, 0600)
	if err != nil {
		return "", fmt.Errorf("start a world before backing it up: %w", err)
	}
	defer lock.Close()
	if err = xboxLock(lock); err != nil {
		return "", fmt.Errorf("stop the server before backing up: %w", err)
	}
	if err = os.MkdirAll("backups", 0700); err != nil {
		return "", err
	}
	temp, err := os.CreateTemp("backups", "frontiers-*.part")
	if err != nil {
		return "", err
	}
	defer os.Remove(temp.Name())
	defer temp.Close()
	if err = writeSnapshot(temp); err != nil {
		return "", err
	}
	if err = temp.Sync(); err != nil {
		return "", err
	}
	if err = temp.Close(); err != nil {
		return "", err
	}
	name := filepath.Join("backups", time.Now().UTC().Format("Frontiers-20060102-150405.000000000Z.zip"))
	if _, err = os.Lstat(name); !os.IsNotExist(err) {
		return "", fmt.Errorf("backup name is already in use")
	}
	if err = os.Rename(temp.Name(), name); err != nil {
		return "", err
	}
	return name, nil
}

func copySnapshot(part *zip.File, dst string) error {
	input, err := part.Open()
	if err != nil {
		return err
	}
	defer input.Close()
	output, err := os.OpenFile(dst, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	if err != nil {
		return err
	}
	defer output.Close()
	n, err := io.Copy(output, input)
	if err != nil {
		return err
	}
	if uint64(n) != part.UncompressedSize64 {
		return fmt.Errorf("truncated save file")
	}
	if err = output.Sync(); err != nil {
		return err
	}
	return output.Close()
}

func xboxRestore(name string) error {
	// Use a fresh installation so a restore can never merge or overwrite
	// someone's current save or substitute a different server identity.
	if _, err := os.Lstat("save"); !os.IsNotExist(err) {
		return fmt.Errorf("a save folder already exists. Use an unstarted host in a different folder")
	}
	src, err := zip.OpenReader(name)
	if err != nil {
		return err
	}
	defer src.Close()
	known := make(map[string]bool)
	for _, key := range saveFiles() {
		known[key] = true
	}
	parts := make(map[string]*zip.File)
	var total uint64
	for _, p := range src.File {
		if !known[p.Name] || parts[p.Name] != nil || !p.Mode().IsRegular() {
			return fmt.Errorf("unexpected or duplicate backup entry")
		}
		if p.UncompressedSize64 > 64<<30 || total+p.UncompressedSize64 > 64<<30 {
			return fmt.Errorf("backup exceeds the 64 GiB restore limit")
		}
		total += p.UncompressedSize64
		parts[p.Name] = p
	}
	db, key := parts[worldDB], parts[xboxIdentity]
	if db == nil || db.UncompressedSize64 < 100 || key == nil || key.UncompressedSize64 < 8 || key.UncompressedSize64 > 32768 {
		return fmt.Errorf("missing or incomplete world or identity file")
	}
	scratch, err := os.MkdirTemp(".", "restore-")
	if err != nil {
		return err
	}
	defer os.RemoveAll(scratch)
	for _, key := range saveFiles() {
		part := parts[key]
		if part == nil {
			continue
		}
		if err = copySnapshot(part, filepath.Join(scratch, key)); err != nil {
			return err
		}
	}
	in, err := os.Open(filepath.Join(scratch, worldDB))
	if err != nil {
		return err
	}
	var head [16]byte
	_, err = io.ReadFull(in, head[:])
	in.Close()
	if err != nil || string(head[:]) != "SQLite format 3\x00" {
		return fmt.Errorf("unrecognized world database")
	}
	if _, err = os.Lstat("save"); !os.IsNotExist(err) {
		return fmt.Errorf("save folder appeared during restore")
	}
	return os.Rename(scratch, "save")
}
