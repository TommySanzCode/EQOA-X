"""Linked BOOT choice, BGM reservation and disc VO filename evidence."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.vo_audit import verify


class VoiceSelection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = verify()

    def test_module_retry(self):
        clean,retried,_ = self.report['trials']
        self.assertEqual(self.report['direct_sites']['0x008b68b8'],['0x00100318'])
        self.assertEqual([len(x['loads']) for x in (clean,retried)],[15,19])
        for t,n in ((clean,1),(retried,3)):
            for name in ('CDSTREAM','SNDDRV'):
                selected = [x for x in t['loads'] if name+'.IRX' in x['path']]
                self.assertEqual(len(selected),n)
                self.assertEqual([x['path'] for x in selected],
                                 ['cdrom0:\\MODULES2\\'+name+'.IRX;1']*n)
                self.assertEqual(sum(x['result']<0 for x in selected),n-1)
            self.assertEqual(t['version_writes'],[1])

    def test_arena_delivery(self):
        clean,retried,_ = self.report['trials']
        self.assertEqual(clean['delivery'],retried['delivery'])
        self.assertEqual(clean['requests'],[0x40000])
        self.assertEqual(clean['delivery']['rings'],['0x00005040','0x00025040'])
        self.assertEqual(clean['cursor'],'0x00045040')
        self.assertEqual(clean['delivery']['command'],13)

    def test_bind_failure(self):
        t = self.report['trials'][-1]
        self.assertEqual(t['result'],'0xffffffff')
        self.assertEqual(t['requests'],[])
        self.assertEqual(t['delivery'],{})
        self.assertEqual(t['base'],'0x00000000')

    def test_voice_basenames(self):
        t = self.report['filenames']
        self.assertEqual((t['files'],len(t['voices'])),(143,44))
        self.assertEqual(t['voice_name_matches'],[])
        self.assertEqual(len(t['basename_counts']),25)
        self.assertEqual(sum(t['basename_counts'].values()),260)
        music = Path(__file__).resolve().parents[1]/'extracted'/'MUSIC'
        self.assertLessEqual(set(t['basename_counts']),{p.name.lower() for p in music.rglob('*.BGM')})


if __name__=='__main__':
    unittest.main()
