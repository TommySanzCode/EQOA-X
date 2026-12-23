# Original Xbox to community host

## 0.15.x session extensions

The Xbox may report its installed community world numbers and checksums with request 62 before character selection. The host sends the matching list to the world. Six base worlds remain available without a report. Use the matching manager and client to access the additional regions.

In the world, request 60 carries the little-endian words `0x5842140d, 0`. An opted-in session can answer the current dialogue by its identifier with 61, inspect an item with 63, request equipment totals with 64, or target a party member with 65. The listener checks selection state before acting on a party request. The earlier counter protocol remains in use.

## Optional controller, map and arena messages

In field rules (191), bit 28 disables automatic rotations and bit 27 offers single-action Quick Chat shortcuts in unused ability slots. The host derives these from the world's Auto-Cast and Spell Bars policy. An original-rules character lock disables both. These are presentation settings. No new spell, input sequence, server inventory slot or special chat command is created.

World request 40 with two little-endian words, 2 and `0x58421501`, subscribes the open service map to spell vendor classes. Use `0x58421500` to unsubscribe. The host sends 231 only on change. Each row is a pair of 32-bit words for actor ID and class (0 through 15, or 255 for mixed stock). An empty payload clears the list. Quest locations, progress and map policy still use the existing rules.

In world 20, request 40 with words 3 and `0x58421500 | mask` advertises prepared local media. Bit 0 means the arena song. Bit 1 means the finale. With no files the client sends no request. Event 232 carries two 32-bit words, the current song flag and a nonzero finale instance to start once, or zero. It never contains a filename or URL. Older hosts ignore both requests. Neither message replaces camera readiness or changes the server's encounter timer.

## Build 0.14.10 · Counter snapshots

After world entry, request 59 carries two little-endian words `0x5842140c, 0`. The 14j listener ignores it. The 0.14.10 listener only changes commerce framing for connections that opt in. No change to the Go world, discovery, login, account files or save format is required.

| Legacy | Opted in | Meaning |
| --- | --- | --- |
| 107 | 216 | Inventory, including the merchant's sale prices |
| 119 | 217 | Shop stock |
| 123 | 218 | Bank items |

Each new payload contains a nonzero 32-bit serial, then N existing 240-byte Gear records, then N unsigned flag bytes in matching order. N is (payload bytes minus 4) divided by 241, with zero remainder and at most 256 rows. Bit values 1, 2, 4 and 8 mean a nonzero raw stack limit, a prepared slot, no-trade and the live miscellaneous classification. A legacy replacement clears the corresponding serial. The independent quick-slot report 192 and bank money request 26 keep their existing layouts.

For negotiated item operations 19, 20, 24 and 25 the five words are the original row or key, quantity, source serial, merchant or banker ID, and explicit sale confirmation (zero or one). Buying uses a zero-based stock row. Selling and depositing use a bag key. Withdrawal uses a bank key. Only a confirmed sale sets the final word. The listener rechecks the source and actual item flags, and consumes an accepted serial. Local refusal produces sound cue 10 and a notice. The Xbox keeps the old eight-byte item orders on legacy hosts and always asks before a sale there. The world receives the original item operations.

Guild roster 139, invitations 140 and display words 141 are unchanged. A refusal word has no request ID. The client observes the roster for actual changes and never infers a successful promotion solely from a reply.

## Build 14j · Settings, resurrection and loot

The report dialect remains 14i. The following two independent requests are sent after world entry. Older listeners ignore them. Earlier clients keep the existing loot and prompt layouts.

