"""WaveText UI locale. Song languages, file names and lyrics are independent."""
import locale
import re
import sys
import tkinter as tk
from tkinter import ttk

from messages import MESSAGES


UI_LANGUAGES = {'ru': 'Русский', 'en': 'English', 'es': 'Español'}
LYRICS_PROVIDERS = ('LRCLIB', 'Lyrics.ovh', 'Better Lyrics', 'LyricsHub', 'Pesni.net')
_COLUMNS = {'en': 0, 'es': 1}
_language = 'ru'


def system_language():
    if sys.platform == 'win32':
        import ctypes
        lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3ff
        return {0x19: 'ru', 0x0a: 'es'}.get(lang_id, 'en')
    code = (locale.getlocale()[0] or 'en').split('_')[0]
    return code if code in UI_LANGUAGES else 'en'


def set_language(code):
    global _language
    if code not in UI_LANGUAGES:
        raise ValueError(f'Unsupported interface language: {code}')
    _language = code


def translated(source, language):
    if language == 'ru' or source not in MESSAGES:
        return source
    return MESSAGES[source][_COLUMNS[language]]


def tr(source, *values):
    # Background jobs use the locale code without calling Tk from a worker.
    template = translated(source, _language)
    return template.format(*values) if values else template


class ReportText(str):
    """Keep live report data string-compatible while retaining the original arguments."""

    def __new__(cls, source, *values):
        result = super().__new__(cls, tr(source, *values))
        result.source = source
        result.values = values
        return result

    def render(self):
        return tr(self.source, *(v.render() if isinstance(v, ReportText) else v for v in self.values))


class Choice(tk.StringVar):
    """Keep canonical keys in application code and localized labels in Tk."""

    def __init__(self, master, options, initial):
        self.keys = tuple(options)
        self.labels = tuple(map(tr, self.keys))
        super().__init__(master, value=tr(initial))

    def get(self):
        return self.keys[self.labels.index(super().get())]

    def set(self, value):
        super().set(self.labels[self.keys.index(value)])

    def refresh(self, *menus):
        key = self.get()
        self.labels = tuple(map(tr, self.keys))
        for menu in menus:
            menu.configure(values=self.labels)
        self.set(key)


def relabel_controls(root, old_language):
    """Only update static chrome. Data cells and bound fields are refreshed by their owners."""
    captions = {translated(key, old_language): tr(key) for key in MESSAGES if '{' not in key}

    def visit(widget):
        if isinstance(widget, (ttk.Button, ttk.Checkbutton, ttk.Radiobutton, ttk.Label)):
            if not widget.cget('textvariable'):
                current = str(widget.cget('text'))
                if current in captions:
                    widget.configure(text=captions[current])
        elif isinstance(widget, ttk.Notebook):
            for tab in widget.tabs():
                title = widget.tab(tab, 'text')
                if title in captions:
                    widget.tab(tab, text=captions[title])
        elif isinstance(widget, ttk.Treeview):
            for column in ('#0', *widget['columns']):
                title = widget.heading(column, 'text')
                if title in captions:
                    widget.heading(column, text=captions[title])
        elif isinstance(widget, tk.Toplevel):
            if widget.title() in captions:
                widget.title(captions[widget.title()])
            widget.event_generate('<<LanguageChanged>>')
        for child in widget.winfo_children():
            visit(child)

    visit(root)


_NOTE_KEYS = {translated(key, lang): key for key in MESSAGES if '{' not in key for lang in UI_LANGUAGES}


def _note_patterns():
    # Older libraries store fully formatted strings. Only parse known application
    # messages at sentence boundaries, never arbitrary file names or lyrics.
    provider = '(' + '|'.join(map(re.escape, LYRICS_PROVIDERS)) + ')'
    signatures = {
        'Текст из {0} сохранён рядом с песней.': provider,
        'Метки для проверки: {0}.': r'(\d+)',
        'Загрузка модели. {0}': r'([\s\S]+)',
        '{0} временно недоступен. Повторите поиск позже.': provider,
        '{0} ограничил частоту запросов. Повторите поиск позже.': provider,
        '{0} вернул ошибку HTTP {1}.': provider,
        'Связь с {0} недоступна.': provider,
        '{0} вернул ответ, который не удалось прочитать.': provider,
        '{0} вернул ответ неожиданного формата.': provider,
    }
    for key, first in signatures.items():
        for lang in UI_LANGUAGES:
            pattern = re.escape(translated(key, lang))
            pattern = pattern.replace(re.escape('{0}'), first).replace(re.escape('{1}'), r'(\d{3})')
            yield key, re.compile(pattern + r'(?= |$)')


_NOTE_PATTERNS = tuple(_note_patterns())


def localized_note(note):
    """Translate a live report or a saved sequence of provider and timing messages."""
    if isinstance(note, ReportText):
        return note.render()
    if not note:
        return ''
    parts = []
    offset = 0
    while offset < len(note):
        for key, pattern in _NOTE_PATTERNS:
            match = pattern.match(note, offset)
            if match:
                parts.append(tr(key, *match.groups()))
                offset = match.end() + 1
                break
        else:
            tail = note[offset:]
            parts.append(tr(_NOTE_KEYS.get(tail, tail)))
            break
    return ' '.join(parts)
