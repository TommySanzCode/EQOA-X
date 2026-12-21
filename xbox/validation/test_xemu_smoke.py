"""Host tests. No emulator, controller or network activity."""
import struct
import unittest
from unittest.mock import patch

import observer
import xemu_smoke as smoke


def block(address=0x83ec0000, sequence=2):
    values=[0]*32
    values[:8]=[0x314c5752,1,32,sequence,2,0,60,1]
    values[12:16]=[address,640,480,2560]
    values[18:22]=[1,256,(-512)&0xffffffff,128]
    return struct.pack('<32I',*values)


class Smoke(unittest.TestCase):
    def test_link_map(self):
        root=smoke.OLD
        pin=smoke.file_pin(root/'bin/default.xbe',root/'main.map')
        self.assertEqual(pin['observer'],0xcdab90)
        self.assertEqual(pin['guard']['address'],0x11000)
        self.assertEqual(pin['xbe_sha256'],
                         'd73b82e676f4eb8f43dbba67f01d54a3d1636c685907825c12f889e70164d6e1')
        self.assertTrue(smoke.contains_xbe(root/'media_x/zwl1_a.iso',root/'bin/default.xbe'))

    def test_modes(self):
        for enter in ('start','a'):
            rows=smoke.scenario(False,-32768,enter)['steps']
            self.assertEqual([r['name'] for r in rows],
                             ['title','world','walk','orbit','map','return_world','pause','resume'])
            self.assertEqual([r['buttons']['names'][0] for r in rows
                              if 'names' in r.get('buttons',{})],
                             [enter,'back','back','start','b'])

    def test_state(self):
        self.assertEqual(observer.decode(block())['walker'],[1.0,-2.0,.5])
        for raw in (block()[:-4],block(0),block(0x83ff0000),block(sequence=3),bytes(128)):
            with self.assertRaises(ValueError):
                observer.decode(raw)

    def test_mapping_delay(self):
        guard=bytes(range(32))
        pin=dict(observer=0xcdab90,guard=dict(address=0x11000,bytes=guard.hex()))
        with patch.object(observer,'_pin',pin),patch.object(observer,'_ready',False):
            with patch.object(observer,'read',side_effect=[guard,RuntimeError('Invalid addr')]):
                self.assertEqual(observer.state(None)['available'],0)
            with patch.object(observer,'read',side_effect=[guard,block(),block()]):
                self.assertEqual(observer.state(None)['available'],1)
            with patch.object(observer,'read',side_effect=[guard,RuntimeError('Invalid addr')]):
                with self.assertRaises(RuntimeError):
                    observer.state(None)
            with patch.object(observer,'read',return_value=bytes(32)):
                with self.assertRaises(ValueError):
                    observer.state(None)


if __name__=='__main__':
    unittest.main()
