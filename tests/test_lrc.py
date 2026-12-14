from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from lyrics import countdown_starts, format_stamp, parse_lyrics, read_lrc, render_lrc, save_lrc


class LrcTest(unittest.TestCase):
    def test_round_trip_word_timing(self):
        lines = parse_lyrics('Свет,  вода!\nUna canción')
        marks = [[1040, 1740], [3210, 3800]]
        result = render_lrc(lines, marks, enhanced=True)
        self.assertIn('Свет,  <00:01.74>вода!', result)
        with TemporaryDirectory(dir=Path(__file__).parent) as directory:
            path = Path(directory) / 'Песня.lrc'
            save_lrc(path, result, replace_existing=False)
            saved = read_lrc(path)
            self.assertEqual(saved.marks, marks)
            self.assertEqual([line.text for line in saved.lines], [line.text for line in lines])
            with self.assertRaises(FileExistsError):
                save_lrc(path, 'Another version', replace_existing=False)
            self.assertEqual(path.read_text(encoding='utf-8'), result)

    def test_countdown_only_for_long_pauses(self):
        marks = [[10000], [20990], [34000]]
        cues = countdown_starts([row[0] for row in marks], [11000, 24000, 35000])
        self.assertEqual(cues, {0: 7000, 2: 31000})
        result = render_lrc(parse_lyrics('First\nSecond\nThird'), marks, False, cues)
        self.assertIn('[00:31.00]3\n[00:32.00]2\n[00:33.00]1\n[00:34.00]Third', result)
        self.assertNotIn('<', result)

    def test_rounding_across_minute_boundary(self):
        self.assertEqual(format_stamp(59994), '00:59.99')
        self.assertEqual(format_stamp(59995), '01:00.00')