* Command 57 carries the words 0x5842140a and settings flags. The low two bits encode Off as 0, High as 1 and Medium as 2. Bit 2 hides faction lines and bit 3 hides loot messages. Bit 4 marks first entry. The listener forwards changes using 0x00C9 and 0x00CA. A world offering 0x7E60 can receive the preference. Reply 214 returns one word, zero for unavailable or the forwarded tier plus one. This records forwarding. There is no remote acknowledgement for the optional tier. The older 0x0045 on/off notice remains separate.
* Command 58 carries 0x5842140b followed by zero. With it, reply 170 for summon or resurrection appends the remaining milliseconds to the existing 60-byte message. The paired world allows 120 seconds for resurrection. Ordinary summons retain 60 seconds. A repeated resurrection question after a world dump gets a fresh answer ID and the old deadline. A second death cancels the pending answer. Only a world dump restores control.
* For these clients 215 replaces 120 with a nonzero 32-bit revision followed by the same bounded array of 240-byte loot items. A replacement advances the revision even when every slot number repeats. Requests 18 and 23 echo it in the second word while looting. On request 41, operation 8 with subcommand 3 or 4, an extra fifth word carries that revision for assignment or abandonment. The listener rejects stale requests before sending a world action. Other team commands still use four words.
* Loot refusal 0x0085 maps reasons 1 through 3 to disc words 673 through 675. A full-pack refusal releases the waiting control while leaving inventory updates to the world. Death closes the current corpse and blocks stale movement, interaction and commerce requests.

## Build 14i appearance data and player directory

The optional 55 request still begins with 0x58421408. A second word of 0x58421409 enables the following three replies. Commands 3 and 56, the original player rows and ordinary disc options keep their 14h layouts.

* 211 starts with the roster stamp. Up to 512 regions follow. Each is a 28-byte part and a 32-bit model. A part is two little-endian words for the material bit mask and value, then four bytes for kind, rectangle count, slot and race, then four padded rectangles with four byte coordinates each. Kind 2 means color and 3 means texture or the Wisp attachment. A zero count covers the material. The creation screen supplies the selected value.
* 212 replaces the current appearance list with up to 204 entries. Each 264-byte record contains a 32-byte name, model and part count as words, then eight part slots. Both name and model must match.
* 213 replaces the optional cape list. Each row has four words for scope, ID, style (1 through 5) and RGBA. Scope zero uses the character list ID. Scope one uses this viewer's actor ID. Empty updates clear the prior list. The world must offer capes first.

Report greeting 15 carries the 14i label. Bit 31 indicates that revision. Report action 45 changes search sorting using the current serial. The paired listener and Go world both read `FRONTIERS_PLAYER_SEARCH=s2` at startup. Only in this mode the Go overlay registers 0x1503 and 0x1504 for participation and 0x1502 for the four-byte filter. The world returns 0x1501 reset and 0x1500 result rows using the normal group eligibility rules. The direction distinguishes the overlapping duel codes. This is an optional community protocol. Independent S2 hosts may implement different extensions.

## Build 14h optional character creation, dyes and directory

The existing protocol version stays in place. A 14h Xbox sends roster command 51 as before and command 55 with two little-endian words (0x58421408 and zero). After 197, an offering host can send the following two frames. Discard stale roster stamps. Repeat both requests after a replacement roster. If appearance options arrive later the host issues a new pair.

* 208 carries the roster stamp, the all-classes flag and up to 54 race entries of 316 bytes. Each has six words for race, base race, city, class mask and two bodies, seven signed bonuses, a 32-byte name and 232-byte description.
* 209 carries the stamp and up to 768 choices of 72 bytes. Each contains eight words for race, sex, row, step, type, value, scale in thousandths and preview, then a 40-byte label. A body preview word contains 0xff000000 plus a low byte of applicable row bits. Colour samples use RGB or 0xffffffff for no sample. A slider is omitted if it cannot fit in full.
* 56 carries the existing 84-byte creation form plus a roster stamp and eight step numbers. 0xffffffff leaves a row unspecified. The host checks the current roster, race, sex, city, class, stat budget, name, row indices and selected body before forwarding community options. Disc forms still use command 3. No change to save schema or world defaults.

