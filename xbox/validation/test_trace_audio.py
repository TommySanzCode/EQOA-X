"""Failure injection for xemu's local, atomic capture manifest."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from xemu_smoke import NATIVE  # Include the same audio helper as console_run.
from startup_trace import TraceAudio


class TraceAudioTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        self.qmp = Mock()
        self.qmp.execute.return_value = 'done'
        self.wav = TraceAudio(self.qmp, base/'output.wav', base)

    def test_transient_report_lock_only_retries_local_save(self):
        import os
        replace = os.replace
        def delayed(src, dst):
            if delayed.first:
                delayed.first = False
                raise PermissionError('temporarily held')
            return replace(src,dst)
        delayed.first = True
        with patch('audio_capture.os.replace',side_effect=delayed) as save:
            self.assertEqual(self.wav._call('status'), 'done')
            self.assertEqual(save.call_count, 2)
        self.qmp.execute.assert_called_once()
        self.assertEqual(json.loads(self.wav.report_path.read_bytes()), self.wav.report)
        self.assertFalse(self.wav.report_path.with_suffix('.tmp').exists())

    def test_permanent_failure_propagates(self):
        with patch('startup_trace.time.sleep'), patch('audio_capture.os.replace',side_effect=PermissionError) as save:
            with self.assertRaises(PermissionError):
                self.wav._call('status')
            self.assertEqual(save.call_count, 50)
        self.qmp.execute.assert_called_once()
        self.assertFalse(self.wav.report_path.exists())

    def test_other_io_errors_do_not_retry(self):
        with patch('audio_capture.os.replace',side_effect=OSError('disk full')) as save:
            with self.assertRaisesRegex(OSError, 'disk full'):
                self.wav._call('status')
            save.assert_called_once()
        self.qmp.execute.assert_called_once()


if __name__=='__main__':
    unittest.main()
