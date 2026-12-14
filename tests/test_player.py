import unittest

from wave_style import lyric_inset


class LyricLayoutTests(unittest.TestCase):
    def test_short_or_unbreakable_line_uses_full_width(self):
        for line in ('', 'До рассвета', 'abcdefghijklm', 'a ' * 12):
            with self.subTest(line=line):
                self.assertEqual(lyric_inset(line, 120, lambda text: len(text) * 10), 0)

    def test_balance_two_lines_without_orphaning_last_word(self):
        text = 'На реке горят огни'
        width = 145
        inset = lyric_inset(text, width, lambda s: len(s) * 10)
        usable = width - 2 * inset
        self.assertGreaterEqual(usable, len('горят огни') * 10)
        self.assertLess(usable, len('На реке горят') * 10)

    def test_cannot_fit_two_lines_at_any_word_boundary(self):
        self.assertEqual(lyric_inset('о путешествиях', 100, lambda s: len(s) * 10), 0)
