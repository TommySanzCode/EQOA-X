import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.plaque_audit import OUT, report


class TestStationPageSelection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = report()
        cls.cases = cls.result['scenarios']

    def test_report(self):
        expected = (json.dumps(self.result,indent=2)+'\n').encode()
        self.assertEqual(expected,(OUT/'plaque_audit.json').read_bytes())

    def test_disc_and_card(self):
        self.assertEqual(self.result['archive']['entries_verified'],25)
        self.assertFalse(self.result['archive']['standalone_alias'])
        disc = self.cases['disc']
        card = self.cases['card_copy']
        self.assertEqual([d['size'] for d in disc['documents']],[4585,4585])
        self.assertEqual(disc['documents'],card['documents'])
        self.assertEqual(disc['events'][0],'disc unpack')
        self.assertEqual(card['events'][0],'card unpack')
        self.assertEqual(card['files'],[])

    def test_missing_page(self):
        misses = [dict(request=r'\DATA\UI\LOGIN.XML;1',matched=False)]*2
        self.assertEqual(self.cases['card_only_first_entry']['files'],misses)
        self.assertEqual(self.cases['no_archive']['files'][1:],misses)
        for key in ('card_only_first_entry','no_archive','card_minus_one'):
            self.assertEqual(self.cases[key]['documents'],[])
        self.assertEqual(self.cases['card_minus_one']['events'],[])

    def test_controls(self):
        direct = self.cases['injected_path']
        self.assertEqual(direct['files'],[dict(request=r'\DATA\LOGIN.XML;1',matched=True)])
        self.assertEqual(direct['documents'][0]['size'],5246)
        override = self.cases['synthetic_card_override']
        self.assertEqual(override['documents'],direct['documents']*2)
        self.assertEqual(override['published_with_stub'],['data/ui/login.xml']*2)
        self.assertEqual(self.result['literals']['ascii'],[['00c9fe28','data/ui/login.xml']])


if __name__=='__main__':
    unittest.main()