Report command 54 action 15 retains the 14g words with note 14h. Feature bit 30 adds frame 210 for clothing-based pets, using the same 24-byte records as 206. Each table replaces the preceding table of its type, including an empty reset. Context 207 kind 3 previews clothing dyes. Other contexts and 206 keep their 14g meanings. Action 44 with the displayed detail revision returns from directory page 22 to current results. A directory reset invalidates the pending invite. S2 search remains an explicit operator choice and is disabled for the competing duel offer.

## Build 14g · optional presentation and group actions

Action 54 operation 15 keeps all three 14f magic words and sends the ASCII note `14g`. The listener returns option bit 29 only on that handshake. All additional records are little endian. Earlier clients retain the 14f list format or their earlier negotiated feature set.

- Reply 206 replaces the whole pet color table. Each of at most 255 records contains six u32 values for entity, model, two RGBA areas and the low and high halves of the area-two material mask. Empty clears the set. Clothing-rule layouts are excluded.
- Reply 207 precedes the corresponding picker page. Ten u32 words carry page revision, offer token, target kind, relative slot mask and six context words. A pet (1) uses the same six words as a 206 row. An aura (2) uses source, kind, nodes and three reserved words. Bits 0 to 3 correspond to aura slots 9 to 12. A zero kind leaves the existing character path in effect. Match both revision and token. No new apply command.
- Report 15 still numbers mercenary slots from zero. Operation 42 with current page revision advances through the available Overview, Build and Stats pages. Fields outside the current page and all Stats fields are read-only. Edits continue to carry the hire name and generation.
- Operation 43 on current report 22 uses the selected S2 record retained by the listener. It sends 0x0625 with the returned ID and name for an eligible selection. Missing ID, self, stale page and existing members are excluded. World rules decide group permissions. This requires the existing S2 opt-in and a world without the overlapping duel opcodes.
- Walk and camera use even VITimer counts. Cast, swing and effect wait comparisons use the journal rate. Network timers and ability cooldowns retain their wall-clock units.

## Build 14f · compatibility and dialogue

Keep action 54, operation 15, v = `0x58421404`, p = `0x58421405`. A 14f client sends q = `0x58421406`. Reply 200 bit 28 identifies the new listener. Older clients retain earlier request formats. The Go world protocol is unchanged.

- Host 205 carries a four-byte target ID when a local in-range swing emits its effect. Only negotiated clients receive this event. It is independent of damage, instant spells and visual slot reuse.
- Dialogue frames 110 and 204 keep their original sizes. Text is measured after conversion to the console font. A 14f listener splits oversized text at a nearby word boundary when possible. Up to ten leading notices and a final page are emitted. Only the last page carries the answer ID and options. A choice over 207 bytes is also printed in full in the question body with a numbered label. The 14f waiting pool holds 151,392 bytes. Whole conversations are still bounded.
- Bank money action 26 allows five little-endian words for 14f clients with a bank stamp. They carry direction, amount, the displayed stamp, cash and deposited tunar. The listener checks the open counter and both balances. The old two-word format remains available.
- Active effects operation 5 uses bit 0 of v for expiry order. The remaining bits select all, one minute, five minutes, thirty minutes or permanent. The filters apply before row keys are assigned.
- Dye page 16 retains the preview mask above bit 7. Bit 1 enables channel editing and bit 0 permits alpha. Action 54 operation 41 carries RGBA in v, report revision in p and offer token in q. The host validates the offer and forces FF opacity when necessary.
- Body rows carry a leading @ and five decimal digits of scale in thousandths. Zero means default. Color rows carry # followed by eight hex digits. Textures are identified separately. Community reporting still requires explicit submission.
- Mercenary replies must match the requested slot. Page 2 stats are read-only. Server generations and names are passed through the original mercenary encoder. S2 details clear on reset and at the beginning of each new search.

## Build 14e dialogue and optional services

