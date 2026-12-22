# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exercise profile rules without opening a live profile, socket or game database."""
from pathlib import Path
import sqlite3
import tempfile
import unittest

import yaml

from game_rules import OPTIONS, RULE_GROUPS, QOL_LOCKED
from profiles import Profiles, bank_mode_locked, configure, load_settings


class RuleTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.store = Profiles(Path(scratch.name), Path(__file__).resolve().parents[1]/'server')
        self.profile = self.store.create('Test')
        self.cfg = self.profile/'config.yaml'
        self.settings = load_settings(self.profile)

    def save_fixture(self):
        save = self.profile/'save'
        save.mkdir()
        db = sqlite3.connect(save/'world.db')
        self.addCleanup(db.close)
        for name in ('characters', 'charinventory', 'accountbank', 'accountinfo', 'npcs', 'quests'):
            db.execute(f'CREATE TABLE {name} (id INTEGER)')
        db.commit()
        return db

    def test_original_defaults(self):
        visible = [key for _, rows in RULE_GROUPS for key, _, _ in rows]
        self.assertCountEqual(visible, OPTIONS.keys())
        self.assertTrue(QOL_LOCKED <= set(visible))
        for key, spec in OPTIONS.items():
            self.assertEqual(self.settings[key], spec if isinstance(spec, bool) else spec[0], key)
        self.assertFalse(self.settings['open_races'])
        self.assertFalse(self.settings['all_classes'])
        self.assertFalse(self.settings['vanilla_ui'])
        self.assertFalse(any(self.settings[k] for k in ('custom_classes','skin_shades','tattoos')))
        self.assertTrue(self.settings['map_shortcut'] and self.settings['map_quest_markers'])
        self.assertTrue(self.settings['heirlooms'])
        self.assertEqual(self.settings['quest_markers'], 'flagged')
        template = yaml.safe_load((self.store.payload/'config.yaml').read_text())
        self.assertEqual(yaml.safe_load(self.cfg.read_text())['world'], template['world'])

    def test_map_defaults_and_storage(self):
        ini = self.profile/'host.ini'
        ini.write_text('\n'.join(l for l in ini.read_text().splitlines() if not l.startswith('map_')))
        old=load_settings(self.profile)
        self.assertFalse(old['map_shortcut'])
        self.assertTrue(old['map_quest_markers'])
        configure(self.profile,dict(old, map_shortcut=True, map_quest_markers=False, skin_shades=True,
                                    tattoos=True, open_races=True, custom_classes=True))
        world=yaml.safe_load(self.cfg.read_text())['world']
        self.assertTrue(all(world[k] for k in ('tattoos','skin_shades','open_races','custom_classes')))
        self.assertTrue({'map_shortcut','map_quest_markers'}.isdisjoint(world))
        self.assertIn('map_shortcut = true',ini.read_text())
        self.assertIn('map_quest_markers = false',ini.read_text())

    def test_preserves_legacy_values_for_unrelated_edits(self):
        cfg = yaml.safe_load(self.cfg.read_text())
        cfg['world'].update(max_characters=64, pack_slots=32, bank_slots=0, boon_xp_pct=0,
                            start_level=0, quest_xp_pct=0, death_tunar_pct=0, mastery_per_level=0)
        self.cfg.write_text(yaml.safe_dump(cfg))
        values = load_settings(self.profile)
        self.assertEqual(values['max_characters'],64)
        self.assertEqual(values['pack_slots'],40)
        self.assertEqual(values['bank_slots'],40)
        self.assertEqual(values['boon_xp_pct'],100)
        configure(self.profile, dict(values, open_races=True))
        self.assertEqual(yaml.safe_load(self.cfg.read_text())['world'], dict(cfg['world'],open_races=True))

    def test_every_switch_and_numeric_boundary_round_trips(self):
        changed = self.settings.copy()
        for key, spec in OPTIONS.items():
            if isinstance(spec, bool):
                changed[key] = not spec
            elif isinstance(spec[0], str):
                changed[key] = 'all' if key == 'quest_markers' else spec[-1]
            else:
                changed[key] = str(spec[2])
        changed['quest_marks_below'] = '-1'
        configure(self.profile, changed)
        updated = load_settings(self.profile)
        for key in OPTIONS:
            self.assertEqual(str(changed[key]), str(updated[key]), key)
        cfg = yaml.safe_load(self.cfg.read_text())
        self.assertEqual(cfg['quests']['markers'], 'all')
        self.assertNotIn('quest_markers', cfg['world'])
        self.assertTrue(cfg['world']['open_races'])
        self.assertTrue(cfg['world']['all_classes'])
        self.assertTrue(cfg['world']['vanilla_ui'])
        self.assertTrue(cfg['world']['con_level'])
        self.assertEqual(cfg['world']['quest_marks_below'], -1)

    def test_zero_meanings_and_yaml_off(self):
        self.cfg.write_text((self.store.payload/'config.yaml').read_text().replace(
            'world:\n', 'world:\n  start_level: 0\n  start_tunar: 0\n  pack_slots: 0\n'
                        '  mastery_cap: 0\n  mastery_per_level: 0\n  quest_xp_pct: 0\n'
                        '  death_tunar_pct: 0\n  quest_marks_below: 0\n'
                        '  all_classes: true\n  weather: false\n') +
                        '\nquests:\n  markers: off\n')
        values = load_settings(self.profile)
        self.assertEqual(values['quest_markers'], 'off')
        self.assertFalse(values['weather'])
        self.assertTrue(values['all_classes'])
        for name, expect in [('start_level',1), ('start_tunar',0), ('pack_slots',40),
                             ('mastery_cap',2000), ('mastery_per_level',0), ('quest_xp_pct',100),
                             ('death_tunar_pct',0), ('quest_marks_below',10)]:
            self.assertEqual(values[name], expect, name)
        configure(self.profile, values)
        self.assertEqual(yaml.safe_load(self.cfg.read_text())['quests']['markers'], 'off')

    def test_advanced_rules_keep_other_worlds_and_absent_defaults(self):
        cfg = yaml.safe_load(self.cfg.read_text())
        cfg['world'].update(server_worlds=[8,10],dungeons={'worlds':[9], 'cap':0},
                            npc_ac_shelf_pct=0,npc_melee_mitigation='',merc_brew_cap=0)
        self.cfg.write_text(yaml.safe_dump(cfg))
        settings = load_settings(self.profile)
        self.assertEqual(settings['npc_ac_shelf_pct'],100)
        self.assertEqual(settings['npc_melee_mitigation'],'builtin')
        self.assertEqual(settings['merc_brew_cap'],0)
        configure(self.profile,dict(settings,weather=False))
        saved = yaml.safe_load(self.cfg.read_text())['world']
        self.assertEqual(saved['server_worlds'],[8,10])
        self.assertEqual(saved['dungeons'],cfg['world']['dungeons'])
        self.assertEqual(saved['npc_ac_shelf_pct'],0)
        settings.update(server_worlds=True,merc_brew_cap=-1,npc_melee_mitigation='k1000')
        settings['dungeons.worlds']=True
        configure(self.profile,settings)
        saved = yaml.safe_load(self.cfg.read_text())['world']
        self.assertNotIn('merc_brew_cap',saved)
        self.assertEqual(saved['npc_melee_mitigation'],'k1000')
        self.assertEqual(saved['dungeons']['worlds'],[9,18,19,20,21])
        self.assertEqual(saved['server_worlds'],[8,*range(10,22)])
        configure(self.profile,dict(settings,server_worlds=False))
        self.assertEqual(yaml.safe_load(self.cfg.read_text())['world']['server_worlds'],[8])

    def test_invalid_values_do_not_apply(self):
        prior = self.cfg.read_bytes()
        for key,value in [('open_races','false'), ('quest_markers','enabled'), ('pack_slots',256),
                          ('max_characters',33), ('quest_marks_below',-2), ('start_level',61),
                          ('death_tunar_pct',101), ('mastery_per_level','0.5'), ('npc_ac_shelf_pct',99),
                          ('npc_agi_effectiveness_pct',201),('npc_melee_variance_pct',26),
                          ('npc_melee_mitigation','k500'),('dungeons.cap',201)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                configure(self.profile, dict(self.settings, **{key:value}))
            self.assertEqual(self.cfg.read_bytes(), prior)

    def test_shared_bank_mode_protected_and_preserved_on_clone(self):
        db = self.save_fixture()
        self.assertFalse(bank_mode_locked(self.profile))
        configure(self.profile, dict(self.settings, account_bank=True, open_races=True))
        db.execute("INSERT INTO characters VALUES(1)")
        db.commit()
        self.assertTrue(bank_mode_locked(self.profile))
        with self.assertRaisesRegex(ValueError, 'bank data'):
            configure(self.profile, self.settings)
        cfg = yaml.safe_load(self.cfg.read_text())
        cfg['world']['npc_text'] = {'greeting':'Example'}
        cfg['server']['pprof_addr'] = 'untrusted'
        self.cfg.write_text(yaml.safe_dump(cfg))
        configure(self.profile, dict(load_settings(self.profile), coach_sign_all=True))
        self.assertEqual(yaml.safe_load(self.cfg.read_text())['world']['npc_text']['greeting'], 'Example')
        clone = self.store.create('Clone', self.profile, duplicate=True)
        self.assertTrue(load_settings(clone)['account_bank'])
        self.assertTrue(load_settings(clone)['open_races'])
        self.assertTrue(load_settings(clone)['coach_sign_all'])
        self.assertNotIn('pprof_addr', yaml.safe_load((clone/'config.yaml').read_text())['server'])
        self.assertEqual(load_settings(clone)['bind'], '127.0.0.1')
        db.execute('DELETE FROM characters')
        db.execute('INSERT INTO accountbank VALUES(1)')
        db.commit()
        self.assertTrue(bank_mode_locked(self.profile))

    def test_legacy_personal_bank_cannot_be_switched_with_data(self):
        db = self.save_fixture()
        db.execute("INSERT INTO charinventory VALUES(1)")
        db.commit()
        with self.assertRaisesRegex(ValueError, 'bank data'):
            configure(self.profile, dict(self.settings, account_bank=True))
        self.assertFalse(load_settings(self.profile)['account_bank'])


if __name__ == '__main__':
    unittest.main()
