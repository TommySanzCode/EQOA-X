# Managing an EQOA-X world

Start a profile in the Windows server manager and open **Game master**. Use a duplicate profile to try edits. Only one profile should run at a time. The console connects to the specific world the manager started. Stop that world before switching to another profile.

## Players

- **Online players** shows a snapshot of connected characters. Refresh to update positions, send a private message, broadcast a notice, or kick a player. Kicking ends the session and allows a later login.
- **Accounts** creates ordinary player accounts, resets a password, disconnects an account or changes its ban status. Use a password unique to this world. A ban applies to one account ID. The manager does not ban the shared network address.
- **Characters** can change level, carried tunar, bank tunar and the location saved for a character. Restore health and power only works for a living character in the game. A stored value can appear the next time the character signs in, particularly for bank changes.
- **Items**, **Spells** and **Travel points** let you search for a target first. Select an entry and specify the character. You can also start from the character and specify the item, spell or destination. Prefer numeric IDs where names overlap. World numbers 0 through 5 refer to the six disc maps.

## World editing

- **NPCs & spawns** edits a persistent spawn. Copy a compatible creature to add a permanent spawn with a known model. Temporary spawns end on a cold restart. Wait for combat to end before replacing a live creature. The server checks quest dependencies before a rename or removal. Keep item sources and travel destinations reachable for older quest versions.
- **Respawn timing** takes a spawn ID. Changes apply when that creature next respawns.
- **Loot tables** set item weights and eligible levels. **Creature loot** connects a named creature to a table with a percent chance and a roll count. Changes affect future rolls. Creatures or corpses with drops already chosen keep them.
- **Quests** opens the quest, its dialogue, conditions, ordered steps and travel unlocks. Keep new work disabled until ready. A disabled quest is unavailable for new offers. When editing an existing quest, saving a disabled revision also pauses new offers. Use precise NPC names and numeric item IDs. For a loot step, a fractional chance of 0.5 means half the rolls. The community server treats 0 as guaranteed.
- Save a revision to write the definition and its ordered steps in one transaction. The manager refuses a stale revision. Reopen the quest if it changed elsewhere. New offers use the new definition, while an active run keeps its previous one. Existing completions and rewards stay recorded. The activity log records publications and backup locations. Client hints compiled from disc or starter data can differ from a customized world.

## Backup and access

Important edits first make a consistent SQLite snapshot under the current profile’s `backups` folder. A failed snapshot blocks the edit. Each snapshot can take tens of megabytes. Keep enough free space and review old snapshots. Store these files privately because they contain accounts and saves. A live database snapshot covers committed database records. It does not include the server identity, settings or unsaved player state. For a move between computers, save and stop the world, then make a complete private backup.

Review **Activity log** to find a snapshot before a change. Stop the host and restore the snapshot into another profile. Check the restored copy before using it. Reverting an entire database also reverts later character progress.

The desktop launches the server with a fresh private control key. Only a restricted set of authenticated operations is served on IPv4 loopback. The regular community web panel remains disabled. Keep the Windows account private. Players need only the Xbox connection address and public server fingerprint. Never send them an identity file, key, database or backup.

## Developer checks

Run the following command from the project root, using a directory with matching `gameserver.exe` and `session.exe`, plus a clean, uncompressed community starter database. The test creates a temporary profile, binds only loopback and uses TCP 29735 and 30744 plus UDP 30070. Leave those ports free.

```powershell
python -B xbox/manager/gm_test.py "C:\EQX\payload" "C:\EQX\initial.db" --full
```

The full check exercises owner authentication, catalog reads, backups, account bans, NPC and loot changes, quest revisions, stale-row rejection, the activity log, desktop form construction, and graceful shutdown. It creates no account outside the temporary profile. Actual Xbox updates and gameplay need separate console checks.