The base version is unchanged. The Xbox reads notices and prompts in arrival order. The active page has room for eleven queued notices and a question, bounded by 83,808 bytes of waiting data. A notice with zero choices closes locally. Only a question takes an answer, using the current ID and a zero-based option or 255 for cancel. The listener retains the current and next question independently from notices and declines overflow. No extra packet is required to advance a notice.

Action 54 operation 15 keeps value `0x58421404` and adds `p = 0x58421405`. Reply 200 bit 25 confirms support, bit 26 advertises board registration and bit 27 selects the 32-visual option. The 24-visual default is unchanged. Readers without these flags keep their previous capabilities.

- Report 5 sorting of active effects uses the expiry order when requested. Report actions use the current revision.
- Operations 36 and 37 edit and confirm a board form. Only a compatible board offer enables the form request. The server reply uses 0x7ed9 subtypes 2 and 3. Report kind 14 with pages zero identifies a form.
- Operation 38 submits up to 40 bytes to a text field of an offered mercenary menu. Operation 39 selects the spell visual limit for this session. Operation 40 selects extended player details on compatible directory hosts.
- Character dye previews use the first row code above bit 7 as a slot mask. Offered body models reference existing client assets. Preview does not change the saved character.
- With explicit selection, operation 33 adds free KiB in p and frame times in q (low 16 bits p99, high 16 bits worst). A normal report sends the typed note without these figures.

## Build 14d Xbox extensions

The base link stays at `0x5842000c`. After the 14c body handshake, action 54 operation 15 with value `0x58421404` requests the extension. Reply 200 bit 23 confirms it. All offsets below are bytes. Words are little endian. Clients without this handshake keep 14c framing. Older hosts ignore unknown report operations.

Reply 200 bits 12 through 24 indicate item links, parcel mail, board list, mercenary menu, active dye window, account settings, race options, crash reporting, jump, number tags, spell settings, 14d and S2 search respectively. The host answers the board list offer with 1 so that form-only registration stays with the world. The spell playback pool remains at 24. Explicit live flags determine auction access. The original bank dump supplies the fallback when no word has arrived.

| Request | Fields and action |
|---|---|
| 35, 508 bytes | Send an attachment. Five words for 1, pack revision, tunar, inventory key and quantity. Recipient, subject and message occupy 24, 64 and 400 bytes. The existing plain request remains 504 bytes. |
| 49, operations 9–11 | Offer one unit, withdraw a stack, accept reviewed item stakes. Includes duel revision and, for offer and acceptance, current pack revision. The listener builds both accepted pools from its own records. |
| 54, operations 16–20 | Remove a removable effect using the current result revision, compare a pack item, link to chat, list recent links, inspect a snapshot. |
| 54, operations 21–28 | Show or claim a parcel by message ID, list the memory board, select a mercenary slot, choose or submit one of its options, open or answer the active dye token. |
| 54, operations 29–35 | List, request or save a private account preset, list appearance pages, submit a typed crash description, signal camera ready or done. Presets have an xb_ name and 16 bytes beginning XB14. No login credentials or server information are included. |

Reply 129 may append a fourth word for the negotiated damage tag. Report pages 198 keep the same 16-byte header and up to 255 rows of 96 bytes. Only the active menu uses a page. Reply 202 carries a camera serial and world, followed on playback by title time, count, 84 title bytes and 2–24 marks. Each mark has a relative millisecond time, a cut flag and six floats for eye and look. An empty frame cancels. Reply 203 has duel revision, world, three coordinates, own count and up to eight 68-byte terms. Reply 204 has a dialog ID, 8192 text bytes and at most 255 choices of 208 bytes. Smaller dialogs still use 110.

The bundled world uses live group search by default. The experimental `FRONTIERS_PLAYER_SEARCH=s2` host setting is for a compatible directory implementation only. Live duel bit 0x10 disables it because 0x1501 and 0x1502 have different meanings. No S2 host was tested. Keep the setting unset on the bundled host.

