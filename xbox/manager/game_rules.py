# SPDX-License-Identifier: AGPL-3.0-or-later
"""Profile controls shared by the desktop editor and the server YAML adapter.

Defaults follow internal/config/config.go and the consumers in cmd/gameserver.
The two map flags are Xbox-specific and live in host.ini. The Go server
owns the class and appearance offers, marker eligibility and quest filters.
"""
import re

# A switch's value is its default. Numeric rules use (default, min, max).
# For a choice the first string is the default. In YAML, quest_markers
# maps to quests.markers. Nested rules use dotted names below world.
# The two switches for whole sets of built worlds only manage the stock
# slots. A profile with other slots keeps them when a switch changes.
CTF_WORLDS = {'Spirit Ring':12, 'Banners':11, 'Lightwolf Vale':17}
WORLD_SETS = {'server_worlds':tuple(range(10,22)), 'dungeons.worlds':(18,19,20,21)}
MAP_FLAGS = ('map_shortcut', 'map_quest_markers')
_RULES = (
    ('Character creation', (
        ('open_races', False, 'Additional playable races',
         'Adds Froglok and the races in this world. The starter database adds 23 in all.'),
        ('custom_classes', False, 'Totemcaller',
         'Requires additional playable races. Eligible races can call elemental totems to fight and heal.'),
        ('skin_shades', False, 'Skin tones for original races',
         'Adds the available shades to the appearance screen for all ten original races.'),
        ('tattoos', False, 'Face tattoos for original races',
         'Barbarians can wear Bands or Crest. The other nine races can choose Twin Marks or Chevron.'),
        ('all_classes', False, 'All classes for every race',
         'Unlocks all 15 original classes. Some combinations lack a starting quest line.'),
        ('froglok_refugee_dialogue', False, 'Froglok dialogue',
         'Adds lines about Guk to Froglok class quests.'),
        ('max_characters', (20, 1, 32), 'Characters per account',
         'The Xbox roster can display up to 32 characters.'),
        ('start_level', (1, 1, 60), 'Starting level',
         'Applies when a character is created.'),
        ('start_tunar', (5000, 0, 2_000_000_000), 'Starting tunar',
         'Set to 0 to start with an empty purse.'),
        ('start_all_spells', False, 'Start with all class spells',
         'Gives new characters every spell listed for their class.'),
        ('heirlooms', True, 'Grant heirlooms at login',
         'Gives missing heirlooms when their item records exist.'),
    )),
    ('Quality of life', (
        ('map_shortcut', True, 'Hold Start to open the map',
         'Hold Start for half a second in the world. Tap Start for the menu. A sets a compass waypoint.'),
        ('map_quest_markers', True, 'Show quest markers on the map',
         'Shows eligible quests when the server offers them. Overhead markers have a separate setting.'),
        ('vanilla_ui', False, 'Restrict server UI extras',
         'Suppresses server offers for quest aids, target details, DPS and buff displays.'),
        ('welcome_guide', True, 'Welcome guide',
         'Offers instructions at first entry each day and through /tutorial.'),
        ('jump', False, 'Allow jumping',
         'Hold Back and click the left stick. Frogloks jump higher than other races.'),
        ('coach_sign_all', False, 'Sign every coach ledger',
         'Coachmen can unlock all stables at once. Signed ledgers stay signed.'),
        ('teleporter', False, 'Open the Teleporter',
         'The Teleporter NPC offers free travel to raid entrances and hunting camps.'),
        ('con_level', False, 'Check target level',
         'Allows players to ask for the targeted creature’s level with /con.'),
        ('mob_info', False, 'Monster names and levels',
         'Talking to a monster with no dialogue shows its name and level.'),
        ('mob_details', False, 'Creature details and loot',
         'Allows inspections of creature health, class and possible drops.'),
        ('quest_markers', ('flagged', 'all', 'off'), 'Overhead quest markers',
         'Flagged uses the quests selected in the database. Map markers are separate.'),
        ('quest_marks_below', (10, -1, 60), 'Map marker level range',
         'Levels below the player. Enter -1 for all eligible quests or 0 for the default of 10.'),
    )),
    ('Progression', (
        ('quest_xp_pct', (100, 1, 10000), 'One-time quest XP (%)',
         '100 gives normal XP. Repeatable and hunt-and-gather quests are excluded.'),
        ('boon_xp_pct', (200, 100, 1000), 'Town boon XP (%)',
         'City announcement boards grant double XP at 200. Set to 100 to disable.'),
        ('death_tunar_pct', (50, 0, 100), 'PvE death loss (%)',
         'Share of carried tunar lost on death. The bank is unaffected.'),
        # At point 5252 the ordinary 125000 * 1.0061^(n-1) XP curve no
        # longer fits Go's signed 64-bit int. Leave room for the next point.
        ('mastery_cap', (2000, 1, 5250), 'Combat mastery cap',
         'Counts spent and unspent points together.'),
        ('mastery_per_level', (25, 0, 5250), 'Mastery points per level',
         'Below level 60, limits total points by level. Set to 0 for just the overall cap.'),
        ('mastery_xp_flat_from', (0, 0, 5250), 'Fixed XP cost from point',
         'Later points cost the same as this one. Set to 0 for the normal curve.'),
        ('heirloom_marks', False, 'Heirloom Marks',
         'Enables mark rewards, hot zones and the Heirloom Keeper.'),
        ('epic_ability_swap', False, 'Swap epic abilities',
         'Rehabilitators let level 60 players change their epic ability.'),
    )),
    ('Inventory & trade', (
        ('pack_slots', (40, 40, 255), 'Pack slots',
         'Includes worn items. Lowering the limit can hide excess items.'),
        ('bank_slots', (40, 40, 255), 'Bank slots per page',
         'Also sets the capacity of a personal bank.'),
        ('account_bank', False, 'Shared account bank',
         'Shares items and tunar across characters. Choose before creating characters.'),
        ('account_bank_slots', (2000, 1, 2147483647), 'Shared bank capacity',
         'Total shared slots across pages. Use /bank next or /bank prev at a banker.'),
        ('mail_postage', (0, 0, 2147483647), 'Attachment fee in tunar',
         'Charged when sending items or tunar. Plain messages are free.'),
        ('capes', False, 'Equip capes',
         'Unlocks the cape slot for compatible items.'),
        ('perpetual_auctions', False, 'Standing auction lots',
         'Shows permanent listings if the world has them. These never sell out.'),
        ('ascended_crafting', False, 'Ascended crafting',
         'Installs Ascended variants of gem recipes in this world.'),
    )),
    ('World & combat', (
        ('weather', True, 'Regional weather',
         'Simulates local weather and sends it to players.'),
        ('pvp', False, 'Voluntary PvP',
         'Players can opt into combat with other players using /pvp.'),
        ('aggro', True, 'Attack on sight',
         'Hostile creatures can start a fight.'),
        ('faction_aggro', True, 'Faction hostility',
         'NPC reactions take the player’s reputation into account.'),
        ('creature_crits', True, 'Creature critical hits',
         'Allows critical hits and rampages for fighters without custom combat rules.'),
        ('item_wear', False, 'Equipment wear',
         'Hits in combat can wear down weapons and armour.'),
        ('ranged_power_pct', (10, 0, 100), 'Ranged shot cost (%)',
         'Percentage of maximum power spent per ordinary ranged shot.'),
        ('throw_power_pct', (10, 0, 100), 'Potion throw cost (%)',
         'Percentage of maximum power spent per thrown potion.'),
        ('npc_melee_mitigation', ('builtin', 'k1000'), 'Creature melee mitigation',
         'How armour and level reduce incoming hits. Builtin retains the existing formula.'),
        ('npc_ac_shelf_pct', (100, 100, 400), 'Creature armour shelf (%)',
         '100 preserves normal armour scaling. Higher values weaken its effect against ordinary creatures.'),
        ('npc_agi_effectiveness_pct', (100, 10, 200), 'Agility effectiveness (%)',
         'Sets how much agility reduces creature melee damage. Training dummies keep their own rules.'),
        ('npc_melee_variance_pct', (0, 0, 25), 'Melee damage spread (%)',
         'Adds variation after armour and agility. Leave at 0 for the original roll.'),
    )),
    ('Companions', (
        ('pet_heal_group', False, 'Water pets heal the group',
         'After their owner, eligible pets can heal nearby group and raid members.'),
        ('mercs', False, 'Mercenaries',
         'Hire from Mercenary Recruitment. Loot collection starts off and each owner can opt in.'),
        ('merc_dps_reduction_pct', (0, 0, 100), 'Mercenary damage reduction (%)',
         'Reduces melee and caster mercenary damage, including their pets.'),
        ('merc_brew_seconds', (5, 1, 86400), 'Brewing interval in seconds',
         'Time between batches for an idle alchemist mercenary.'),
        ('merc_brew_settle_seconds', (3, 1, 86400), 'Rest before brewing in seconds',
         'Time both owner and mercenary must stand still before brewing.'),
        ('merc_brew_batch', (20, 1, 2147483647), 'Potions per batch',
         'An alchemist brews up to this many potions in one batch.'),
        ('merc_brew_stack', (0, 0, 2147483647), 'Potions per stack',
         '0 uses the potion’s normal stack limit.'),
        ('merc_brew_cap', (-1, -1, 2147483647), 'Total potion stock',
         'Use -1 for no overall cap or 0 to stop brewing.'),
        ('merc_draught_hp_floor_pct', (50, 0, 100), 'Health kept after a draught (%)',
         'An alchemist skips a power draught that would take its health below this percentage.'),
        ('familiars', False, 'Familiars',
         'Allows items in the familiars table to summon a companion.'),
    )),
    ('Community worlds', (
        ('server_worlds', False, 'Offer all twelve additional worlds',
         'Import your disc in this profile first. Each Xbox checks its own files before entry. The original six worlds stay available.'),
        ('ctf.enabled', False, 'Capture the Flag',
         'Open the selected arena when its world is installed and offered.'),
        ('ctf.world', tuple(CTF_WORLDS), 'Capture the Flag arena',
         'Choose the Spirit Ring, Canyon of Banners or Lightwolf Vale.'),
        ('siege.enabled', False, 'Siege',
         'Enable battles at Zentar’s Keep when that world is installed and offered.'),
        ('homes.enabled', False, 'Player homes',
         'Open the Homesteads for characters on this server.'),
        ('dungeons.enabled', False, 'Instanced dungeons',
         'Allow parties and raids into separate copies of the Dungeons.'),
        ('dungeons.worlds', False, 'Additional raids',
         'Include Nagafen’s Island, the Twins, Icetomb and Chardith when dungeons are enabled.'),
        ('dungeons.heroic_marks', False, 'Heroic marks',
         'Enable marks for heroic dungeon encounters.'),
        ('dungeons.cap', (4, 1, 200), 'Dungeon group limit',
         'Used by dungeons without a group size in their own rules.'),
        ('dungeons.raid_cap', (50, 1, 200), 'Dungeon raid limit',
         'The server’s overall player limit still applies.'),
        ('dungeons.max_instances', (30, 1, 2147483647), 'Simultaneous instances',
         'Maximum number of open dungeon instances.'),
    )),
)

