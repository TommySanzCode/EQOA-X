# Host an Xbox community world

## Build 13b economy update

The full Windows archive is for a fresh folder. Existing operators should use the two-program update. Ask everyone to camp, stop the host with Ctrl+C, wait for shutdown, and back up the entire stopped host folder including save, identity, configuration and both programs. Replace session.exe and gameserver.exe together. Leave the seed, world data, certificates and configuration in place. Start with Start-Server.cmd. For a rollback, stop again and restore the matching folder from backup. Restoring a snapshot discards subsequent play.

An updated Xbox can still use ordinary bank services on an older listener. Auctions need the paired update. At a banker use X for Auctions. Listing uses a whole bank stack, an opening price, a buyout and 12 to 72 hours. The fee is one percent of the opening price rounded down, at least one tunar. Check the displayed whole-lot or per-unit rule and total on every purchase. Bids use the character's bank balance. Leave room for delivery. After interruption check the bank, listings and messages before submitting anything again.

This build is for private testing. Community prices, routes and stock remain dependent on the host database. The host source archive excludes player saves, identities, game media and pre-baked world files.

This is an experimental host for the original Xbox port. Two emulated consoles signed in together, formed a group and restored their characters and positions after restarting an isolated local host. Public deployment and physical Xbox operation remain unverified. Use a private development network and disposable accounts.

## Start on Windows

1. Extract the host folder to a writable local directory. Edit host.ini with a server name, welcome line and player limit. The default listen port is TCP 20744. Automatic creation of new server accounts is enabled in config.yaml. Set allow_auto_register to false if you already have established accounts and want to close registration.
2. Open Start-Server.cmd or gameserver.exe. Keep the window open. The world initializes its save on first use. It starts session.exe once the game and login services have started. One listener serves all connected consoles. Each player signs in from their Xbox.
3. Give players the address of this host and both lines of its Xbox server fingerprint through a channel they already trust. Use the LAN address for players on your home network. The host displays all candidate addresses, which may include virtual adapters. Choose the one on the same network as the consoles.
4. Local discovery uses UDP 20745. For direct connections, clients only need access to the configured TCP port. Discovery is optional. For remote players the advertised name or IPv4 address must reach that TCP listener. Network operators must arrange routing, firewall access and any required port mapping. Do not forward discovery or the private game and account ports. There is no relay, automatic router configuration or central directory.
5. Ask players to camp before shutdown. Press Ctrl+C in the host window and let the world finish saving. Avoid killing the process or powering off while the database is open.

On Linux, build the source bundle and launch ./gameserver from its output folder. Each Linux host needs its own build. The Windows archive contains Windows executables.

## Optional server invitation

Set the share_address line in host.ini to the name or IPv4 address reachable by the people you want to invite. For a different external port, append it as in play.example.org:24000. This setting changes the invitation only. When the listener starts, it writes invite/SERVERS.TXT with the chosen address, public certificate fingerprint and server name. Give that one text file to players through a trusted channel. Nothing is published automatically.

Put SERVERS.TXT next to default.xbe in the Xbox install. Combine up to 16 entries in a plain ASCII file of at most 4096 bytes. Each entry uses address|64 hexadecimal digits|display name with no spaces around the two separators. Lines beginning with # are ignored. The Xbox displays Listed, checks the supplied fingerprint on connection and still asks the player to confirm the identity. Previously saved addresses keep their original identities. A host who uses the default settings need only share the address and two fingerprint lines.

## Back up and move a world

1. Ask players to camp, stop the host with Ctrl+C and wait for the process to exit. In separate mode stop both programs.
2. Run Backup-World.cmd or ./gameserver -backup in the host folder. The tool takes the world lock before copying the database, associated journal files if present and the private server identity. It requires a previously initialized world. The ZIP under backups is private and unencrypted. Store it somewhere only the operator can access.
3. To move to another machine, install a fresh host without starting it. Drag the private archive onto Restore-World.cmd there, or use ./gameserver -restore "/path/to/backup.zip". Restore refuses an existing save folder. It accepts only recognized save files up to 64 GiB combined.
4. Bring over the old host.ini, config.yaml and optional worlds folder separately. Keep the original installation stopped. Check the two fingerprint lines after starting the new host. Keep the original installation and backup intact until players have confirmed their characters.

## What stays on the host

- save/world.db holds the world, accounts and characters. The first launch copies the clean initial.db only if the save is absent. Keep the whole save directory private, including SQLite side files.
- save/server-identity.bin holds the private server key and certificate. Back it up with the world. Losing it changes the fingerprint. Share only the two printed lines. Never send the identity file to players.
- Back up save, host.ini and config.yaml while stopped. For an upgrade, use a fresh folder, compare the example settings, and transfer the stopped server's complete save directory. Keep the old installation until the upgraded world is accepted.
- The PC owner can see game data and receives the credentials used on this server. Never reuse passwords. A saved fingerprint identifies that server on subsequent visits. It does not indicate that the host is trustworthy.
- Internal authentication and gameplay use 127.0.0.1 on TCP 9735 and UDP 10070. Keep these services private. The Xbox listener translates player actions into independent sessions with the community world. It uses TLS and a per-installation certificate. The code has had no independent security review. Do not advertise this as a production service.

## Choosing files

The operator bundle includes the disc owner's locally prepared worlds directory. Keep these derived data files private. The smaller community bundle leaves those tables out. Its world can use upstream fallback rules for ground, weather, reach and swing timing. These fallbacks can change gameplay. Community operators can generate their own tables using the source bundle and their own Frontiers image. The source bundle includes editable program sources, build scripts, settings and notices. It omits private game conversions, the seed database, credentials and live player data.

The included server uses the community reconstruction. It cannot restore the original official service or original characters. The selected server and its database determine which quests, creatures, rules and character records are available. Use matching versions of the Xbox and host packages.

For separate operation, Start-World.ps1 runs the private game process with -world-only. Start-Session.ps1 runs the shared console listener. The standard launcher manages both. Do not launch both modes together.