## Build 14c optional extensions

The base link remains 0x5842000c. Values below are little-endian 32-bit words unless otherwise specified. Older hosts ignore these new requests. Keep 43/187 for 14b. The game world stays behind the listener. Never forward arbitrary Xbox buffers as world opcodes.

| Console request | Listener reply and meaning |
|---|---|
| 51 with 0x58421403 and zero after a character list | 197 echoes that marker with the roster revision. 52 sends character ID, revision, face, style, length and color. 53 sends ID, revision and the exact 32-byte name. A deletion waits for a fresh list. |
| 45 with 0x58421403 and body animation availability after 187 | 191 sends that marker, expansion, feature word from 0x07F5 and negotiated unit-sales flag. The listener requires the world’s separate 0x7E0B offer and bit 8 before using per-item sale quantities. |
| 47 with target, toggle and selection number | 189 continues to carry correlated attack state. Request 12 carries the ability ID and selection number to avoid casting against a superseded selection. A 14c listener preserves the selected target in 0x0032 and applies zero lockouts directly. |
| 46 with operation, inventory key, argument and revision | 192 follows 107 with the current revision and four quick keys, all ones for empty. Operations 1 through 3 arrange before/at a key, destroy a count and prepare on a slot. 0x003D moves to the destination index. No local item mutation. |
| 48 with action, slot and 32-byte name | 193 sends four 48-byte set records and the bare-hands icon. Action 0 uses a set or bare hands at 4. Action 1 saves the current weapons with up to 15 visible name bytes. |
| 42 operation 5 with lot and page generation | 194 carries request, lot, total and up to 128 price-sorted rows of 36 bytes. Result 7 completes it. Sell operation 2 uses byte offset 36 for the explicit per-item mode word, which must match the listener. |
| 49 with action, argument, duel revision and selection number | 195 sends 14 words and the challenger name in 32 bytes. Action 1 challenges the selected player, 2-3 answer, 4 surrenders, 5-7 accept, withdraw or cancel a wager, 8 updates tunar. The Xbox refuses item wagers. |
| 50 with fishing action, argument and revision | 196 sends four words and up to 32 catch rows. Only a world 0x0F02 start enables the panel. The listener checks equipment, cast quality and catch keys. |
| 54 with operation, three arguments and 96 bytes of text | 198 sends kind, revision, page and pages followed by bounded 96-byte rows. 199 sends tracked standing and name. 200 sends optional service flags and hidden slots. 201 sends 48-byte ID, mark and surname records on change. Group search uses the live 0x0801 protocol. The alternate S2 directory remains disabled. GM map travel requires an explicit current offer. |

A 14c field connection supports up to 255 dialogue choices. Reply 255 still means leave. Legacy sessions retain the 12-choice wire cap. Quest, spell, shard and roster limits remain unchanged. Source of truth for the extensions is in `src/session.h`, `src/session.cpp` and `host/src/bin/session.rs`.

## Build 14b field and auction messages

The link version stays 0x5842000c. After entering the world, request 43 sends two little-endian words, 0x58421402 and zero. Reply 187 repeats the marker followed by the signed player flag, also sent on a flag change. Only enable the following additions after this exchange. Old clients still use 118 and 131. On a 13b host the new console can use the existing target display and chat.

