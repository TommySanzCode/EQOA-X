"""Cross-module FDE boundaries, saved caller PCs and queue ownership."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.registry_audit import ROOTS, hx, verify


class RegistryAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = verify()

    def test_private_heads_and_descriptor_count(self):
        life = self.report['lifecycle']
        tables = life['modules']
        self.assertEqual(set(tables),{'BOOT','CLIENT','SUPPORT','MCERR','SETUP','STATION'})
        self.assertEqual(len({entry['head'] for entry in tables.values()}),6)
        self.assertEqual(life['empty_constructor_list'],['UTIL'])
        self.assertEqual(tables['CLIENT']['head'],'0x00541390')
        self.assertEqual(len(tables['CLIENT']['callbacks']),7)
        self.assertEqual(sum(t['descriptors'] for t in tables.values()),753)
        self.assertEqual(sum(t['queries'] for t in tables.values()),1929)
        for t in tables.values():
            self.assertEqual(t['hits'],2*t['descriptors'])
        self.assertEqual(sum(life['released_bytes']),753*8)
        self.assertEqual(life['live_after_fini'],0)

    def test_handler_controls(self):
        ctrl = self.report['handler_controls']
        self.assertEqual(ctrl['allocation_attempts'],[160,160])
        self.assertEqual(ctrl['synthetic_callback_calls'],['0x00515e00','0x00516670'])
        self.assertEqual(ctrl['default_new'],'0x00000000')
        self.assertEqual(ctrl['default_terminate'],'0x00516650')
        refs = self.report['relocations']
        self.assertEqual(refs['0x005175e8'],[['CLIENT',2,'0x00523c80']])
        self.assertEqual(refs['0x00518d48'],[['CLIENT',2,'0x00523fd0']])

    def test_success_and_release(self):
        t = self.report['trials'][0]
        self.assertEqual(t['keys'],list(range(9)))
        self.assertEqual(t['capacity'],16)
        self.assertEqual(t['allocations'],[200,160,320,640,1280,2560])
        self.assertEqual(t['releases'],[160,320,640,1280,200])
        self.assertEqual(t['stop'],'0x004134a8')
        self.assertEqual(t['selected_calls'][-1]['entry'],'0x008d45d8')
        self.assertEqual(t['selected_calls'][-2]['jal'],'0x0042047c')

    def test_saved_returns_and_abort(self):
        failed = self.report['trials'][1:]
        self.assertEqual(len(failed),5)
        for n,t in enumerate(failed,1):
            self.assertEqual(t['stop'],'0x0012de58')
            pcs = list(t['saved_return_pcs'].values())
            self.assertEqual(pcs[:-1],list(map(hx,(0x512618,0x4134a8,0x42044c,
                0x41dc4c,0x4429b0,0x442e50,0x444e28))))
            self.assertEqual(pcs[-1],hx(0x444c44 if n==1 else 0x444c5c))
            self.assertEqual(len(t['lookups']),21)
            self.assertEqual(int(t['lookups'][-1],16),int(pcs[-1],16)-1)
            self.assertEqual(t['marker'],37)
            self.assertFalse(t['message_released'])
            self.assertEqual(t['queue_count'],0)
            self.assertEqual(t['keys'],list(range(0 if n==1 else 1<<(n-2))))

    def test_queue_and_flag_controls(self):
        empty,one,two = self.report['controls']
        self.assertEqual([t['queue_count'] for t in (empty,one,two)],[0,1,1])
        self.assertEqual([t['stop'] for t in (empty,one,two)],
                         ['0x004134a8','0x0051262c','0x00413c48'])
        for t in (empty,one,two):
            self.assertEqual(t['keys'],[])
            self.assertEqual(t['lookups'],[])

    def test_no_stream_evidence(self):
        for pc in ROOTS:
            self.assertEqual(self.report['relocations'][hx(pc)],[])
            self.assertIn(hx(pc),self.report['lifecycle']['misses_all'])

    def test_launcher_and_child_constructors(self):
        cases = self.report['launcher_trials']
        self.assertEqual(len(cases),6)
        for t in cases:
            self.assertEqual(t['saved_return_pcs']['0x0037fff0'],'0x001016cc')
            self.assertEqual(len(t['supplied_subconstructors']),39)
            calls = t['selected_calls'][:8]
            self.assertEqual([c['entry'] for c in calls],list(map(hx,(
                 0x512530,0x40ad18,0x442518,0x444738,0x444800,0x4448c8,0x444990,0x800418))))
            self.assertEqual(calls[2]['jal'],'0x0040b258')
            self.assertEqual(calls[2]['a0'],'0x0037e8e8')
            self.assertEqual(calls[6]['a0'],'0x0037ece8')


if __name__=='__main__':
    unittest.main()
