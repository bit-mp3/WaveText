from pathlib import Path
from string import Formatter
import tempfile
import tkinter as tk
import unittest

from i18n import Choice, UI_LANGUAGES, localized_note, set_language, tr, translated
from library_state import FolderState, LibraryState
from messages import MESSAGES


class LanguageTests(unittest.TestCase):
    def setUp(self):
        set_language('ru')
        self.addCleanup(set_language, 'ru')

    def test_translations_keep_placeholders_and_unique_control_labels(self):
        def fields(text):
            return sorted((field, spec, conv) for _, field, spec, conv in Formatter().parse(text)
                          if field is not None)

        for code in UI_LANGUAGES:
            labels = {}
            for source in MESSAGES:
                with self.subTest(code=code, source=source):
                    text = translated(source, code)
                    self.assertTrue(text.strip())
                    self.assertEqual(fields(text), fields(source))
                    if code != 'ru':
                        self.assertNotRegex(text, '[а-яА-ЯёЁ]')
                    if '{' not in source:
                        self.assertNotIn(text, labels, labels.get(text))
                        labels[text] = source

    def test_choice_preserves_key_when_labels_change(self):
        root = tk.Tcl()
        choice = Choice(root, {'Быстрая': 'base', 'Точнее': 'small'}, 'Точнее')
        set_language('es')
        choice.refresh()
        self.assertEqual(choice.get(), 'Точнее')
        self.assertEqual(root.getvar(str(choice)), 'Preciso')
        root.setvar(str(choice), 'Rápido')
        set_language('en')
        choice.refresh()
        self.assertEqual(choice.get(), 'Быстрая')
        self.assertEqual(root.getvar(str(choice)), 'Fast')

    def test_notes_translate_in_both_directions_without_editing_user_text(self):
        note = 'Текст из LRCLIB сохранён рядом с песней. Метки для проверки: 3.'
        set_language('en')
        english = localized_note(note)
        self.assertIn('LRCLIB', english)
        self.assertIn('Timestamps to review: 3.', english)
        set_language('es')
        spanish = localized_note(english)
        self.assertIn('Tiempos por revisar: 3.', spanish)
        title = 'Песня {1} (demo).flac'
        self.assertIn(title, tr('Текст из {0} сохранён рядом с песней.', title))
        self.assertEqual(localized_note(title), title)
        set_language('ru')
        self.assertEqual(localized_note(spanish), note)

    def test_language_round_trip_preserves_legacy_filter_and_draft(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory).resolve()
            track = folder / 'Песня.flac'
            path = folder / 'state.json'
            path.write_text('{}', encoding='utf-8')
            state = LibraryState(path)
            self.assertIsNone(state.ui_language)
            state.ui_language = 'es'
            state.active = folder
            state.folders[folder] = FolderState(track=track, filter='Без текста')
            state.drafts[track] = ('Mi canción', [], [], [], [], {}, frozenset())
            state.save()
            restored = LibraryState(path)
            self.assertEqual(restored.ui_language, 'es')
            self.assertEqual(restored.folders[folder].filter, 'Без текста')
            self.assertEqual(restored.drafts[track], state.drafts[track])
