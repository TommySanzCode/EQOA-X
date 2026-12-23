# EQOA-X Server 0.15.1

Host a community world from one Windows PC. Players connect from their original Xbox. The Windows manager keeps the world and the Xbox listener together.

## Upgrading an existing world

In your previous manager, use **Stop & save**, then **Back up** before opening this version. Keep the backup outside the profile. Use one manager at a time. Reopen the existing profile to preserve accounts, characters and the server identity. Content fixes are recorded once per database. A profile created with the December 17 starter retains that world and its progress. New profiles use the December 19 starter by default. The newer holiday content requires that seed. Never overwrite a save with a starter database.

## Start a game

1. Open **EQOA-X-Server.exe** on 64-bit Windows 10 or 11. The first launch fetches the [community database](https://github.com/DabDavis/eqoa-server/releases/tag/open-db-20261219). It verifies both the compressed and expanded files. If offline, open **Profiles & backups** and select the matching `eqoa-open-20261219.db.gz` or its uncompressed database. Keep the local copy to create more profiles offline.
2. The first profile is called **Frontiers**. Open **Settings** to set the welcome message, player limit, name and account registration. Save changes and click **Start server**. Wait until **Running** appears.
3. On the Xbox, pick the server on your local network. If discovery is unavailable, use the host's LAN IPv4 address and TCP port (default 20744). Match the two fingerprint lines with the host on first connection. Use a different password for each community server.
4. If registration is on, a new name and password create a new account. The host can turn registration off on the next start. Closing the manager asks to stop the world. Use **Stop & save** and wait for **Stopped** before powering off.

The server uses TCP 20744 and optional UDP 20745 for local discovery. The desktop manager uses private loopback TCP 29735 and UDP 30070 and a local management connection. Leave those private. Use a trusted LAN for testing. A port conflict leaves the other process alone. If your old server is running, stop it before switching.

## Using merchant dice

In Inventory, highlight **dice** and press **X**. The server rolls two six-sided dice and sends the same pair to you and nearby players. You keep the item for future rolls and quest turn-ins. The separate **Rolling Dice** item still rolls once from 0 to 100. Wait two seconds between item rolls. For a single die, type `/roll 6`.

## Choosing the rules

Select a profile and open **Settings**. Click **Save settings** or press Ctrl+S. Changes apply at the next start. If the world is running, let players camp, click **Stop & save**, then **Start server**. A rule change on the same profile keeps the server identity.

| Section | What you can change |
| --- | --- |
| Server & network | Name, welcome message, registration, player limit, network address and LAN discovery. |
| Character creation | Additional races, Totemcaller, skin tones and tattoos, class restrictions, character limit, Froglok dialogue, heirlooms, starting level, tunar and spells. |
| Quality of life | Hold Start for a map, map pins, server UI restrictions, welcome guide, jumping, coach ledgers, travel, target information and overhead quest markers. |
| Progression | Quest and town XP, death penalty, combat mastery, Heirloom Marks and epic ability swaps. |
| Inventory & trade | Pack and bank capacity, shared banking, postage, capes, standing auctions and Ascended crafting. |
| World & combat | Weather, voluntary PvP, hostility, critical hits, equipment wear, power costs, pet healing, mercenaries and familiars. |

For extra races, turn on **Additional playable races**. The starter world offers 23 more choices after the original rows, including Froglok, Hill Giant, Kerran and Wisp. **All classes for every race** separately opens all 15 original classes. Some combinations lack a starting quest line.

**Totemcaller** requires **Additional playable races** and a world with the corresponding class definition. The starter world offers it to the community races. You can leave the original class restrictions in place. This community class uses elemental totems and has its own spells. Keep these options enabled for worlds with Totemcaller characters.

**Skin tones for original races** and **Face tattoos for original races** work independently on all ten original races. Barbarians can wear Bands or Crest, adapted from the disc's painted faces. The other nine races have two new Xbox designs, Twin Marks and Chevron. Both male and female characters can use them. Leave the default for the original look, or choose Off to remove the marks. Change appearance at character creation or in the selection screen's customization options. Install the updated Xbox client as well as the manager.

### Map and compass

**Settings → Quality of life → Hold Start to open the map** is enabled for new profiles. Enable it explicitly on an older profile. Tap Start for the regular menu or hold it for half a second in the world to go straight to the map. The normal menu route remains available when the shortcut is off. Characters with the original-interface map lock keep that restriction.

Turn on **Show quest markers on the map** and leave **Restrict server UI extras** off for quest pins. Overhead quest markers use their own control. The server filters eligible quests. Click the right stick to cycle marker filters, use White and Black to select a marker, then press Y for details.

Pan with the left stick or D-pad. The triggers zoom and clicking the left stick recenters. Use **A** to set or clear a personal waypoint and **B** to return to the game. Follow the diamond on the compass. Back finds the waypoint on the map. Use X to share with your group. Each character can keep a personal waypoint in each world.

For creature inspection, leave **Restrict server UI extras** off and enable **Creature details and loot**. Restrictions suppress the server's extra offers and leave individual preferences saved. Some aids also depend on Xbox controls and content in the world. With jumping enabled, hold Back and click the left stick.

Choose a shared or personal bank before creating characters. The manager locks that switch when character or bank data exists to avoid hiding saved balances. Back up before changing rules that add rewards, recipes or travel rights. Switching a rule off later may leave things a player has earned.

## Managing a world

- **Settings** changes take effect on next start. Starting money, level and spells affect new characters. Quest XP applies to eligible one-time quests. For example, 200 doubles that XP. Death loss is a percentage of carried tunar. Defaults follow the community server.
- **Game master tools** is available while running. You can search accounts, inspect connected characters, kick or ban players, grant items and spells, teleport, make world edits and review the activity log. Check the result after each edit. Some changes take effect at sign-in or the next roll. Existing loot rolls remain intact.
- **Quests** keep the version that a character accepted. Edit an existing quest to publish a new revision. Each active character keeps their previous steps, dialogue and rewards. Repeat runs use the latest version. Shared game objects can still change. Avoid removing an NPC or item that older quests depend on. Check the effect of an edit in a test profile first.
- **Import ISO** is optional. Stop the profile, select a personal North American Frontiers ISO (SLUS_207.44 version 1.02), and wait for the import to verify. This adds terrain, combat and weather data for the six original worlds and builds twelve community worlds from the same disc. The game folder for Xbox is made with the separate converter.
- **Open data folder** shows the private files in `%LOCALAPPDATA%\EQOA-X\Server`. Only one profile can run at a time. Each keeps its own world, settings, identity, snapshots and characters. Copying a profile creates a new identity and limits connections to this PC until its host settings are changed.
- **Import host folder** copies a stopped Xbox server into a new profile. Bring the complete host including its save folder. After importing, check network settings and verify the identity before inviting players.

## Back up and restore

Before using a separate database maintenance tool, save the world and keep a complete backup. For example, a server restart can record links to new Ascended loot. The older loot script's undo then leaves the linked items in the database. To return to the exact pre-change state, restore the full backup as a separate profile and check it before allowing players to join. A restore returns all progress to the backup time.

**Back up now** creates a private ZIP containing the saved world, identity, settings and any imported world tables. A running world uses a consistent database snapshot. For the latest character positions, camp and stop the world before the backup. Store backups in a private location. They are unencrypted and contain account data and a private key.

If **Server identity changed** appears on the Xbox, check that you chose the right profile. If you deliberately replaced it with a new world, press B for the server list, select the old address, then Y and A to forget the bookmark. Refresh with X, reconnect and match both fingerprint lines with the manager. Cancel if they differ or if the change was unexpected.

**Restore ZIP** restores to a new profile. The original remains available. A legacy save-only archive may need its network settings and local data restored separately. **From GM snapshot** creates a private test copy from a database backup in the selected profile's backups folder, using current settings and local world tables. A snapshot can roll back progress made after it was taken. Check available storage regularly. Snapshots and backups can be large.

## Build the Windows app

The server-only archive contains the selected upstream Go and Rust sources, notices, Xbox overlays, management app and build scripts. Use a short path. Work from the directory containing `manager`, `host` and `server`. This is the `xbox` directory in the full project. For a full project checkout, first run `python -B fetch_sources.py` and `python -B server/prepare.py --fetch --sources` there. Skip these two commands in the standalone archive.

Use 64-bit Python 3.12 with Tk, Go 1.27.5, rustup with stable-x86_64-pc-windows-gnu and MinGW-w64 on PATH. Run in Windows PowerShell.

~~~powershell
python -m pip install PyInstaller==6.18.0 PyYAML==6.0.3
rustup toolchain install stable-x86_64-pc-windows-gnu
python -B manager/package_manager.py
~~~

The first build fetches third-party dependencies. Use `--offline` only with all dependencies cached. The program is written to `dist/release-0.15.1/EQOA-X-Server.exe`. The temporary payload is in `dist/work-0.15.1/payload`. No operator ISO, world database, identities or live configuration are needed to build.

For an isolated test, use a fresh report file. This starts a disposable loopback world and verifies restore and restart. Ports 9735, 10070 and 33744 must be free during this check. Supply `--offline-seed PATH` for the verified starter if offline.

~~~powershell
$app = Resolve-Path .\dist\release-0.15.1\EQOA-X-Server.exe
Start-Process -FilePath $app -ArgumentList '--verify check.json' -Wait -PassThru -WindowStyle Hidden
Get-Content check.json
~~~

See [source credits](../SOURCES.md) and the included notices. EQOA-X is a community project. The original live service and its characters are unavailable. The management code and Xbox server additions are provided under AGPL-3.0-or-later. Keep the corresponding source available to your players.
