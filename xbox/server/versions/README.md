# Quest revisions

The server keeps a quest's original ID for prerequisites, journal entries,
reward claims and completion counts. A published edit changes the version
offered to the next player. A player already on the quest can finish the
previous version, even after logging out or restarting the server. A stale
offer asks the player to speak to the giver again. An open reward prompt
still uses the player's accepted version.

Normal repeat runs use the newest version. If the game saved a checkpoint
when a player abandoned a paid step, resuming uses that checkpoint's
version and choices. The ordinary rules for unpaid restarts and explicit
GM resets still apply.

## Storage and recovery

On first startup the server snapshots the definitions present in the
profile's database. Existing progress is associated with those definitions.
It cannot recover a definition that was overwritten before that first run.
Back up the **entire profile** before migrating or restoring a world.

* `xbox_quest_definitions` stores immutable quest bodies and SHA-256 digests.
* `xbox_quest_heads` points to the newest published version of each quest.
* `xbox_quest_runs` associates a character and quest with a specific version.
  SQLite triggers maintain that association with the character's progress.

Unchanged definitions reuse their revision. A catalog reload validates the
older definitions needed by saved rows before committing the new heads.
If this fails, fix the reported data or restore a backup and reload. A
saved edit may already be in the authoring tables even if its publication
failed. Never remove the history tables to resolve an error.

Snapshots cover quest data, including events, target names, costs, options,
rewards and unlocks. NPCs, item and spell templates, scripts, encounter
rules and travel routes remain shared world resources. The desktop editor
blocks removing a pinned spawn or the last named target for a quest. Keep
other referenced objects and scripts compatible with existing players.
The server retains older versions. Their storage grows with edits.

## Reproducing the checks

Use the prepared server checkout with its upstream Go test fixtures and
cached dependencies. From the project root, run

```powershell
python -B xbox/server/versions/check.py --offline
python -B xbox/server/versions/check.py --offline --seed
```

The second command also validates the prepared community starter database,
copies it to a temporary directory and checks every definition across
reload and serialization. Both commands use isolated SQLite fixtures.
Pass `--run` with a Go test pattern to add selected upstream handler tests.

`build_world.py` calls `versions.apply` to generate the handler overlay.
It checks the expected count of each source edit against the pinned
upstream version. Review changed hooks when updating the server checkout.
