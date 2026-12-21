"""Self-contained checks for the numeric performance report. No lab disk required."""
import unittest

from check_session import parse


def report(version):
    lines = [
        'Frontiers original Xbox', 'Graphics revision ' + version,
        'Intervals 30', 'Elapsed ms 1000', 'Gameplay FPS 30.0',
        'Median ms 32', '99th percentile ms 55', 'Worst ms 55',
        'Frames >= 100 ms 0', 'File read failures 0', 'Lowest sampled free KiB 7000',
        'Read ms 0', 'GPU wait ms 42',
        'Order   network movement music sky scenery actors effects overlay HUD flip',
        'Totals 10 20 5 40 220 340 20 45 50 250', 'Worst   1 1 0 4 14 21 1 1 3 9',
        'Worst frame actor draws 21', 'Worst frame scenery draws 50',
        'Worst frame vertices 8300', 'Worst frame triangles 4050',
    ]
    if version != '06':
        lines[13:13] = ['Vblank wait ms 170', 'Worst frame vblank ms 5',
                        'Command reset ms 6', 'Worst frame command reset ms 2']
    return ('\r\n'.join(lines) + '\r\n').encode('ascii')


class SessionChecks(unittest.TestCase):
    def test_builds(self):
        for rev in ('06', '06a', '06b', '06c', '06d', '06e', '06f', '06g', '07a', '07b', '07c', '07d', '07e', '08a', '08b', '08c', '09a', '11', '12b', '13b', '14a'):
            with self.subTest(rev=rev):
                result = parse(report(rev))
                self.assertEqual(result['revision'], rev)
                self.assertEqual(result['fps'], 30)
                self.assertEqual(result['slow_ms']['actors'], 21)
                if rev == '06':
                    self.assertNotIn('vblank_ms', result)
                else:
                    self.assertEqual(result['vblank_ms'], 170)
                    self.assertEqual(result['slow_reset_ms'], 2)

    def test_rejected_reports(self):
        valid = report('06f')
        for invalid in (report('08d'), report('08z'), report('08b').replace(b'Vblank wait ms',b'Blank wait ms'),
                        report('08c').replace(b'Worst frame command reset ms 2',b'Worst frame command reset ms 7'),
                        report('06x'), report('06').replace(b'06', b'06b'),
                        valid.replace(b'reset ms 2', b'reset ms 7'),
                        valid.replace(b'FPS 30.0', b'FPS 31.0'),
                        valid + b'Vblank wait ms 60\r\n',
                        valid.replace(b'Worst ms 55', b'Worst ms 30')):
            with self.assertRaises(ValueError):
                parse(invalid)


if __name__ == '__main__':
    unittest.main()