OPTIONS = {key: spec for _, rows in _RULES for key, spec, _, _ in rows}
RULE_GROUPS = tuple((title, tuple((key, caption, help_text)
                    for key, _, caption, help_text in rows)) for title, rows in _RULES)
_CAPTIONS = {key: caption for _, rows in RULE_GROUPS for key, caption, _ in rows}
QOL_LOCKED = frozenset({'con_level', 'mob_details', 'quest_markers', 'quest_marks_below', 'map_quest_markers'})


def read_rules(config):
    """Decode legacy profiles with Go's distinctions between omitted and zero."""
    world = config['world']
    values = {}
    for key, spec in OPTIONS.items():
        if key in MAP_FLAGS:
            continue
        if key == 'quest_markers':
            value = (config.get('quests') or {}).get('markers')
            # PyYAML treats the unquoted scalar "off" as the boolean False.
            if value is False:
                value = 'off'
            values[key] = str(value or spec[0]).strip().lower() or spec[0]
            continue
        group, sep, leaf = key.partition('.')
        value = (world.get(group) or {}).get(leaf) if sep else world.get(key)
        if key == 'ctf.world':
            values[key] = next((title for title, slot in CTF_WORLDS.items() if slot == (value or 12)),f'Slot {value}')
            continue
        if key in WORLD_SETS:
            values[key] = set(WORLD_SETS[key]).issubset(value or [])
            continue
        if key == 'npc_melee_mitigation':
            values[key] = str(value or 'builtin').strip().lower() or 'builtin'
            continue
        if value is None:
            value = spec if isinstance(spec, bool) else spec[0]
        elif type(value) is int and not isinstance(spec, bool):
            if value <= 0 and key in ('start_level', 'quest_xp_pct', 'max_characters',
                                      'account_bank_slots', 'mastery_cap', 'dungeons.cap', 'dungeons.raid_cap',
                                      'dungeons.max_instances', 'npc_ac_shelf_pct', 'npc_agi_effectiveness_pct',
                                      'merc_brew_seconds', 'merc_brew_settle_seconds', 'merc_brew_batch'):
                value = spec[0]
            elif key == 'merc_brew_cap':
                value = max(0, value)
            elif key == 'quest_marks_below':
                value = max(-1, value) if value else spec[0]
            elif key in ('pack_slots', 'bank_slots', 'death_tunar_pct', 'start_level',
                         'ranged_power_pct', 'throw_power_pct', 'merc_dps_reduction_pct'):
                value = min(spec[2], max(spec[1], value))
            elif key in ('boon_xp_pct', 'mastery_per_level', 'mastery_xp_flat_from',
                         'start_tunar', 'mail_postage'):
                value = max(spec[1], value)
        values[key] = value
    return values


