"""Trace the EE wrapper and the MCSERV reply word across consecutive calls."""
import copy
import hashlib
import json
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_platform import EE, Machine, PACKET, signed, evidence as ev

WRAPPER, OUTBUF, SHARED, INBUF = 0x1142b0, 0x165fc0, 0x12c0, 0x32d0


class CardReply(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = ev.PlatformEvidence()
        cls.builds = json.loads((ev.OUT/'platform_card.json').read_bytes())['service_builds']

    def test_wrapper_references(self):
        # Aligned raw pointers and direct J/JAL. Indirect references can escape this check.
        hits = []
        for base,code in self.e.loads.items():
            for offset in range(0,len(code)-3,4):
                if ev.word(code,offset) in (WRAPPER,0x08000000 | WRAPPER>>2,0x0c000000 | WRAPPER>>2):
                    hits.append(base+offset)
        self.assertEqual(hits,[0x155138])
        self.assertEqual(self.e.literal(self.e.read(0x155134)),'sceMcUdCheckNewCard')

    def driver(self,build):
        def make(file,digest,ranges):
            raw = (ev.DISC/build['directory']/(file+'.IRX')).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),digest)
            (_,_,code), = ev.segments(raw)
            def fetch(pc):
                self.assertTrue(any(lo<=pc<hi for lo,hi in ranges),hex(pc))
                return ev.word(code,pc)
            image = copy.copy(self.e)
            cpu = EE(image)
            image.read = fetch
            return cpu,ev.irx(file+'.IRX',raw)['tables']
        service,imports = make('MCSERV',build['service'],[(0x33c,0x650),(0x704,0x728),(0xf74,0xfa4)])
        manager,exports = make('MCMAN',build['manager'],[(0xee88,0xef10),(0xf974,0xf9a4),(0xfb20,0xfb30)])
        entries = {t['offset']-0xa0+20+8*i:(t['library'],n) for t in imports
                   if t['kind']=='import' for i,n in enumerate(t['values'])}
        methods, = [t['values'] for t in exports if t['kind']=='export' and t['library']=='mcman']
        for a,n in ((0x1244,53),(0x1204,24),(0x119c,7),(0x123c,45)):
            self.assertEqual(entries[a],('mcman',n))
        self.assertEqual([entries[a] for a in (0x1170,0x1168)],[('thsemap',8),('thsemap',6)])
        self.assertEqual([int(methods[n],16) for n in (24,53)],[0xee88,0xfb20])
        # The two managers have different data layouts at the same export offsets.
        delta = 0 if build['directory']=='MODULES' else 0x110
        manager.store(0x25028+delta,19)
        manager.store(0x27088+delta,0)  # only idle branch of manager import 24
        trace = []
        def service_call(pc,r):
            lib,n = entries[pc]
            trace.append((lib,n,service.read(0x375c)))
            if lib=='thsemap':
                self.assertEqual(r[4],19)
                r[2] = 0
            elif n in (53,24):
                r[2] = signed(manager.run(int(methods[n],16)))
            elif n==45:
                self.assertEqual(r[4:7],[1,2,4])
                r[2] = 0x5a123456
            elif n==7:
                self.assertEqual(r[4],0)
                r[2] = -4
            else:
                self.fail('unexpected service')
        for pc in (0x1244,0x1204,0x119c,0x123c,0x1170,0x1168):
            service.hooks[pc] = lambda r,pc=pc:service_call(pc,r)
        return service,manager,trace

    def test_prior_replies(self):
        for build in self.builds:
            service,manager,trace = self.driver(build)
            packet = struct.pack('<12I',*range(12))
            def send(command,payload):
                trace.clear()
                service.visited.clear()
                service.mem[INBUF:INBUF+48] = payload
                addr = service.run(0x33c,command,INBUF,48)
                self.assertEqual(addr,SHARED)
                self.assertEqual(service.read(0x375c),0)
                case = {0x33:45,3:7}.get(command)
                self.assertEqual(0x614 in service.visited,case is not None)
                self.assertEqual(trace,[('mcman',53,0),('thsemap',8,0)]+
                                 ([('mcman',case,1)] if case else [])+
                                 [('mcman',24,1),('mcman',53,1),('thsemap',6,1)])
                return signed(service.read(addr))

            ee = Machine(self.e)
            ee.spans.append((OUTBUF,4))
            def rpc(r):
                self.assertEqual(r[4:12],[0x164a00,0x35,0,PACKET,48,OUTBUF,4,0])
                self.assertEqual(ee.read(r[29]),0)
                self.assertEqual(ee.read(PACKET,48).to_bytes(48,'little'),request)
                ee.store(OUTBUF,send(r[5],request))
                r[2] = 0
            ee.hooks[ev.CARD_RPC] = rpc
            for prev,expected in ((None,0),(0x33,0x5a123456),(3,-4)):
                if prev:
                    self.assertEqual(send(prev,packet),expected)
                for cmd in (0x34,0x36):
                    self.assertEqual(send(cmd,bytes(48)),expected)
                for request in (packet,bytes(48),b'\xa5'*48):
                    ee.store(PACKET,int.from_bytes(request,'little'),48)
                    ee.store(OUTBUF,0xdeadbeef)
                    self.assertEqual(signed(ee.run(WRAPPER)),expected)
                    self.assertNotIn(0xf74,service.visited)
            self.assertIn(0xef08,manager.visited)
            print(build['directory'],'steps EE, MCSERV, MCMAN',ee.steps,service.steps,manager.steps)

    def test_failed_transport(self):
        ee = Machine(self.e)
        logged = []
        ee.hooks[ev.CARD_RPC] = lambda r:r.__setitem__(2,-9)
        ee.hooks[0x13e0a0] = lambda r:logged.append(self.e.literal(r[4]))
        self.assertEqual(signed(ee.run(WRAPPER)),-1)
        self.assertEqual(logged,['sceMcUdCheckNewCard RPC faild\n'])


if __name__=='__main__':
    unittest.main()