* Request 6 is an object ID and a selection counter. Bit 31 is reserved for assist. The operator's listener sends a separate serial to the world in 0x0010 and requires its echo for enhanced replies. Use the entity ID visible to this player. Another connection may see a different ID for that same character.
* Reply 188 is 184 bytes. Six words identify object, selection, disposition, difficulty, race and class, then 96 bytes for title and 64 for guild. Unknown race and class use 0xffffffff. Reply 189 contains object, selection, attack flag and warning word. Ignore stale pairs even after switching back to a previous object.
* Request 44 fetches a quick menu with three words for operation 0, serial and page. Operation 1 adds a direction, 64-byte label and 128-byte line. Operation 2 adds one emote index. Reply 190 is 792 bytes, with serial and page followed by four rows of child, label and line. Order is up, left, right and down. No child is 0xffffffff. Pages belong to one character.
* Search request 42, operation 1 for open or closed lots, can extend the existing 96 bytes to 144. Add signed class, race, wear slot and attack type, unsigned minimum level and price, then a 24-byte seller. The maximums remain in the original fields. Both names can be used together. Race -2 is none, wear -2 is any. The remaining any selectors are -1. No other auction operation changes.

## Build 13b optional market extension

The base version stays at 0x5842000c. After world entry a client may send command 42 with 96 bytes. Operation 0 and key 0x58421301 ask the listener to advertise support. Wait for a matching 184 reply and a 186 bank revision before enabling the banker shortcut. A silent legacy listener keeps the original menu. No automatic transaction retry.

* 42 starts with eight little-endian 32-bit words for request ID, operation, key, revision or page anchor, price or direction, buyout or ceiling, quantity or level cap and expected bank tunar. The final 64 bytes contain search text or the duration in hours in the first word. IDs increase for each request. Search 1 supports open, own, bids, closed and seller filters numbered 0 through 4. Direction 0 starts a search, 1 advances, 2 returns. Post 2 sells the entire bank record. Bid 3 and buyout 4 use the displayed lot and its quantity rule.
* 184 returns four words. Status 0 carries the feature marker. Nonzero request IDs correlate results including 1 accepted, 2 declined, 3 changed, 4 uncertain and 5 unsupported. A change with ID zero invalidates the page. Bank and inventory packets remain authoritative.
* 185 carries ID, revision and count, then up to 20 rows of 268 bytes. Each row has eleven words for lot, quantity, opening price, buyout, current price, minimum, minutes, flags, escrow, own bid and required level. Seller, name and detail occupy 32, 64 and 128 bytes. Flag bits 0 through 3 mean per unit, closed, perpetual and own. 186 carries a four-byte bank revision.
* The paired session listener uses world commands 0x1205 and replies 0x1206. Page IDs with high byte 0x13 request a four-byte suffix header (58 42 0d and a live-mode byte) and one pricing byte per record on reply 129. Regular pages keep the original layout. Unknown or incompatible page layouts cannot be used to bid. Install the two Windows programs together.

The Xbox port uses a new transport between an Xbox client and its chosen community server. The gateway runs on the operator's PC. The Xbox needs only a reachable address, an account on that server and matching software. This protocol is specific to the port. Original PS2 or PC clients use different network services.

## Discovery and transport

All multibyte fields in the custom protocol are little endian. Strings occupy their indicated fields, contain ASCII and are padded with zeros. The protocol version is 0x5842000C. Ports below are defaults.

* Discovery sends an optional 16-byte IPv4 broadcast on UDP 20745. The packet has eight bytes EQOAXBOX, a u32 version and a u32 request cookie. The response echoes all 16 bytes and adds a u32 TCP port, u32 online, u32 player limit and a 48-byte name. Replies are hints. The saved identity is bound to the address and port selected by the player.
* The console opens TCP 20744 or an explicitly entered port using TLS 1.2. The host supplies one persistent certificate. At first use the player compares its entire SHA-256 fingerprint with the host. Later visits check the saved identity. Forgetting an entry removes that association. Each world operator manages their own signing key, accounts and data.
* Each encrypted message starts with u16 total length including header and u16 kind. Xbox requests are at most 512 bytes including header. Server responses have a maximum payload of 62000 bytes. The host's original world and account connections stay on loopback.

## Sign-in and session lifetime