def apply_rules(config, settings, *, original=None):
    """Leave omitted values, legacy sentinels and temporarily masked options intact."""
    current = read_rules(config)
    prior = current if original is None else read_rules(original)
    for key, spec in OPTIONS.items():
        if key not in settings or key in MAP_FLAGS:
            continue
        value = settings[key]
        caption = _CAPTIONS[key]
        if isinstance(spec, bool):
            if type(value) is not bool:
                raise ValueError(f'{caption} must be on or off.')
        elif isinstance(spec[0], str):
            if key == 'ctf.world' and value == current[key]:
                continue
            if value not in spec:
                raise ValueError(f'{caption} must be one of {", ".join(spec)}.')
            if key == 'ctf.world':
                if config['world'].get('ctf') is None:
                    config['world']['ctf'] = {}
                config['world']['ctf']['world'] = CTF_WORLDS[value]
                continue
            if key != 'quest_markers':
                if value != current[key]:
                    config['world'][key] = value
                continue
            # Always quote an existing unquoted "off" on re-serialization.
            if value == current[key] and (config.get('quests') or {}).get('markers') is not False:
                continue
            if config.get('quests') is None:
                config['quests'] = {}
            config['quests']['markers'] = value
            continue
        else:
            _, low, high = spec
            raw = str(value).strip()
            if not re.fullmatch(r'-?[0-9]{1,19}', raw):
                raise ValueError(f'{caption} must be a whole number.')
            value = int(raw)
            # A pre-existing world may serve other clients too, e.g. its
            # roster may be larger than the 32 characters an Xbox can list.
            if not low <= value <= high and not (type(prior[key]) is int and prior[key] == value):
                raise ValueError(f'{caption} must be between {low} and {high}.')
        if value == current[key]:
            continue
        world = config['world']
        group, sep, leaf = key.partition('.')
        if sep and world.get(group) is None:
            world[group] = {}
        dest, field = (world[group], leaf) if sep else (world, key)
        if key in WORLD_SETS:
            ids = WORLD_SETS[key]
            held = dest.get(field) or []
            dest[field] = (list(held) + [i for i in ids if i not in held] if value
                           else [i for i in held if i not in ids])
        elif key == 'merc_brew_cap' and value == -1:
            dest.pop(field, None)  # only omission means unlimited
        else:
            dest[field] = value
