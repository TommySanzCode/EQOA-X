"""MODULES driver probes use immutable IRX words and artificial device events."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from audio_legacy import CHUNK, MODE, REPORT, SECTOR, LegacyWorker, inventory, simulate


class LegacyTests(unittest.TestCase):
    def test_cd_retry_and_mode(self):
        driver = LegacyWorker()
        driver.setup(CHUNK)
        driver.reject = 2
        self.assertEqual(driver.word(MODE),0xffffffff)
        self.assertEqual(driver.run(0x1090,0,0x200000,CHUNK),CHUNK)
        self.assertEqual(driver.word(MODE),0)
        request = (SECTOR,16,0x200000)
        self.assertEqual(driver.events,[
            ('reject',*request),('volume',557,0),('volume',559,0),
            ('reject',*request),('request',*request),('volume',557,3763),
            ('volume',559,3763),('sync',)])
        self.assertEqual(driver.run(0x1090,0,0x200000,CHUNK),0)
        self.assertEqual(len(driver.events),8)

    def test_priming_and_hold(self):
        for n,store in ((0,'0x6f8'),(1,'0x750'),(2,'0xa88')):
            row = simulate('test',n*CHUNK+CHUNK-1,hold=3)
            self.assertEqual(row['requests'],n+1)
            self.assertEqual(row['submits'],2 if n==2 else 0)
            self.assertEqual(row['positions'],4 if n==2 else 0)
            self.assertEqual(row['exit_store'],store)

    def test_disc(self):
        result = inventory()
        self.assertEqual(result,json.loads(REPORT.read_bytes()))
        self.assertEqual(result['module_versions'],{'MODULES':'0x193','MODULES2':'0x193'})
        self.assertEqual(result['submits'],16257)
        self.assertEqual([r['submits'] for r in result['rows'] if r['bytes']<0x40000],[4,7,5,5])
        self.assertTrue(all(r['exit_store']=='0xa88' for r in result['rows']))


if __name__=='__main__':
    unittest.main()
