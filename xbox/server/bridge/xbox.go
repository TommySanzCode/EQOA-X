// SPDX-License-Identifier: AGPL-3.0-or-later
// Compiled into the open world server using a Go source overlay.
package main

import (
	"bufio"
	"fmt"
	"io"
	"log"
	"net"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"time"

	"github.com/eqoa/server/internal/config"
)

// Run relative to the installation, including when launched by a shortcut.
func xboxHome() {
	exe, err := os.Executable()
	if err != nil {
		log.Fatal(err)
	}
	if os.Getenv("EQOAX_MANAGED") != "1" {
		if err := os.Chdir(filepath.Dir(exe)); err != nil {
			log.Fatal(err)
		}
	}
	if _, err := os.Stat("config.yaml"); err != nil {
		log.Fatal("Missing config.yaml beside the server program: ", err)
	}
}

func xboxPrepare(c *config.Config) *os.File {
	// The console listener is the only public entry point. Do not let the
	// upstream defaults accidentally expose the game or account services.
	gamePort, authPort := 10070, 9735
	if os.Getenv("EQOAX_MANAGED") == "1" && os.Getenv("EQOAX_ISOLATED") == "1" {
		gamePort, authPort = 30070, 29735
	}
	if c.Server.BindAddress != "127.0.0.1" || c.Server.ServerIP != "127.0.0.1" ||
		int(c.Server.GamePort) != gamePort || int(c.Server.AuthPort) != authPort ||
		c.Server.PatchPort != 0 || c.Server.AccountPort != 0 ||
		c.Patch.WorldsUDPPort != 0 || c.GM.Port != 0 ||
		filepath.ToSlash(c.Server.DBPath) != "save/world.db" {
		log.Fatal("Restore the private listener and save paths in config.yaml. Use host.ini for Xbox addresses and ports.")
	}
	if err := os.MkdirAll("save", 0700); err != nil {
		log.Fatal(err)
	}
	lock, err := os.OpenFile("save/world.lock", os.O_CREATE|os.O_RDWR, 0600)
	if err != nil {
		log.Fatal(err)
	}
	if err := xboxLock(lock); err != nil {
		log.Fatal("World is already running or save lock failed: ", err)
	}
	const dst = "save/world.db"
	if info, err := os.Stat(dst); os.IsNotExist(err) {
		// A simultaneous first start cannot overwrite a world already in use.
		if err := xboxSeed(dst); err != nil {
			log.Fatal("Cannot initialize the world: ", err)
		}
	} else if err != nil || !info.Mode().IsRegular() || info.Size() == 0 {
		log.Fatal("Cannot read save/world.db. Check the directory or restore the world from a backup.")
	}
	log.Println("Accounts and characters are stored in save/world.db")
	return lock
}

func xboxSeed(dst string) error {
	in, err := os.Open("initial.db")
	if err != nil {
		return err
	}
	defer in.Close()
	tmp, err := os.CreateTemp("save", "world-*.new")
	if err != nil {
		return err
	}
	name := tmp.Name()
	defer os.Remove(name)
	defer tmp.Close()
	n, err := io.Copy(tmp, in)
	if err != nil {
		return err
	}
	if n == 0 {
		return fmt.Errorf("empty initial.db")
	}
	if err = tmp.Sync(); err != nil {
		return err
	}
	if err = tmp.Close(); err != nil {
		return err
	}
	// The file lock above protects the initialization on local filesystems.
	if _, err = os.Lstat(dst); !os.IsNotExist(err) {
		return fmt.Errorf("%s already exists or is inaccessible", dst)
	}
	return os.Rename(name, dst)
}

// Activate the public service only after the world has initialized and
// bound its internal ports. The child observes EOF if its parent disappears.
func xboxStart(shutdown chan<- os.Signal) func() {
	name := "session"
	if runtime.GOOS == "windows" {
		name += ".exe"
	}
	exe, err := os.Executable()
	if err != nil {
		log.Fatal(err)
	}
	cmd := exec.Command(filepath.Join(filepath.Dir(exe), name), "--managed")
	cmd.Stdout, cmd.Stderr = os.Stdout, os.Stderr
	control, err := cmd.StdinPipe()
	if err != nil {
		log.Fatal(err)
	}
	if err = cmd.Start(); err != nil {
		log.Fatal("Xbox listener could not start: ", err)
	}
	done := make(chan struct{})
	go func() {
		err := cmd.Wait()
		if err != nil {
			log.Print("Xbox listener ended: ", err)
		}
		close(done)
		select {
		case shutdown <- os.Interrupt:
		default:
		}
	}()
	fmt.Println("\nXbox community world. Use Ctrl+C to save and stop.")
	if addresses, err := net.InterfaceAddrs(); err == nil {
		for _, address := range addresses {
			if a, ok := address.(*net.IPNet); ok && a.IP.To4() != nil && !a.IP.IsLoopback() && !a.IP.IsLinkLocalUnicast() {
				fmt.Printf("Local address: %s\n", a.IP)
			}
		}
	}
	return func() {
		control.Close()
		select {
		case <-done:
		case <-time.After(5 * time.Second):
			// Only the managed listener is stopped here. The world owns saves.
			_ = cmd.Process.Kill()
			<-done
		}
	}
}

// A pipe from the local manager is a fallback when HTTP is unavailable.
// Closing the pipe during manager exit also requests a full save.
func xboxWatchOwner(shutdown chan<- os.Signal) {
	if os.Getenv("EQOAX_MANAGED") != "1" {
		return
	}
	go func() {
		in := bufio.NewScanner(os.Stdin)
		for in.Scan() {
			if in.Text() == "stop" {
				break
			}
		}
		select {
		case shutdown <- os.Interrupt:
		default:
		}
	}()
}
