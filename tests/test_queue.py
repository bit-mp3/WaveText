from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from batch import BatchOptions, process_folder
from online_lyrics import LyricsMatch


class QueueTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()
        self.pause, self.stop = Event(), Event()
        self.started, self.resume = Event(), Event()
        self.calls = []
        self.results = []
        self.updated = []
        self.audios = [self.folder / f'{i}.flac' for i in range(5)]
        for audio in self.audios:
            audio.touch()
        self.audios[0].with_suffix('.lrc').write_bytes(b'[00:01.00]Original')
        self.options = BatchOptions('ru', 'small', False, False, True)

    def load(self, *_):
        pass

    def run_model(self, path, lines, *_):
        self.calls.append(path)
        return [[0] * len(line.words) for line in lines], [1500] * len(lines), 0

    def find(self, path, *, cancelled):
        self.started.set()
        if not self.resume.wait(4):
            raise RuntimeError('Test lookup stalled')
        return LyricsMatch('Remote lyrics', 'Test')

    def _process(self):
        model = SimpleNamespace(load=self.load, run=self.run_model)
        with patch('batch.prepare_audio', side_effect=lambda path, _: path):
            self.results.append(process_folder(
                self.folder, self.folder / 'sample.wav', model, self.options, self.stop,
                lambda _: None, paused=self.pause, search=self, changed=self.updated.append,
                selected=frozenset(self.audios)))

    def _start(self):
        self.thread = Thread(target=self._process, daemon=True)
        self.thread.start()
        self.addCleanup(self._release)

    def _release(self):
        self.stop.set()
        self.resume.set()
        self.thread.join(4)

    def _finish(self):
        self.thread.join(5)
        self.assertFalse(self.thread.is_alive())
        self.assertEqual(len(self.results), 1)
        self.assertEqual(self.audios[0].with_suffix('.lrc').read_bytes(), b'[00:01.00]Original')
        return self.results[0]

    def test_pause_resume_both_sources(self):
        self.audios[1].with_suffix('.txt').write_text('Local words')
        self.pause.set()
        self._start()
        self.assertFalse(self.started.wait(.3))
        self.assertFalse(self.calls)
        self.pause.clear()
        self.assertTrue(self.started.wait(4))
        self.resume.set()
        report = self._finish()
        self.assertFalse(report.cancelled)
        self.assertEqual(sum(e.outcome == 'saved' for e in report.entries), 4, report.entries)
        self.assertCountEqual(self.calls, self.audios[1:])

    def test_cancel_during_pause(self):
        self._start()
        self.assertTrue(self.started.wait(4))
        self.pause.set()
        self.resume.set()
        self.thread.join(.35)
        self.assertTrue(self.thread.is_alive())
        self.assertFalse(self.calls)
        self.assertLessEqual(sum(s.state == 'search' for s in self.updated), 2)
        self.stop.set()
        self.assertTrue(self._finish().cancelled)
        self.assertFalse(self.calls)

    def test_model_failure_releases_paused_workers(self):
        self.audios[1].with_suffix('.txt').write_text('Local words')
        def fail(*_):
            self.started.wait(4)
            self.pause.set()
            self.resume.set()
            raise ValueError('Model unavailable')
        self.load = fail
        self._start()
        report = self._finish()
        self.assertTrue(any(entry.outcome == 'error' for entry in report.entries))
        self.assertFalse(self.calls)