| Kind | Direction | Payload |
| --- | --- | --- |
| 134 | Host to console | Version, current count, capacity and auto-registration flag as u32, then name[48] and welcome[128] |
| 30 | Console to host | Version u32, account[32], password[32] after identity acceptance |
| 31 | Console to host | Keepalive, optionally carrying the console's u32 tick count |
| 101 | Host to console | Status text |
| 115 | Host to console | Terminal explanation and disconnect |
| 135 | Host to console | Online and capacity as u32 |
| 102 | Host to console | World names in 48-byte records |
| 1 | Console to host | World index and reserved u32 |
| 103 | Host to console | Characters, up to 32 records of 116 bytes |
| 2 | Console to host | Character identifier and reserved u32 |
| 3 | Console to host | Character creation form, 84 bytes |
| 4 | Console to host | Race and sex as u32 for a random name |
| 104 | Host to console | Character, world, experience, position, heading and speed, 144 bytes |
| 5 | Console to host | Motion, 96 bytes. Pitch in radians follows the preceding 92 bytes. |
| 105 | Host to console | Up to 48 actors, 172 bytes each. The last four words hold the reported power ratio or all ones for unknown, pitch, walk flags and target ID. |
| 14 | Console to host | Camp request |
| 136 | Host to console | Empty acknowledgement that the gateway sent the logout request |
| 137 | Host to console | Most recent direct message sender, 32 bytes |
| 32 | Console to host | Trade action, item or player identifier, quantity and displayed revision, each u32 |
| 138 | Host to console | Trade revision, stage, participant, acceptance flags, sums, counts, notice, participant name and up to eight offer records |
| 33 | Console to host | Guild action, identifier, and action-specific text |
| 139 | Host to console | Membership flag, player ID, rank, chat setting, guild name and charter followed by up to 256 members of 56 bytes each |
| 140 | Host to console | Inviting player ID, 32-byte sender and 64-byte guild name |
| 141 | Host to console | Message dictionary ID followed by up to three 64-byte substitutions |
| 142 | Host to console | Current party status rows |
| 143 | Host to console | Death notification with no payload. A fresh character dump restores play. |
| 144 | Host to console | Run speed as f32 |
| 145 | Host to console | Pairs of u32 ability ID and cooldown remaining in milliseconds |
| 34 | Console to host | Contact or chat filter action and character ID or flag, optionally a 32-byte character name |
| 35 | Console to host | Mail action and ID. A send appends a 32-byte recipient, 64-byte subject and 400-byte message. |
| 146–148 | Host to console | Buddy roster of 116-byte rows, ignore list of 36-byte rows, invitation with character ID and name or empty cancellation |
| 149–151 | Host to console | Inbox of 128-byte headers, opened message with ID and 516-byte body, and action status with message ID |
| 36 | Console to host | Mastery, experience allocation, faction page or seven training point increments |
| 152–155 | Host to console | Point balances, per-stat bonuses and action outcome, mastery rows, faction page, and selected skill details |
| 37 | Console to host | Craft command and two values. Experiment requests append up to four inventory slot and item ID pairs. |
| 156–159 | Host to console | Selected component page, recipe detail, results and available experiment ingredients |
| 38 | Console to host | Help request, ticket ID or topic, subcategory and optional text. Player reports carry a name and the confirmed chat excerpt. |
| 39 | Console to host | Repair command, smith ID, item slot, item ID and displayed cost |
| 160–164 | Host to console | Help categories, support inbox, ticket body, help status and blacksmith inventory with optional repair quote |
| 40 | Console to host | Action 0 and a filter mask, or action 1, index, journal stamp and 256 bytes of selected text for confirmed removal |
| 109 | Host to console | Journal stamp and up to eight lines of 256 bytes each |
| 165 | Host to console | Up to eight 1160-byte progress records with a name, ability flag, count and eight objective slots containing counts and text |
| 166 | Host to console | World, availability, filter support, active mask and up to 144 nearby 424-byte quest cards for the current world. Active steps take priority. |
| 167 | Host to console | Group member ID, X, Z and 44-byte world name, parsed from an actual group message |
| 41 | Console to host | Four u32 fields. Action 1 replies to a summon, 2 answers readiness, 3 chooses Need, Greed or Pass, 4 asks the group for readiness, 5–7 inspect a player, item or creature, and 8 sends a raid command with two arguments. |
| 168–169 | Host to console | Team feature flags and leader, helper, main assist, rule, flags and up to 16 pet effects. The roster is a separate array of up to 96 rows. |
| 170 | Host to console | Assist target or timed summon, resurrection and readiness prompts. Each answer must refer to the active prompt. |
| 171–172 | Host to console | Live rolls with server eligibility, remaining milliseconds and item data, or a list of eligible recipients and time remaining for the master looter. |
| 173–175 | Host to console | Equipment list for a nearby player, requested item, or creature information. The host allows item lookups only from the current inspection list. |
| 176 | Host to console | Riding flag, vehicle ID, three coordinates and heading. For a known active vehicle the coordinates are a local offset. Otherwise they are a world position. |
| 177 | Host to console | World ID followed by 15 floats for rain, snow, sand, whiteout, horizontal wind X and Z, near and far fog planes, fog RGB, two blend weights, wind level and gust. |
| 178 | Host to console | Empty. Suspend play until a new 104 after the world replaces a connection. |
| 179 | Host to console | Character creation declined. One u32 selects the message from the console's dictionary. |
| 180 | Host to console | Upstream disconnect reason and optional message ID, both u32. Ends the session. |
| 181 | Host to console | Updated appearance list for up to 48 actors. Each 204-byte row has an actor ID, six variant bytes, two reserved bytes, six RGBA trim colors and 14 aura records. Each aura is a u32 source, four color bytes, one kind, one node count and two reserved bytes. An empty list clears the table. |
| 182 | Host to console | Ordered list of actor changes relative to the preceding wire snapshot. Details below. |
| 183 | Host to console | Echo of the four-byte keepalive timestamp |

