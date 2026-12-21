"""Integrated BSP, mesh, controller and loader replays against original words."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools import scene_physics_audit as scene, stream_physics as stream
from tools.map_systems import OUT


def replay(name,run):
    data = run()
    if (json.dumps(data,indent=2)+'\n').encode()!=(OUT/(name+'.json')).read_bytes():
        raise AssertionError(name+' diverged from the stored capture')
    return data


class Boundaries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = replay('scene_physics',scene.audit)

    def test_predicates(self):
        self.assertEqual(list(self.report['predicates']['positive'].values()),
                         [128,30,480,384,384,384])
        self.assertTrue(scene.liquids(0x10)['IsUnderLiquid'])
        self.assertFalse(scene.liquids(0x10|0x80)['IsUnderLiquid'])
        self.assertTrue(scene.liquids(0x10|0x80)['IsInLava'])
        self.assertTrue(scene.liquids(0x10|0x80)['IsInSlime'])
        self.assertFalse(scene.liquids(0x2000)['IsInMud'])

    def test_same_transition_different_floor(self):
        for i,mask in ((0,2),(2,4)):
            air,floor = self.report['sites'][i:i+2]
            for a,b in zip(air['samples'],floor['samples']):
                self.assertEqual(a['events'][0]['fraction'],b['events'][0]['fraction'])
                self.assertEqual(a['events'][0]['mask'],mask)
                self.assertEqual([q['value'] for q in b['events'][-4:]],[0,0,0,mask])
                self.assertTrue(a['move']['flags']&0x18fc)
                self.assertFalse(b['move']['flags']&0x18fc)
                self.assertTrue(b['move']['flags']&1)
            self.assertEqual(air['samples'][1]['events'][0]['fraction'],.5)
        self.assertEqual([a['move']['flags'] for a in self.report['sites'][0]['samples']],
                         [0xc0,0x80,0x80])

    def test_skitter_on_lava(self):
        case = self.report['sites'][3]['samples'][2]
        solids = case['events'][1:-4]
        self.assertEqual(case['move']['flags'],0x403)
        self.assertEqual([s['triangle'] for s in solids],[(975,2,0,2),None,(975,2,0,2),None])
        self.assertEqual(solids[0]['hit'][0],0.)

    def test_continuous_commands(self):
        local,remote = self.report['sites'][3]['runs']
        for r,n in ((local,3),(remote,1)):
            self.assertEqual([len(f['substeps']) for f in r['frames']],[n]*3)
        self.assertEqual([f['state']['flags'] for f in local['frames']],[0x401,0x410,0x10])
        self.assertEqual([f['state']['flags'] for f in remote['frames']],[0x401,0x20,0x20])
        self.assertEqual(self.report['baseline']['queries'],{'solid':168,'flags':224})
        self.assertEqual(self.report['baseline']['substeps'],56)


class LiveScene(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames = replay('stream_physics',stream.audit)['frames']

    def test_handle_reuse(self):
        self.assertEqual([self.frames[i]['handles'] for i in (5,7,9,15,16)],
                         [[0,1,2],[0,-1,2],[-1,-1,2],[0,-1,2],[0,1,2]])
        for a,b in zip(self.frames,self.frames[1:]):
            self.assertEqual(b['clock']-a['clock'],24)
            self.assertEqual(b['stamp']-a['stamp'],10)

    def test_route_and_winners(self):
        sphere,ray = self.frames[5]['probes'][:2]
        self.assertEqual(sphere['route'],[(0,496),(0,491),(0,492)])
        self.assertEqual(sphere['triangle'],(491,77,6,4))
        self.assertEqual(ray['triangle'],self.frames[9]['probes'][1]['triangle'])
        self.assertEqual(ray['triangle'][:2],(492,98))
        self.assertEqual(self.frames[9]['probes'][0]['triangle'],ray['triangle'])
        self.assertLess(sphere['hit'][0],ray['hit'][0])
        for f in self.frames:
            self.assertEqual(f['probes'][2]['hit'] is not None,496 in f['resident'])

    def test_floor_loss_and_reload(self):
        self.assertEqual([s['tick'] for s in self.frames if s['landing']==16],[5,17])
        self.assertEqual([s['tick'] for s in self.frames if s['state']['flags']&1],[5,6,7,17])
        self.assertEqual(self.frames[-1]['state']['flags'],0x403)
        y = [s['state']['position'][1] for s in self.frames]
        self.assertTrue(all(b<a for a,b in zip(y[6:15],y[7:16])))
        self.assertGreater(y[16]-y[15],.48)


if __name__=='__main__':
    unittest.main()