For 182, read rows to the end of the packet. A leading byte of 255 introduces a new complete 172-byte record. A byte from 128 to 175 copies row 0 to 47 of the previous list without changes. A byte from 0 to 47 takes that row and applies six mask bytes. Bits 0 through 41 in low-bit-first order replace the corresponding four-byte fields after the actor ID. Replacement words immediately follow the mask in increasing field order. A previous row can only appear once. Rows omitted from the new list disappear. The Xbox keeps its unmodified baseline separate from the interpolated display poses. A new full list is sent periodically and when a delta would be larger.

The gateway limits open connections and rejects duplicate account names while held. A camp acknowledgement is not a receipt for a completed database write. A host should wait for the world to finish its normal shutdown before copying its save. A console connection never receives a remote file path, executable update or replacement game asset from this gateway.

The gateway requests logout when a game connection ends, including an interrupted TLS connection. The Go world keeps control of combat and character saves. The gateway times out a pending world list, character list, creation, entry, transfer or reconnection after 60 seconds. Menus with no pending request have no such limit. Connected consoles send keepalives every five seconds. The gateway stops an authenticated session after 90 seconds without input.

## In the world

The console sends movement samples at up to 10 Hz and receives a bounded set of visible actors, character stats, equipment, inventory, quests, combat and spell notifications, chat, party and merchant messages. The gateway dispatches these into a dedicated upstream character session. It does not substitute a local party simulation. The host's database and world rules determine outcomes. The custom fields are defined in xbox/src/session.h and decoded by xbox/src/session.cpp in the port workspace. The source package contains the host serializer and request dispatcher in host/src/bin/session.rs and the supporting modules. Keep the layouts synchronized when extending the protocol.

## Limitations

These are implementation details, with no runtime compatibility or security certification. There is no global server list, official account service, NAT relay, automatic patch download, public deployment or load measurement available in this checkpoint.
