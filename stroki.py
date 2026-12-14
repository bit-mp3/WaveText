from bisect import bisect_right
from collections import Counter
from dataclasses import replace
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
import os
import sys
import tempfile
import tkinter as tk
from tkinter import filedialog, font, messagebox, ttk

from i18n import Choice, UI_LANGUAGES, localized_note, relabel_controls, set_language, system_language, tr
from audio_engine import (AUDIO_EXTENSIONS, COVER_SIZE, Aligner, Playback, prepare_audio,
                          read_cover, read_track_details, track_label)
from batch import SONG_LABELS, BatchOptions, BatchReport, FolderSong, inspect_folder, process_folder
from library_actions import (audit_card, copy_tracks, find_duplicates, move_music, plan_copy,
                             recycle_music, search_inventory, search_words)
from library_state import FolderState, LibraryState, default_state_path
from lyrics import (COUNTDOWN_SECONDS, TimingWarnings, countdown_starts, format_stamp, parse_lyrics,
                    parse_stamp, read_lrc, read_lyrics, render_lrc, save_lrc)
from music_browser import chrome_download_folder, verify_flac
from music_manager import MusicManager
from online_lyrics import LyricsSearch
from studio_dialogs import show_lyric_versions, show_operation_notes, show_report
from track_panel import TrackPanel
from wave_style import (BG, EDGE, EDITOR, GRID, INK, MONO, MUTED, PALETTES, PANEL,
                        TYPE, WAVE, apply_style, bind_select_all, lyric_inset, mix)


APP_NAME = 'WaveText'
ASSETS = Path(__file__).resolve().parent / 'assets'
VINYL = '2-Groove'
LANGUAGES = {'Русский': 'ru', 'Английский': 'en', 'Испанский': 'es', 'Французский': 'fr',
             'Немецкий': 'de', 'Итальянский': 'it', 'Португальский': 'pt', 'Украинский': 'uk',
             'Польский': 'pl', 'Японский': 'ja', 'Корейский': 'ko', 'Китайский': 'zh',
             'Турецкий': 'tr', 'Нидерландский': 'nl', 'Хинди': 'hi', 'Арабский': 'ar'}
MODELS = {'Быстрая': 'base', 'Точнее': 'small'}
AUDIO_FILES = ' '.join(f'*{extension}' for extension in AUDIO_EXTENSIONS)
STATUS_FILTERS = {'Все статусы': None, **{label: state for state, label in SONG_LABELS.items()}}


class Studio:
    def __init__(self, root, *, state_path=None):
        # pythonw starts without console streams. The model's progress reporter
        # still writes to them during alignment.
        if sys.stderr is None:
            sys.stderr = open(os.devnull, 'w', encoding='utf-8')
        if sys.stdout is None:
            sys.stdout = open(os.devnull, 'w', encoding='utf-8')
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry('1190x775')
        self.root.minsize(850, 685)
        self.root.configure(bg=BG)
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.temp = tempfile.TemporaryDirectory(prefix='stroki-')
        self.aligner = Aligner()
        self.lyrics_search = LyricsSearch()
        self.playback = Playback()
        self.events = Queue()
        self.track = None
        self.lines = []
        self.marks = []
        self.line_starts = []
        self.line_ends = []
        self.word_timed = []
        self.weak_positions = set()
        self.playing_line = None
        self.countdowns = {}
        self.position = 0
        self.playing = False
        self.busy = False
        self.job_kind = None
        self.job_track = None
        self.pending_lyrics = {}
        self.copying = False
        self.music_mode = False
        self.tracks_mode = False
        self.manager = None
        self.music_targets = frozenset()
        self.selecting_all = False
        self.operation_notes = ()
        self.batch_stop = None
        self.batch_pause = None
        self.batch_pending = set()
        self.batch_total = 0
        self.batch_paths = None
        self.batch_inventory_ready = False
        self.batch_drafts = set()
        self.library_folder = None
        self.library = {}
        self.library_selected = None
        self.library_loading = False
        self.library_dirty = False
        self.library_resume_position = 0
        self.cover_images = {}
        self.library_names = {}
        self.cover_stop = Event()
        self.library_session = LibraryState(state_path if state_path is not None else default_state_path())
        saved_ui = self.library_session.ui_language
        self.ui_language = saved_ui if saved_ui in UI_LANGUAGES else (
            'ru' if self.library_session.path.is_file() else system_language())
        self.library_session.ui_language = self.ui_language
        set_language(self.ui_language)
        self.library_drafts = self.library_session.drafts
        self.folder_choices = []
        self.folder_choice = tk.StringVar(value=tr('Папки с музыкой'))
        self.library_title = tk.StringVar(value=tr('Треков: 0'))
        self.library_status = Choice(root, STATUS_FILTERS, 'Все статусы')
        self.library_detail = tk.StringVar()
        self.library_selection = tk.StringVar(value=tr('Нет выделения'))
        self.last_preview = None
        self.track_name = tk.StringVar(value=tr('Аудиофайл не выбран'))
        self.time_display = tk.StringVar(value='00:00.00 / 00:00.00')
        self.language = Choice(root, LANGUAGES, 'Русский')
        self.model = Choice(root, MODELS, 'Быстрая')
        self.format = tk.StringVar(value='words')
        self.countdown_enabled = tk.BooleanVar(value=True)
        self.batch_online_enabled = tk.BooleanVar(value=True)
        self.edit_time = tk.StringVar()
        self.status = tk.StringVar(value=tr('Откройте аудиофайл или выберите папку с музыкой.'))
        palette = self.library_session.accent
        self.palette = palette if palette in PALETTES else 'mint'
        self.accent = PALETTES[self.palette][1]
        self.theme_images = apply_style(self.root, self.palette)
        self._layout()
        self._refresh_folder_choices()
        self._controls()
        self.root.after(70, self._tick)
        if self.library_session.active is not None:
            self.root.after_idle(self._restore_library)

    def _apply_vinyl(self):
        folder = ASSETS / 'marks' / 'colors' / self.palette
        self.logo = tk.PhotoImage(master=self.root, file=str(folder / (VINYL + '-40.png')))
        self.brand.configure(image=self.logo)
        if sys.platform == 'win32':
            ico = str(folder / (VINYL + '.ico'))
            self.root.iconbitmap(default=ico)
            self.root.iconbitmap(ico)
        else:
            self.root.iconphoto(True, self.logo)

    def _toggle_appearance(self):
        if self.color_panel.winfo_ismapped():
            self._hide_appearance()
            return
        self.color_panel.place(in_=self.appearance, relx=1, rely=1, y=8, anchor='ne')
        self.color_panel.lift()
        self.color_buttons[self.palette].focus_set()

    def _hide_appearance(self):
        self.color_panel.place_forget()
        self.appearance.focus_set()

    def _outside_appearance(self, event):
        if (self.color_panel.winfo_ismapped() and event.widget != self.appearance
                and not str(event.widget).startswith(str(self.color_panel))):
            self.color_panel.place_forget()

    def _change_accent(self, palette):
        if self.color_panel.winfo_ismapped():
            self._hide_appearance()
        if palette == self.palette:
            return
        self.palette = palette
        label, self.accent = PALETTES[palette]
        self.theme_images = apply_style(self.root, palette)
        self._apply_vinyl()
        for key, button in self.color_buttons.items():
            button.configure(style='Folder.TButton' if key == palette else 'TButton')
        self.text.configure(highlightcolor=self.accent, selectbackground=mix(EDITOR, self.accent, .24))
        self.preview.tag_configure('active', foreground=self.accent)
        self.waveform.configure(highlightcolor=self.accent)
        for tag in ('saved', 'existing'):
            self.library_tree.tag_configure(tag, foreground=self.accent)
        self.tracks.set_color(self.accent)
        self._draw_wave()
        self.library_session.accent = palette
        self._remember_library()
        if self._save_library():
            self.status.set(tr('Цвет интерфейса и значка окна сохранён. Выбран цвет «{0}».', tr(label)))

    def _change_language(self, _event=None):
        code = tuple(UI_LANGUAGES)[self.ui_menu.current()]
        if code == self.ui_language:
            return
        previous = self.ui_language
        self.ui_language = self.library_session.ui_language = code
        set_language(code)
        relabel_controls(self.root, previous)
        self.language.refresh(self.language_menu, self.tracks.menus[0])
        self.model.refresh(self.model_menu, self.tracks.menus[1])
        self.library_status.refresh(self.status_filter)
        if not self.folder_choices:
            self.folder_choice.set(tr('Папки с музыкой'))
        if not self._active_audio():
            self.track_name.set(tr('Аудиофайл не выбран'))
        for path, song in self.library.items():
            self.library_tree.set(str(path), 'state', tr(SONG_LABELS[song.state]))
            if self.tracks.built:
                self.tracks._paint(path)
        if self.manager is not None:
            self.manager.refresh_language()
        if self.library_selected in self.library:
            self._show_song_detail(self.library[self.library_selected])
        else:
            self.library_detail.set(tr('Выберите песню.') if self.library else '')
        self._refresh_counts()
        self._controls()
        self._show_preview()
        if self.operation_notes:
            self.operation_report.configure(text=tr('Замечания ({0})', len(self.operation_notes)))
        if self.batch_stop is not None:
            self._update_batch_progress()
        self._remember_library()
        if self._save_library():
            if self.batch_stop is not None and self.batch_pause.is_set():
                self.status.set(tr('Очередь на паузе. Начатые задачи завершатся.'))
            else:
                self.status.set(tr('Язык интерфейса изменён.'))

    def _refresh_counts(self):
        count = len(self.library_tree.selection())
        total = len(self.library)
        visible = len(self.library_tree.get_children())
        self.library_selection.set(tr('Выбрано: {0}', count) if count else tr('Нет выделения'))
        self.library_title.set(tr('Треков: {0}', total) if STATUS_FILTERS[self.library_status.get()] is None
                               else tr('Показано: {0} из {1}', visible, total))

    def _layout(self):
        shell = ttk.Frame(self.root, padding=(16, 10, 16, 9))
        shell.pack(expand=True, fill='both')
        header = ttk.Frame(shell)
        header.pack(fill='x', pady=(0, 10))
        self.brand = ttk.Label(header, text='  ' + APP_NAME, compound='left', style='Brand.TLabel')
        self.brand.pack(side='left', padx=(4, 23))
        self._apply_vinyl()
        self.color_panel = ttk.Frame(shell, padding=12, style='Surface.TFrame')
        ttk.Label(self.color_panel, text=tr('Цвет интерфейса'), font=(TYPE, 11, 'bold'),
                  style='Panel.TLabel').pack(anchor='w', padx=3, pady=(0, 7))
        colors = ttk.Frame(self.color_panel, style='Panel.TFrame')
        colors.pack(fill='x')
        self.color_buttons = {}
        for key, (label, color) in PALETTES.items():
            swatch = tk.PhotoImage(master=self.root, width=36, height=5)
            swatch.put(color, to=(0, 0, 36, 5))
            button = ttk.Button(colors, text=tr(label), image=swatch, compound='top', width=9,
                                style='Folder.TButton' if key == self.palette else 'TButton',
                                command=lambda choice=key: self._change_accent(choice))
            button.swatch = swatch
            button.pack(side='left', padx=3)
            self.color_buttons[key] = button
        self.root.bind('<ButtonPress-1>', self._outside_appearance, add='+')
        self.root.bind('<Escape>', lambda _: self._hide_appearance() if self.color_panel.winfo_ismapped() else None, add='+')
        self.editor_button = ttk.Button(header, text=tr('Редактор'), style='Current.TButton',
                                        command=lambda: self._show_mode(False))
        self.editor_button.pack(side='left')
        self.track_button = ttk.Button(header, text=tr('Треки'), style='Nav.TButton',
                                       command=lambda: self._show_mode(False, tracks=True))
        self.track_button.pack(side='left', padx=4)
        self.music_button = ttk.Button(header, text=tr('Файлы'), style='Nav.TButton',
                                       command=lambda: self._show_mode(True))
        self.music_button.pack(side='left', padx=4)
        self.card_check = ttk.Button(header, text=tr('Проверить карту'), style='Top.TButton', command=self.check_card)
        self.card_check.pack(side='right')
        self.appearance = ttk.Button(header, text=tr('Оформление'), style='Nav.TButton',
                                     command=self._toggle_appearance)
        self.appearance.pack(side='right', padx=5)
        self.ui_menu = ttk.Combobox(header, values=tuple(UI_LANGUAGES.values()), state='readonly', width=9)
        self.ui_menu.set(UI_LANGUAGES[self.ui_language])
        self.ui_menu.pack(side='right', padx=(3, 0))
        self.ui_menu.bind('<<ComboboxSelected>>', self._change_language)

        self._layout_player(shell)
        self.content = ttk.Frame(shell)
        self.content.pack(fill='both', expand=True)
        self.workspace = ttk.Frame(self.content)
        self.workspace.pack(fill='both', expand=True)
        self.workspace.rowconfigure(0, weight=1)
        self.workspace.columnconfigure(0, weight=52, uniform='main')
        self.workspace.columnconfigure(1, weight=48, uniform='main')
        self._layout_library(self.workspace)
        editor = ttk.Frame(self.workspace, padding=(14, 12), style='Surface.TFrame')
        editor.grid(row=0, column=1, sticky='nsew')

        track_bar = ttk.Frame(editor, style='Panel.TFrame')
        track_bar.pack(fill='x', pady=(0, 9))
        track_bar.columnconfigure(1, weight=1)
        self.empty_cover = tk.PhotoImage(master=self.root, width=COVER_SIZE, height=COVER_SIZE)
        self.empty_cover.put(EDITOR, to=(0, 0, COVER_SIZE, COVER_SIZE))
        for x, height in zip((10, 16, 22, 28, 34), (9, 18, 30, 21, 12)):
            self.empty_cover.put(WAVE, to=(x, 24 - height // 2, x + 3, 24 + (height + 1) // 2))
        self.empty_thumbnail = self.empty_cover.subsample(2)
        self.track_cover = ttk.Label(track_bar, image=self.empty_cover, style='Panel.TLabel')
        self.track_cover.grid(row=0, column=0)
        self.track_label = ttk.Label(track_bar, textvariable=self.track_name, style='Panel.TLabel',
                                     font=(TYPE, 12, 'bold'), width=1)
        self.track_label.grid(row=0, column=1, sticky='ew', padx=10)
        self.track_label.bind('<Configure>', self._fit_name)
        self.open_audio = ttk.Button(track_bar, text=tr('Открыть аудио'), command=self.choose_audio)
        self.open_audio.grid(row=0, column=2)
        self.tracks = TrackPanel(self.content, self)
        self.tabs = ttk.Notebook(editor)
        self.tabs.pack(fill='both', expand=True)
        self.tabs.enable_traversal()
        source = self.text_tab = ttk.Frame(self.tabs, padding=(0, 10, 0, 0), style='Panel.TFrame')
        result = self.timing_tab = ttk.Frame(self.tabs, padding=(0, 10, 0, 0), style='Panel.TFrame')
        self.tabs.add(source, text=tr('Текст песни'))
        self.tabs.add(result, text=tr('Таймкоды'))

        source_top = ttk.Frame(source, style='Panel.TFrame')
        source_top.pack(fill='x', pady=(0, 9))
        self.open_text = ttk.Button(source_top, text=tr('Открыть TXT'), command=self.choose_text)
        self.open_text.pack(side='left')
        self.find_text = ttk.Button(source_top, text=tr('Найти онлайн'), command=self.find_online_text)
        self.find_text.pack(side='left', padx=6)
        self.compare_text = ttk.Button(source_top, text=tr('Сравнить'), command=self.compare_online_text)
        self.compare_text.pack(side='left')
        text_box = ttk.Frame(source, style='Panel.TFrame')
        text_box.pack(fill='both', expand=True)
        self.text = tk.Text(text_box, wrap='word', undo=True, width=1, height=5, padx=9, pady=8,
                            background=EDITOR, foreground=INK, insertbackground=INK,
                            selectbackground=mix(EDITOR, self.accent, .24), selectforeground=INK, font=(TYPE, 11), borderwidth=0,
                            highlightbackground=EDGE, highlightcolor=self.accent, highlightthickness=1,
                            spacing1=1, spacing3=3)
        self.text.pack(side='left', fill='both', expand=True)
        self.text.bind('<<Modified>>', self._text_changed)
        self.text.bind('<Tab>', lambda _: self._move_focus(self.text, True))
        self.text.bind('<Shift-Tab>', lambda _: self._move_focus(self.text, False))
        source_scroll = ttk.Scrollbar(text_box, orient='vertical', command=self.text.yview)
        source_scroll.pack(side='right', fill='y')
        self.text.configure(yscrollcommand=source_scroll.set)

        settings = ttk.Frame(source, style='Panel.TFrame')
        settings.pack(fill='x', pady=(10, 9))
        ttk.Label(settings, text=tr('Язык'), style='PanelMuted.TLabel').pack(side='left', padx=(0, 5))
        self.language_menu = ttk.Combobox(settings, textvariable=self.language, values=self.language.labels, width=11,
                                          state='readonly')
        self.language_menu.pack(side='left', padx=(0, 9))
        ttk.Label(settings, text=tr('Модель'), style='PanelMuted.TLabel').pack(side='left', padx=(0, 5))
        self.model_menu = ttk.Combobox(settings, textvariable=self.model, values=self.model.labels, width=8,
                                       state='readonly')
        self.model_menu.pack(side='left')
        self.align = ttk.Button(source, text=tr('Синхронизировать трек'), style='Action.TButton', command=self.start_alignment)
        self.align.pack(fill='x')

        result_top = ttk.Frame(result, style='Panel.TFrame')
        result_top.pack(fill='x', pady=(0, 7))
        self.countdown = ttk.Checkbutton(result_top, text=tr('Отсчёт перед вокалом'),
                                         variable=self.countdown_enabled, command=self._show_preview)
        self.countdown.pack(side='left')
        table = ttk.Frame(result, style='Panel.TFrame')
        table.pack(fill='both', expand=True)
        self.tree = ttk.Treeview(table, columns=('time',), selectmode='browse', height=4)
        self.tree.heading('#0', text=tr('Строка или слово'), anchor='w')
        self.tree.heading('time', text=tr('Начало'), anchor='e')
        self.tree.column('#0', width=225, minwidth=115)
        self.tree.column('time', width=83, minwidth=83, stretch=False, anchor='e')
        self.tree.tag_configure('weak_timing', foreground='#ff9f9f')
        self.tree.pack(side='left', fill='both', expand=True)
        table_scroll = ttk.Scrollbar(table, orient='vertical', command=self.tree.yview)
        table_scroll.pack(side='right', fill='y')
        self.tree.configure(yscrollcommand=table_scroll.set)
        self.tree.bind('<<TreeviewSelect>>', self._select_time)
        self.tree.bind('<ButtonRelease-1>', self._seek_row)
        self.tree.bind('<Double-1>', self._play_row)
        self.tree.bind('<Return>', self._play_row)

        edit_bar = ttk.Frame(result, style='Panel.TFrame')
        edit_bar.pack(fill='x', pady=(8, 4))
        ttk.Label(edit_bar, text=tr('Время'), style='PanelMuted.TLabel').pack(side='left', padx=(0, 6))
        self.timestamp = ttk.Entry(edit_bar, textvariable=self.edit_time, width=10, font=(MONO, 10))
        self.timestamp.pack(side='left', padx=(0, 6))
        self.timestamp.bind('<Return>', self.apply_time)
        self.apply = ttk.Button(edit_bar, text=tr('Применить'), command=self.apply_time)
        self.apply.pack(side='left')
        self.from_audio = ttk.Button(edit_bar, text=tr('С позиции'), command=self.set_from_audio)
        self.from_audio.pack(side='left', padx=(6, 0))

        exports = ttk.Frame(result, style='Panel.TFrame')
        exports.pack(fill='x', pady=(3, 0))
        self.by_word = ttk.Radiobutton(exports, text=tr('По словам'), variable=self.format, value='words')
        self.by_word.pack(side='left', padx=(0, 9))
        self.by_line = ttk.Radiobutton(exports, text=tr('По строкам'), variable=self.format, value='lines')
        self.by_line.pack(side='left')
        self.save = ttk.Button(exports, text=tr('Сохранить LRC'), style='Action.TButton', command=self.export)
        self.save.pack(side='right')

        footer = ttk.Frame(shell)
        footer.pack(fill='x', pady=(9, 0))
        self.job_status = ttk.Frame(footer)
        self.job_status.pack(side='right')
        self.operation_report = ttk.Button(self.job_status, text=tr('Замечания'), command=self._show_operation_notes)
        self.progress = ttk.Progressbar(self.job_status, mode='indeterminate', length=75)
        self.pause_batch = ttk.Button(self.job_status, text=tr('Пауза'), command=self.toggle_batch_pause)
        self.stop_batch = ttk.Button(self.job_status, text=tr('Остановить после трека'), command=self.cancel_batch)
        self.status_label = ttk.Label(footer, textvariable=self.status, style='Muted.TLabel', width=1)
        self.status_label.pack(side='left', fill='x', expand=True)

    def _layout_player(self, shell):
        self.transport = ttk.Frame(shell, padding=(15, 7, 15, 8), style='Surface.TFrame')
        self.transport.pack(fill='x', pady=(0, 11))
        self.transport.columnconfigure(0, weight=1)
        self.lyric_fonts = [font.Font(self.root, family=TYPE, size=size, weight='bold')
                            for size in (24, 19, 16)]
        # Keep the controls still when a long line wraps or the active word changes.
        height = 2 * self.lyric_fonts[1].metrics('linespace') + 4
        self.lyric_area = ttk.Frame(self.transport, height=height, style='Panel.TFrame')
        self.lyric_area.grid(row=0, column=0, sticky='ew')
        self.preview = tk.Text(self.lyric_area, width=1, height=1, wrap='word', font=self.lyric_fonts[0],
                               takefocus=False, bg=PANEL, fg=INK, padx=4, pady=0, borderwidth=0,
                               highlightthickness=0, relief='flat', cursor='arrow', state='disabled')
        self.preview.tag_configure('active', foreground=self.accent)
        self.preview.tag_configure('word', underline=True)
        self.preview.tag_configure('center', justify='center')
        self.preview.place(relwidth=1, rely=.5, anchor='w')
        self.preview.bind('<Configure>', self._fit_preview)
        self._show_preview()

        row = ttk.Frame(self.transport, style='Panel.TFrame')
        row.grid(row=1, column=0, sticky='ew')
        self.play = ttk.Button(row, text=tr('Слушать'), style='Action.TButton', width=9, command=self.toggle_play)
        self.play.pack(side='left')
        ttk.Label(row, textvariable=self.time_display, style='PanelMuted.TLabel',
                  font=(MONO, 11)).pack(side='right')
        self.waveform = tk.Canvas(row, bg=PANEL, height=56, highlightthickness=1, cursor='hand2',
                                  highlightbackground=PANEL, highlightcolor=self.accent, takefocus=True)
        self.waveform.pack(side='left', fill='x', expand=True, padx=14)
        self.waveform.bind('<Configure>', self._draw_wave)
        self.waveform.bind('<Button-1>', self._seek_click)
        self.waveform.bind('<Left>', lambda _: self.seek(self.position - 5000))
        self.waveform.bind('<Right>', lambda _: self.seek(self.position + 5000))
        self.waveform.bind('<space>', lambda _: self.toggle_play())

    def _fit_preview(self, _=None):
        if not self.last_preview or not self.marks or self.preview.winfo_width() < 12:
            return
        text = self.last_preview[0]
        width = self.preview.winfo_width() - 10
        large, regular, compact = self.lyric_fonts
        selected = large if large.measure(text) <= width else regular
        inset = lyric_inset(text, width, selected.measure) if selected is regular else 0
        self.preview.tag_configure('center', lmargin1=inset, lmargin2=inset, rmargin=inset)
        self.preview.configure(font=selected)
        rows = self._preview_rows()
        if rows > 2:
            self.preview.tag_configure('center', lmargin1=0, lmargin2=0, rmargin=0)
            self.preview.configure(font=compact)
            rows = self._preview_rows()
        self.preview.configure(height=min(3, rows))
        height = max(2 * regular.metrics('linespace'), min(3, rows) * compact.metrics('linespace'))
        self.lyric_area.configure(height=height + 4)
        if self.preview.tag_ranges('active'):
            self.preview.see('active.first')

    def _preview_rows(self):
        # Text.count wraps a single Tk result differently across Python versions.
        return int(self.preview.tk.call(self.preview, 'count', '-update', '-displaylines', '1.0', 'end'))

    def _layout_library(self, workspace):
        self.sidebar = ttk.Frame(workspace, padding=(14, 12), style='Surface.TFrame')
        self.sidebar.grid(row=0, column=0, sticky='nsew', padx=(0, 11))
        top = ttk.Frame(self.sidebar, style='Panel.TFrame')
        top.pack(fill='x', pady=(0, 10))
        ttk.Label(top, text=tr('Медиатека'), style='Panel.TLabel', font=(TYPE, 15, 'bold')).pack(side='left')
        self.browse_folder = ttk.Button(top, text=tr('Открыть папку'), style='Folder.TButton',
                                        command=lambda: self.choose_folder(run_batch=False))
        self.browse_folder.pack(side='right')
        ttk.Label(top, textvariable=self.library_title, style='PanelMuted.TLabel').pack(side='left', padx=10)
        filters = ttk.Frame(self.sidebar, style='Panel.TFrame')
        filters.pack(fill='x', pady=(0, 7))
        self.status_filter = ttk.Combobox(filters, textvariable=self.library_status, values=self.library_status.labels,
                                         state='readonly', width=16)
        self.status_filter.pack(side='right')
        self.status_filter.bind('<<ComboboxSelected>>', self._filter_library)
        self.folder_menu = ttk.Combobox(filters, textvariable=self.folder_choice, state='readonly', width=9)
        self.folder_menu.pack(side='left', fill='x', expand=True, padx=(0, 7))
        self.folder_menu.bind('<<ComboboxSelected>>', self._switch_library_folder)
        tools = ttk.Frame(self.sidebar, style='Panel.TFrame')
        tools.pack(fill='x', pady=(0, 9))
        self.search_library = ttk.Button(tools, text=tr('Поиск'), command=self.show_library_search)
        self.search_library.pack(side='left')
        self.duplicates = ttk.Button(tools, text=tr('Дубли'), command=self.show_duplicates)
        self.duplicates.pack(side='left', padx=6)
        self.batch_online = ttk.Checkbutton(tools, text=tr('Текст из сети'), variable=self.batch_online_enabled)
        self.batch_online.pack(side='left')
        self.open_folder = ttk.Button(tools, text=tr('Обработать папку'), command=self.choose_folder)
        self.open_folder.pack(side='right')
        self.library_tree = ttk.Treeview(self.sidebar, columns=('state',), selectmode='extended', height=4)
        self.library_tree.heading('#0', text=tr('Песня'), anchor='w')
        self.library_tree.heading('state', text=tr('Статус'), anchor='w')
        self.library_tree.column('#0', width=200, minwidth=120)
        self.library_tree.column('state', width=132, minwidth=105, stretch=False)
        self.library_tree.tag_configure('saved', foreground=self.accent)
        self.library_tree.tag_configure('existing', foreground=self.accent)
        self.library_tree.tag_configure('error', foreground='#ffc1b8')
        self.library_tree.bind('<<TreeviewSelect>>', self._select_library_song)
        bind_select_all(self.library_tree, self.select_all_visible)
        self.empty_library = ttk.Label(self.library_tree, style='Hint.TLabel', justify='center',
                                       font=(TYPE, 11), wraplength=310)
        footer = ttk.Frame(self.sidebar, style='Panel.TFrame')
        footer.pack(side='bottom', fill='x', pady=(5, 0))
        self.detail = ttk.Label(footer, style='PanelMuted.TLabel', width=1, anchor='w')
        self.detail.pack(fill='x')
        self.library_detail.trace_add('write', self._fit_detail)
        select = ttk.Frame(footer, style='Panel.TFrame')
        select.pack(fill='x', pady=(4, 6))
        self.select_library_all = ttk.Button(select, text=tr('Выделить все'), command=self.select_all_visible)
        self.select_library_all.pack(side='right')
        self.clear_selected = ttk.Button(select, text=tr('Снять'), command=self._clear_selection)
        self.clear_selected.pack(side='right', padx=6)
        ttk.Label(select, textvariable=self.library_selection, style='PanelMuted.TLabel').pack(side='left')
        actions = ttk.Frame(footer, style='Panel.TFrame')
        actions.pack(fill='x')
        self.copy_selected = ttk.Button(actions, text=tr('Копировать на карту'), style='Folder.TButton', command=self.review_card_copy)
        self.copy_selected.pack(side='right', padx=(6, 0))
        self.sync_selected = ttk.Button(actions, text=tr('Создать LRC'), command=self.start_selected_batch)
        self.sync_selected.pack(side='left', fill='x', expand=True)
        scroll = ttk.Scrollbar(self.sidebar, orient='vertical', command=self.library_tree.yview)
        self.library_tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.library_tree.pack(side='left', fill='both', expand=True)

    def _fit_detail(self, *_):
        # The selected title is already shown in the editor. Keep the table height stable.
        message = self.library_detail.get().split('\n', 1)[-1]
        if self.library_selected and message == self._library_track_name(self.library_selected):
            message = ''
        self.detail.configure(text=message)

    def _clear_selection(self):
        self.library_tree.selection_remove(*self.library_tree.selection())
        self._controls()

    @staticmethod
    def _move_focus(widget, forward):
        target = widget.tk_focusNext() if forward else widget.tk_focusPrev()
        if target:
            target.focus_set()
        return 'break'

    def _fit_name(self, _=None):
        if not self.track:
            return
        from tkinter.font import Font

        name = self.track.name or track_label(self.track.path)
        font = Font(root=self.root, font=self.track_label.cget('font'))
        available = max(40, self.track_label.winfo_width() - 3)
        if font.measure(name) > available:
            while name and font.measure(f'{name}…') > available:
                name = name[:-1]
            name = f'{name}…'
        self.track_name.set(name)

    def _active_audio(self):
        return self.library_selected or (self.track.path if self.track is not None else None)

    def _can_edit_track(self):
        path = self._active_audio()
        if (self.job_kind in ('track', 'folder') or path in self.music_targets
                or self.job_track and self.job_track.path == path):
            return False
        if self.batch_stop is not None:
            if self.batch_paths is not None:
                return path not in self.batch_paths
            song = self.library.get(path)
            return (self.batch_inventory_ready and song is not None
                    and song.state not in ('queued', 'search', 'ready', 'align'))
        return True

    def _controls(self):
        unlocked = not self.busy
        editable = self._can_edit_track()
        has_marks = editable and bool(self.track) and bool(self.marks)
        has_text = bool(self.text.get('1.0', 'end-1c').strip())
        visible = bool(self.library_tree.get_children())
        count = len(self.library_tree.selection())
        self.sync_selected.configure(text=tr('Создать LRC ({0})', count) if count else tr('Создать LRC'))
        self.copy_selected.configure(text=tr('Копировать на карту') if count else tr('Все видимые на карту'))
        if visible:
            self.empty_library.place_forget()
        else:
            hint = (tr('Нет песен с этим статусом') if self.library else
                    tr('Откройте папку с музыкой') if self.library_folder is None else
                    tr('Идёт поиск песен…') if self.busy else tr('Нет доступных песен'))
            self.empty_library.configure(text=hint)
            self.empty_library.place(relx=.5, rely=.55, anchor='center')
        for widget, enabled in ((self.open_audio, unlocked), (self.open_folder, unlocked and not self.music_mode),
                                (self.card_check, unlocked),
                                (self.browse_folder, unlocked or self.music_mode),
                                (self.folder_menu, unlocked and bool(self.folder_choices)),
                                (self.search_library, unlocked and bool(self.folder_choices)),
                                (self.duplicates, unlocked and bool(self.folder_choices)),
                                (self.sync_selected, unlocked and count),
                                (self.select_library_all, visible), (self.clear_selected, count),
                                (self.copy_selected, unlocked and visible),
                                (self.open_text, editable), (self.countdown, self.batch_stop is None),
                                (self.by_word, self.batch_stop is None), (self.by_line, self.batch_stop is None),
                                (self.batch_online, unlocked), (self.find_text, unlocked and bool(self.track)),
                                (self.compare_text, unlocked and bool(self.track)),
                                (self.play, bool(self.track) and self.playback.loaded),
                                (self.align, unlocked and bool(self.track) and has_text),
                                (self.language_menu, unlocked), (self.model_menu, unlocked),
                                (self.save, has_marks), (self.timestamp, has_marks and self.tree.selection()),
                                (self.apply, has_marks and self.tree.selection()),
                                (self.from_audio, has_marks and self.tree.selection() and self.playback.loaded)):
            widget.state(['!disabled'] if enabled else ['disabled'])
        self.text.configure(state='normal' if editable else 'disabled')
        self.tracks.update_actions()
        if self.manager is not None:
            self.manager.update_actions()

    def _text_changed(self, _=None):
        if self.text.edit_modified():
            self.text.edit_modified(False)
            if self._active_audio() is not None:
                self.library_dirty = True
            if self.marks:
                self._reset_result()
                self.status.set(tr('Текст изменился. Запустите синхронизацию снова.'))
            self._controls()

    def _reset_result(self):
        self.lines, self.marks, self.line_starts, self.line_ends = [], [], [], []
        self.countdowns = {}
        self.word_timed = []
        self.weak_positions = set()
        self.playing_line = None
        self.tree.delete(*self.tree.get_children())
        self.edit_time.set('')
        self.last_preview = None
        self._show_preview()

    def _background(self, event, initial_status, task, *, track=None):
        self.busy = True
        self.job_kind = event
        self.job_track = track
        self.status.set(initial_status)
        self.progress.pack(side='right', padx=(8, 0))
        self.progress.start(18)
        self._controls()

        def perform():
            try:
                output = task()
            except Exception as error:
                self.events.put(('error', str(error) or type(error).__name__))
            else:
                self.events.put((event, output))

        Thread(target=perform, daemon=True).start()

    def choose_audio(self):
        chosen = filedialog.askopenfilename(parent=self.root, title=tr('Открыть аудиофайл'),
                                            filetypes=[(tr('Аудиофайлы'), AUDIO_FILES), (tr('Все файлы'), '*')])
        if not chosen:
            return
        self._open_audio(Path(chosen))

    def _open_audio(self, path: Path, *, require_flac: bool = False):
        self._show_mode(False)
        self._remember_library()
        self.library_selected = None
        self.library_dirty = False
        self.library_tree.selection_remove(*self.library_tree.selection())
        self._stop_playback()
        preview = Path(self.temp.name) / 'preview-0.wav'
        if self.track and self.track.preview == preview:
            preview = preview.with_name('preview-1.wav')
        def load():
            if require_flac:
                verify_flac(path)
            return replace(prepare_audio(path, preview), cover=read_cover(path))

        self._background('track', tr('Чтение аудиофайла…'), load)

    def choose_folder(self, *, run_batch=True):
        if self.music_mode:
            if not run_batch:
                self.manager.choose_folder()
            return
        if self.busy:
            return
        downloads = chrome_download_folder()
        ymd = downloads / 'YMD'
        start = self.library_folder if self.library_folder and self.library_folder.is_dir() else None
        chosen = filedialog.askdirectory(parent=self.root, title=tr('Выбрать папку с музыкой и текстами'), mustexist=True,
                                         initialdir=start or (ymd if ymd.is_dir() else downloads))
        if not chosen:
            return
        self._open_library_folder(Path(chosen).resolve(), run_batch=run_batch)

    def _refresh_folder_choices(self):
        self.folder_choices = list(self.library_session.folders)
        names = Counter((path.name or str(path)).casefold() for path in self.folder_choices)
        labels = [str(path) if names[(path.name or str(path)).casefold()] > 1 else path.name or str(path)
                  for path in self.folder_choices]
        self.folder_menu.configure(values=labels)
        self.tracks.folders.configure(values=labels)
        active = self.library_session.active
        if active in self.folder_choices:
            self.folder_menu.current(self.folder_choices.index(active))
        if self.manager is not None:
            self.manager.update_roots(self.folder_choices)

    def _restore_library(self):
        if not self.busy and self.library_folder is None:
            self._open_library_folder(self.library_session.active)

    def _switch_library_folder(self, _=None):
        index = self.folder_menu.current()
        if not self.busy and 0 <= index < len(self.folder_choices):
            self._open_library_folder(self.folder_choices[index])

    def _open_library_folder(self, folder, *, run_batch=False, requested=None, completion=None):
        self._remember_library()
        session = self.library_session.folders.setdefault(folder, FolderState())
        self.library_session.active = folder
        self._refresh_folder_choices()
        self._save_library()
        if self.library_folder != folder:
            if self.library_selected is not None:
                self._stop_playback()
                self.playback.close()
                if self.track is not None:
                    self._release_preview(self.track.preview)
                self.track = None
                self.position = 0
                self.track_name.set(tr('Аудиофайл не выбран'))
                self.track_cover.configure(image=self.empty_cover)
                self.time_display.set('00:00.00 / 00:00.00')
                self._insert_text('')
                self._draw_wave()
            self.library_selected = None
            self.library_dirty = False
            self.cover_stop.set()
            self.library_tree.delete(*map(str, self.library))
            self.library = {}
            self.tracks.reset()
        self.library_folder = folder
        filter_label = 'LRC сохранён' if session.filter == 'Готово' else session.filter
        self.library_status.set(filter_label if filter_label in STATUS_FILTERS else 'Все статусы')
        self.library_title.set(tr('Сканирование…'))
        self.library_detail.set(tr('Сканирование папки…'))
        if run_batch:
            self._start_folder_batch(folder)
        else:
            search_online = self.batch_online_enabled.get()

            def inspect():
                if not folder.is_dir():
                    return None, [], requested, completion
                try:
                    report, songs = inspect_folder(folder, Event(), search_online)
                    return report, songs, requested, completion
                except (FileNotFoundError, NotADirectoryError):
                    return None, [], requested, completion

            self._background('folder', tr('Сканирование папки…'), inspect)

    def toggle_music_mode(self):
        self._show_mode(not self.music_mode)

    def _show_mode(self, music, *, tracks=False):
        if self.music_mode == music and self.tracks_mode == tracks:
            return
        self.music_mode = music
        self.tracks_mode = tracks
        for button, active in ((self.editor_button, not music and not tracks), (self.track_button, tracks),
                               (self.music_button, music)):
            button.configure(style='Current.TButton' if active else 'Nav.TButton')
        for page in (self.workspace, self.manager, self.tracks):
            if page is not None:
                page.pack_forget()
        if self.music_mode:
            if self.manager is None:
                self.manager = MusicManager(self.content, self)
                self.manager.update_roots(self.folder_choices)
                start = self.library_folder or (self.track.path.parent if self.track is not None else None)
                if start is not None:
                    self.manager.show_folder(start)
            self.manager.pack(fill='both', expand=True)
        elif tracks:
            self._remember_library_draft()
            self.tracks.show()
        else:
            self.workspace.pack(fill='both', expand=True)
        self._controls()

    def open_managed_track(self, audio):
        if audio in self.library and self.job_kind not in ('track', 'folder'):
            self._open_report_track(self.library_folder, audio)
        elif self.busy:
            self.status.set(tr('Откройте песню в редакторе после текущей задачи.'))
        else:
            self._open_audio(audio)

    def select_all_visible(self, _=None):
        visible = self.library_tree.get_children()
        if visible:
            self.selecting_all = True
            self.library_tree.selection_set(*visible)
            self.root.after_idle(self._end_select_all)
        return 'break'

    def _end_select_all(self):
        self.selecting_all = False

    def show_library_search(self):
        if self.busy or not self.folder_choices:
            return
        dialog = tk.Toplevel(self.root)
        dialog.title(tr('Поиск по библиотеке'))
        dialog.transient(self.root)
        dialog.minsize(630, 405)
        dialog.configure(bg=PANEL)
        panel = ttk.Frame(dialog, padding=14, style='Panel.TFrame')
        panel.pack(fill='both', expand=True)
        ttk.Label(panel, text=tr('Название песни или исполнитель'), style='Panel.TLabel').pack(anchor='w')
        query = tk.StringVar(dialog)
        entry = ttk.Entry(panel, textvariable=query)
        entry.pack(fill='x', pady=(5, 10))
        table = ttk.Frame(panel, style='Panel.TFrame')
        table.pack(fill='both', expand=True)
        results = ttk.Treeview(table, columns=('folder',), selectmode='browse', height=8)
        results.heading('#0', text=tr('Песня'), anchor='w')
        results.heading('folder', text=tr('Папка'), anchor='w')
        results.column('#0', width=335, minwidth=200)
        results.column('folder', width=220, minwidth=155)
        scroll = ttk.Scrollbar(table, orient='vertical', command=results.yview)
        results.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        results.pack(side='left', fill='both', expand=True)
        footer = ttk.Frame(panel, style='Panel.TFrame')
        footer.pack(fill='x', pady=(10, 0))
        progress = tk.StringVar(dialog, value=tr('Чтение библиотеки…'))
        ttk.Label(footer, textvariable=progress, style='PanelMuted.TLabel').pack(side='left', fill='x', expand=True)
        stop = Event()
        found = Queue()
        tracks = {}
        limit = 250
        matches = 0
        complete = False
        words = []

        def display(item, track, title_key):
            nonlocal matches
            if all(word in title_key for word in words):
                matches += 1
                if matches <= limit:
                    folder = track.audio.parent
                    results.insert('', 'end', iid=item, text=track.name,
                                   values=(folder.name or str(folder),))

        def update_status():
            count = tr('Найдено: {0}', matches) if complete else tr('Чтение библиотеки… Найдено: {0}', matches)
            if matches > limit:
                count += tr(' · показано {0}. Уточните запрос.', limit)
            progress.set(count)
            open_button.state(['!disabled'] if results.get_children() else ['disabled'])

        def refill(*_):
            nonlocal matches, words
            matches = 0
            words = search_words(query.get())
            results.delete(*results.get_children())
            for item, (track, title_key) in tracks.items():
                display(item, track, title_key)
            update_status()

        def scan():
            try:
                for track in search_inventory(folders, stop):
                    found.put(track)
            finally:
                found.put(None)

        def consume():
            nonlocal complete
            if stop.is_set() or not dialog.winfo_exists():
                stop.set()
                return
            for _ in range(150):
                try:
                    track = found.get_nowait()
                except Empty:
                    break
                if track is None:
                    complete = True
                    break
                item = str(len(tracks))
                title_key = ' '.join(search_words(f'{track.name} {track.audio.stem}'))
                tracks[item] = (track, title_key)
                display(item, track, title_key)
            update_status()
            if not complete:
                self.root.after(70, consume)

        def close(_=None):
            # Break the polling closure's cycle on the Tk thread. Otherwise Python
            # can finalize the dialog's Tk variables on a background worker.
            nonlocal consume
            stop.set()
            query.trace_remove('write', trace)
            dialog.destroy()
            consume = None

        def open_track(_=None):
            selection = results.selection() or results.get_children()
            if selection:
                track = tracks[selection[0]][0]
                close()
                self._open_library_folder(track.folder, requested=track.audio)

        open_button = ttk.Button(footer, text=tr('Открыть трек'), style='Action.TButton', command=open_track, state='disabled')
        open_button.pack(side='right')
        results.bind('<Double-1>', lambda event: open_track() if results.identify_row(event.y) else None)
        results.bind('<Return>', open_track)
        entry.bind('<Return>', open_track)
        dialog.bind('<Escape>', close)
        dialog.protocol('WM_DELETE_WINDOW', close)
        trace = query.trace_add('write', refill)
        folders = tuple(self.folder_choices)
        dialog.grab_set()
        entry.focus_set()
        Thread(target=scan, daemon=True).start()
        self.root.after(40, consume)

    def review_card_copy(self, folder=None, songs=None):
        if self.busy:
            return
        if folder is None:
            folder = self.library_folder
            selected = self.library_tree.selection() or self.library_tree.get_children()
            songs = [self.library[Path(item)] for item in selected]
        if folder is None or not songs:
            return
        try:
            tracks = plan_copy(folder, songs)
        except OSError as error:
            messagebox.showerror(tr('Копирование на карту'), str(error), parent=self.root)
            return
        with_lyrics = [track for track in tracks if track.lrc is not None]
        dialog = tk.Toplevel(self.root)
        dialog.title(tr('Копирование на карту'))
        dialog.transient(self.root)
        dialog.minsize(550, 333)
        dialog.configure(bg=PANEL)
        panel = ttk.Frame(dialog, padding=14, style='Panel.TFrame')
        panel.pack(fill='both', expand=True)
        ttk.Label(panel, text=tr('Выбрано: {0}   С LRC: {1}   Без LRC: {2}', len(tracks), len(with_lyrics), len(tracks) - len(with_lyrics)),
                  style='Panel.TLabel').pack(anchor='w', pady=(0, 9))
        target_bar = ttk.Frame(panel, style='Panel.TFrame')
        target_bar.pack(fill='x', pady=(0, 9))
        target = self.library_session.card_destination
        path_text = tk.StringVar(dialog, value=str(target) if target else '')
        ttk.Label(target_bar, text=tr('Папка на карте'), style='PanelMuted.TLabel').pack(side='left')
        ttk.Entry(target_bar, textvariable=path_text, state='readonly', width=18).pack(
            side='left', fill='x', expand=True, padx=7)

        def choose_folder():
            saved = Path(path_text.get()) if path_text.get() else None
            path = filedialog.askdirectory(parent=dialog, title=tr('Выберите папку на карте'),
                                            initialdir=saved if saved and saved.is_dir() else None, mustexist=True)
            if path:
                path_text.set(path)
            return bool(path)

        ttk.Button(target_bar, text=tr('Выбрать…'), command=choose_folder).pack(side='left')
        table = ttk.Frame(panel, style='Panel.TFrame')
        table.pack(fill='both', expand=True)
        listing = ttk.Treeview(table, columns=('lrc',), selectmode='browse', height=6)
        listing.heading('#0', text=tr('Песня'), anchor='w')
        listing.heading('lrc', text=tr('Текст'), anchor='w')
        listing.column('#0', width=375, minwidth=180)
        listing.column('lrc', width=90, minwidth=90, stretch=False)
        listing.tag_configure('missing', foreground='#ffc1b8')
        for track in tracks:
            listing.insert('', 'end', text=self._library_track_name(track.audio),
                           values=(tr('Есть LRC') if track.lrc else tr('Без LRC'),),
                           tags=() if track.lrc else ('missing',))
        scroll = ttk.Scrollbar(table, orient='vertical', command=listing.yview)
        listing.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        listing.pack(side='left', fill='both', expand=True)
        footer = ttk.Frame(panel, style='Panel.TFrame')
        footer.pack(fill='x', pady=(10, 0))
        ttk.Button(footer, text=tr('Отмена'), command=dialog.destroy).pack(side='left')

        def choose_destination(chosen):
            current = Path(path_text.get()) if path_text.get() else None
            if current is None or not current.is_dir():
                if not choose_folder():
                    return
                current = Path(path_text.get())
            dialog.destroy()
            self._copy_to_card(chosen, current)

        all_label = tr('Копировать все') if len(with_lyrics) != len(tracks) else tr('Копировать')
        all_button = ttk.Button(footer, text=all_label, style='Action.TButton',
                                command=lambda: choose_destination(tracks))
        all_button.pack(side='right')
        if with_lyrics and len(with_lyrics) != len(tracks):
            paired = ttk.Button(footer, text=tr('Только с LRC'), command=lambda: choose_destination(with_lyrics))
            paired.pack(side='right', padx=(0, 7))
            paired.focus_set()
        else:
            all_button.focus_set()
        dialog.bind('<Escape>', lambda _: dialog.destroy())
        dialog.grab_set()

    def check_card(self):
        if self.busy:
            return
        folder = filedialog.askdirectory(parent=self.root, title=tr('Выберите карту или папку с музыкой'), mustexist=True)
        if folder:
            show_report(self.root, tr('Проверка карты'), tr('Замечание'),
                        lambda stop, progress: audit_card(Path(folder), stop, progress))

    def show_duplicates(self):
        if self.busy or not self.folder_choices:
            return
        folders = tuple(self.folder_choices)
        show_report(self.root, tr('Точные дубли'), tr('Совпадение'),
                    lambda stop, progress: find_duplicates(folders, stop, progress),
                    open_track=self._open_report_track)

    def _open_report_track(self, folder, audio):
        self._show_mode(False)
        if audio in self.library and self.job_kind not in ('track', 'folder'):
            if str(audio) not in self.library_tree.get_children():
                self.library_status.set('Все статусы')
                self._filter_library()
            self.library_tree.selection_set(str(audio))
            self.library_tree.focus(str(audio))
            self.library_tree.see(str(audio))
        elif self.busy:
            self.status.set(tr('Откройте песню из другой папки после текущей задачи.'))
            return False
        else:
            self._open_library_folder(folder, requested=audio)
        return True

    def _copy_to_card(self, tracks, destination):
        self.library_session.card_destination = destination
        self._save_library()
        self.copying = True
        self._set_operation_notes(())

        def copy():
            def progress(index, total, track):
                self.events.put(('progress', tr('Копирование {0} из {1}. {2}', index, total, track.relative.name)))

            return copy_tracks(tracks, Path(destination), progress)

        self._background('copied', tr('Подготовка копирования…'), copy)

    def change_music(self, folder, items, *, recycle):
        if self.busy or folder is None or not items:
            return
        destination = None
        if not recycle:
            target = filedialog.askdirectory(parent=self.root, title=tr('Куда переместить музыку'),
                                             initialdir=folder.parent, mustexist=True)
            if not target:
                return
            destination = Path(target)
            if destination.resolve() == folder:
                self.status.set(tr('Выберите другую папку назначения.'))
                return
        files = {path for item in items if not item.shared for path in item.files}
        counts = Counter(path.suffix.casefold() for path in files)
        total = sum(counts[ext] for ext in AUDIO_EXTENSIONS)
        if not total:
            self.status.set(tr('У выбранных песен общие TXT или LRC. Уточните имена файлов.'))
            return
        volume = tr('Песен: {0}. LRC: {1}. TXT: {2}.', total, counts[".lrc"], counts[".txt"])
        if recycle:
            title = tr('Удалить в корзину')
            question = (tr('Отправить файлы в корзину Windows?\n{0}\n\nWindows запросит отдельное подтверждение, если корзина недоступна.', volume))
        else:
            title = tr('Переместить музыку')
            question = tr('Переместить файлы в папку «{0}»?\n{1}', destination, volume)
        if not messagebox.askyesno(title, question, parent=self.root):
            return
        self._remember_library_draft()
        self._set_operation_notes(())
        self.music_targets = frozenset(item.song.audio for item in items)
        hwnd = self.root.winfo_id()

        def change():
            if recycle:
                report = recycle_music(items, folder, hwnd)
            else:
                def progress(index, count, audio):
                    self.events.put(('progress', tr('Перемещение {0} из {1}. {2}', index, count, audio.name)))

                report = move_music(items, folder, destination, progress)
            return report, folder, destination

        self._background('music_changed', tr('Работа с файлами…'), change)

    def _finish_music_change(self, report, folder, destination):
        current = self._active_audio()
        if current in report.paths:
            self._stop_playback()
            self.playback.close()
            if self.track is not None:
                self._release_preview(self.track.preview)
            self.track = None
            self.library_selected = None
            self.library_dirty = False
            self.position = 0
            self.track_name.set(tr('Аудиофайл не выбран'))
            self.track_cover.configure(image=self.empty_cover)
            self.time_display.set('00:00.00 / 00:00.00')
            self.text.configure(state='normal')
            self._insert_text('')
            self._draw_wave()
        for old, new in report.paths.items():
            if new is not None and old in self.library_drafts:
                self.library_drafts[new] = self.library_drafts.pop(old)
            for root, session in self.library_session.folders.items():
                session.outcomes.pop(old, None)
                if session.track == old:
                    session.track = new if new and new.is_relative_to(root) else None
                    if session.track is None:
                        session.position = 0
        if self.manager is not None and self.manager.folder in (folder, destination):
            self.manager.reload()
        summary = tr('Перемещено песен: {0}.', len(report.paths)) if destination else tr('Убрано песен: {0}.', len(report.paths))
        if report.notes:
            summary += tr(' Замечаний: {0}.', len(report.notes))
        self._set_operation_notes(report.notes)
        affected = self.library_folder is not None and any(
            path is not None and path.is_relative_to(self.library_folder) for path in (folder, destination))
        if affected:
            self._open_library_folder(self.library_folder, completion=summary)
        else:
            self._save_library()
            self.status.set(summary)

    def _set_operation_notes(self, notes):
        self.operation_notes = tuple(notes)
        if self.operation_notes:
            self.operation_report.configure(text=tr('Замечания ({0})', len(notes)))
            self.operation_report.pack(side='right', padx=(6, 0))
        else:
            self.operation_report.pack_forget()

    def _show_operation_notes(self):
        show_operation_notes(self.root, self.operation_notes)

    def start_selected_batch(self):
        if self.busy or self.library_folder is None:
            return
        selected = frozenset(Path(item) for item in self.library_tree.selection())
        self.start_group(selected, replace_existing=True)

    def start_group(self, selected, *, replace_existing=False):
        if self.busy or self.library_folder is None or not selected or not selected <= self.library.keys():
            return
        existing = {}
        for path in selected if replace_existing else ():
            lrc = self.library[path].lrc or path.with_suffix('.lrc')
            try:
                if lrc.is_file():
                    existing[lrc] = lrc.read_bytes()
            except OSError as error:
                messagebox.showerror(tr('Синхронизировать выбранные'), f'{lrc.name}\n{error}', parent=self.root)
                return
        if existing and not messagebox.askyesno(tr('Синхронизировать выбранные'),
                tr('Выбрано треков: {0}. Готовых LRC: {1}.\n\nГотовые LRC будут заменены после успешной синхронизации. Продолжить?', len(selected), len(existing)), parent=self.root):
            return
        self._remember_library_draft()
        drafts = {path: self.library_drafts[path][0] for path in selected
                  if path in self.library_drafts and self.library_drafts[path][0].strip()}
        self._start_folder_batch(self.library_folder, selected, existing, drafts)

    def _start_folder_batch(self, folder, selected=None, replace_lrcs=None, drafts=None):
        stop = self.batch_stop = Event()
        paused = self.batch_pause = Event()
        self.pause_batch.configure(text=tr('Пауза'))
        self.pause_batch.state(['!disabled'])
        self.pause_batch.pack(side='right', padx=(8, 0))
        self.batch_paths = selected
        self.batch_inventory_ready = False
        self.batch_drafts = set(drafts or ())
        self.stop_batch.state(['!disabled'])
        self.stop_batch.pack(side='right', padx=(8, 0))
        options = BatchOptions(LANGUAGES[self.language.get()], MODELS[self.model.get()],
                               self.format.get() == 'words', self.countdown_enabled.get(),
                               self.batch_online_enabled.get())
        preview = Path(self.temp.name) / 'batch.wav'

        def inventory(scanned, songs):
            self.events.put(('batch_inventory', {song.audio for song in songs if song.state == 'queued'}))
            if selected is None:
                self.events.put(('library', (scanned, songs)))
            else:
                for song in songs:
                    self.events.put(('song', song))

        def process():
            return process_folder(folder, preview, self.aligner, options, stop,
                                  lambda message: self.events.put(('progress', message)), search=self.lyrics_search,
                                  inventory=inventory, changed=lambda song: self.events.put(('song', song)),
                                  selected=selected, replace_lrcs=replace_lrcs, drafts=drafts, paused=paused)

        status = tr('Выбрано треков: {0}. Подготовка…', len(selected)) if selected is not None else tr('Сканирование папки…')
        self._background('batch', status, process)

    def _update_batch_progress(self):
        if self.batch_total:
            done = self.batch_total - len(self.batch_pending)
            self.progress.configure(mode='determinate', maximum=self.batch_total, value=done)
            self.tracks.progress.configure(text=tr('Обработано {0} из {1}', done, self.batch_total))

    def toggle_batch_pause(self):
        if self.batch_stop is None or self.batch_stop.is_set():
            return
        if self.batch_pause.is_set():
            self.batch_pause.clear()
            self.pause_batch.configure(text=tr('Пауза'))
            self.status.set(tr('Обработка продолжается…'))
        else:
            self.batch_pause.set()
            self.pause_batch.configure(text=tr('Продолжить'))
            self.status.set(tr('Очередь на паузе. Начатые задачи завершатся.'))

    def cancel_batch(self):
        if self.batch_stop is not None:
            self.batch_stop.set()
            self.stop_batch.state(['disabled'])
            self.pause_batch.state(['disabled'])
            self.status.set(tr('Остановка после текущего трека…'))

    def _show_library(self, folder: Path, songs: list[FolderSong], requested=None):
        self.cover_stop.set()
        self.cover_stop = Event()
        self.cover_images.clear()
        self.library_names.clear()
        self.library_folder = folder
        session = self.library_session.folders.setdefault(folder, FolderState())
        self.library_tree.delete(*map(str, self.library))
        self.library = {song.audio: song for song in songs}
        for song in songs:
            self.library_tree.insert('', 'end', iid=str(song.audio), text=track_label(song.audio),
                                     image=self.empty_thumbnail,
                                     values=(tr(SONG_LABELS[song.state]),), tags=(song.state,))
        self.tracks.reset()
        self._filter_library()
        if songs:
            Thread(target=self._read_library_details, args=(self.cover_stop, songs), daemon=True).start()
        visible = self.library_tree.get_children()
        if requested in self.library:
            if str(requested) not in visible:
                self.library_status.set('Все статусы')
                self._filter_library()
            self.library_tree.selection_set(str(requested))
            self.library_tree.focus(str(requested))
            self.library_tree.see(str(requested))
            if requested != self.library_selected:
                self._activate_library_song(requested)
        elif self.library_selected in self.library:
            if str(self.library_selected) in visible:
                self.library_tree.selection_set(str(self.library_selected))
            self._show_song_detail(self.library[self.library_selected])
            if not self.library_dirty:
                self._load_song_content(self.library[self.library_selected])
        elif session.track in self.library:
            if str(session.track) in visible:
                self.library_tree.selection_set(str(session.track))
            self._activate_library_song(session.track, position=session.position)
        else:
            self._remember_library_draft()
            self.library_selected = None
            self.library_dirty = False
            self.library_detail.set(tr('Выберите песню.') if songs else tr('Поддерживаемых аудиофайлов нет.'))
            if not self.text.get('1.0', 'end-1c').strip() and visible:
                current = str(self.track.path.resolve()) if self.track is not None else ''
                self.library_tree.selection_set(current if current in visible else visible[0])

    def _filter_library(self, _=None):
        state = STATUS_FILTERS[self.library_status.get()]
        visible = [str(path) for path, song in self.library.items() if state is None or song.state == state]
        visible_set = set(visible)
        self.library_tree.selection_remove(*(item for item in self.library_tree.selection() if item not in visible_set))
        self.library_tree.set_children('', *visible)
        total = len(self.library)
        self.library_title.set(tr('Треков: {0}', total) if state is None else tr('Показано: {0} из {1}', len(visible), total))
        self._controls()

    def _read_library_details(self, stop, songs):
        for song in songs:
            if stop.is_set():
                return
            name, data = read_track_details(song.audio)
            self.events.put(('track_details', (stop, song.audio, name, data)))

    def _attach_library_details(self, stop, path, name, data):
        if stop is not self.cover_stop or path not in self.library:
            return
        self.library_names[path] = name
        self.library_tree.item(str(path), text=name)
        if data is not None:
            cover = tk.PhotoImage(master=self.root, data=data, format='PPM')
            thumbnail = cover.subsample(2)
            self.cover_images[path] = (cover, thumbnail)
            self.library_tree.item(str(path), image=thumbnail)
        self.tracks.update_song(path)
        if self.library_selected == path:
            self._show_song_detail(self.library[path])
            if self.track is None:
                self.track_name.set(name)
            self.track_cover.configure(image=self.cover_images.get(path, (self.empty_cover,))[0])

    def _update_library_song(self, song: FolderSong):
        previous = self.library[song.audio]
        self.library[song.audio] = song
        self.library_session.folders[self.library_folder].remember(song)
        self.library_tree.item(str(song.audio), values=(tr(SONG_LABELS[song.state]),), tags=(song.state,))
        if song.audio in self.batch_pending and song.state not in ('queued', 'search', 'ready', 'align'):
            self.batch_pending.remove(song.audio)
            self._update_batch_progress()
        filtered_state = STATUS_FILTERS[self.library_status.get()]
        if filtered_state is not None and (previous.state == filtered_state) != (song.state == filtered_state):
            self._filter_library()
        used_draft = song.state == 'saved' and song.audio in self.batch_drafts
        if used_draft:
            self.library_drafts.pop(song.audio, None)
        self.tracks.update_song(song.audio)
        if self.library_selected == song.audio:
            if used_draft:
                self.library_dirty = False
            self._show_song_detail(song)
            changed_files = (previous.transcript, previous.lrc) != (song.transcript, song.lrc)
            if not self.library_dirty and (changed_files or song.state == 'saved' and previous.state != 'saved'):
                self._load_song_content(song)
            self._controls()

    def _show_song_detail(self, song: FolderSong):
        meaning = {
            'saved': tr('Таймкоды сохранены в LRC рядом с песней.'),
            'existing': tr('Рядом с песней уже есть LRC.'),
            'missing': tr('Для синхронизации нужен текст.'),
            'stopped': tr('Песня ждёт синхронизации.'),
        }
        note = ' '.join((localized_note(song.note) or meaning.get(song.state, '')).split())
        if len(note) > 160:
            note = f'{note[:157]}…'
        self.library_detail.set(self._library_track_name(song.audio) + (f'\n{note}' if note else ''))

    def _library_track_name(self, path):
        return self.library_names.get(path) or track_label(path)

    def _reset_batch(self):
        self.pause_batch.pack_forget()
        self.stop_batch.pack_forget()
        self.batch_stop = self.batch_pause = None
        self.batch_pending.clear()
        self.batch_total = 0
        self.tracks.progress.configure(text='')
        self.progress.configure(mode='indeterminate', maximum=100, value=0)
        for song in tuple(self.library.values()):
            if self.batch_paths is None or song.audio in self.batch_paths:
                if song.state in ('queued', 'search', 'ready', 'align'):
                    self._update_library_song(replace(song, state='stopped'))
        self.batch_paths = None
        self.batch_drafts.clear()
        self.batch_inventory_ready = False

    def _finish_folder(self, report: BatchReport):
        self.status.set(report.summary())
        errors = [entry.note for entry in report.entries if entry.outcome == 'error' and entry.path not in self.library]
        if errors and self.library_selected is None:
            self.library_detail.set(errors[0])

    def _remember_library_draft(self):
        path = self._active_audio()
        if path is not None and self.library_dirty:
            self.library_drafts[path] = (
                self.text.get('1.0', 'end-1c'), self.lines, self.marks, self.line_ends, self.word_timed, self.countdowns,
                frozenset(self.weak_positions),
            )
            if path in self.library:
                self.tracks.update_song(path)

    def _remember_library(self):
        self._remember_library_draft()
        if self.library_folder is not None:
            state = self.library_session.folders[self.library_folder]
            state.filter = self.library_status.get()
            if self.library_selected is not None:
                if self.track is not None and self.track.path == self.library_selected:
                    state.position = self.position
                elif state.track != self.library_selected:
                    state.position = 0
                state.track = self.library_selected

    def _save_library(self):
        if not (self.library_session.folders or self.library_session.card_destination
                or self.library_session.accent or self.library_session.ui_language):
            return True
        try:
            self.library_session.save()
        except OSError as error:
            messagebox.showwarning(tr('Сохранение библиотеки'),
                                   tr('Не удалось сохранить папки и черновики.\n{0}', error), parent=self.root)
            return False
        return True

    def _select_library_song(self, _=None):
        selection = self.library_tree.selection()
        self.library_selection.set(tr('Выбрано: {0}', len(selection)) if selection else tr('Нет выделения'))
        self._controls()
        if not selection or self.selecting_all:
            return
        focus = self.library_tree.focus()
        path = Path(focus if focus in selection else selection[0])
        if path == self.library_selected or path not in self.library:
            return
        if self.job_kind in ('track', 'folder'):
            self.library_tree.selection_remove(*selection)
            if str(self.library_selected) in self.library_tree.get_children():
                self.library_tree.selection_set(str(self.library_selected))
            return
        self._activate_library_song(path)

    def _activate_library_song(self, path, *, position=0):
        self._remember_library_draft()
        self.library_selected = path
        self.library_dirty = False
        self.library_resume_position = position
        self._stop_playback()
        self.playback.close()
        if self.track is not None:
            self._release_preview(self.track.preview)
        self.track = None
        self.position = 0
        self.time_display.set('00:00.00 / 00:00.00')
        self.track_name.set(self._library_track_name(path))
        self.track_cover.configure(image=self.cover_images.get(path, (self.empty_cover,))[0])
        self._draw_wave()
        song = self.library[path]
        self._show_song_detail(song)
        self._load_song_content(song)
        if not self.library_loading:
            self._start_library_preview(path)

    def _load_song_content(self, song: FolderSong):
        text = ''
        saved = None
        issues = []
        weak_positions = song.weak_positions
        if song.audio in self.library_drafts:
            text, lines, marks, ends, word_timed, cues, weak_positions = self.library_drafts[song.audio]
            self.library_dirty = True
        else:
            transcript = song.transcript or song.audio.with_suffix('.txt')
            lrc = song.lrc or song.audio.with_suffix('.lrc')
            if song.lrc is not None or lrc.is_file():
                try:
                    saved = read_lrc(lrc)
                except (OSError, UnicodeError, ValueError) as error:
                    issues.append(f'LRC: {error}')
            if saved is not None:
                lines, marks, ends, word_timed, cues = saved.lines, saved.marks, saved.ends, saved.word_timed, saved.countdowns
                text = '\n'.join(line.text for line in lines)
            else:
                lines, marks, ends, word_timed, cues = [], [], [], [], {}
                if song.transcript is not None or transcript.is_file():
                    try:
                        text = read_lyrics(transcript)
                    except (OSError, UnicodeError) as error:
                        issues.append(f'TXT: {error}')

        self.text.configure(state='normal')
        self.text.delete('1.0', 'end')
        self.text.insert('1.0', text)
        self.text.edit_reset()
        self.text.edit_modified(False)
        if marks:
            self._load_result(lines, marks, ends, TimingWarnings(weak_positions), word_timed=word_timed,
                              cues=cues, announce=False)
        else:
            self._reset_result()
            self.tabs.select(self.text_tab)
        if issues:
            detail = self._library_track_name(song.audio) + '\n' + '\n'.join(issues)
            if self.library_selected == song.audio:
                self.library_detail.set(detail)
            else:
                self.status.set(detail)
        self._controls()

    def _start_library_preview(self, path: Path):
        self.library_loading = True

        def prepare():
            preview = None
            try:
                fd, filename = tempfile.mkstemp(prefix='library-', suffix='.wav', dir=self.temp.name)
                os.close(fd)
                preview = Path(filename)
                track = prepare_audio(path, preview)
            except Exception as error:
                if preview is not None:
                    self._release_preview(preview)
                self.events.put(('library_preview', (path, None, str(error))))
            else:
                self.events.put(('library_preview', (path, track, '')))

        Thread(target=prepare, daemon=True).start()

    def _release_preview(self, preview):
        if (preview.parent == Path(self.temp.name) and preview.name.startswith('library-')
                and (self.job_track is None or self.job_track.preview != preview)):
            try:
                preview.unlink(missing_ok=True)
            except OSError:
                pass

    def _attach_library_preview(self, path, track, error):
        self.library_loading = False
        if path == self.library_selected:
            if track is not None:
                self._load_track(track, keep_result=True)
                if self.library_resume_position:
                    self.seek(self.library_resume_position)
                    row = bisect_right(self.line_starts, self.position) - 1
                    if row >= 0:
                        self.tree.selection_set(str(row))
                        self.tree.see(str(row))
                    self.library_resume_position = 0
            else:
                self.library_detail.set(tr('{0}\nАудио: {1}', self._library_track_name(path), error))
            self._controls()
        else:
            if track is not None:
                self._release_preview(track.preview)
            if self.library_selected is not None:
                self._start_library_preview(self.library_selected)

    def choose_text(self):
        chosen = filedialog.askopenfilename(parent=self.root, title=tr('Открыть текст песни'),
                                            filetypes=[(tr('Текстовые файлы'), '*.txt'), (tr('Все файлы'), '*.*')])
        if not chosen:
            return
        try:
            content = read_lyrics(Path(chosen))
        except (OSError, UnicodeError) as error:
            messagebox.showerror(tr('Текст песни'), str(error), parent=self.root)
            return
        self._insert_text(content)

    def find_online_text(self):
        self._start_online_search('online_text')

    def compare_online_text(self):
        self._start_online_search('online_versions')

    def _start_online_search(self, kind):
        if self.busy or not self.track:
            return
        track = self.track
        pending = self.pending_lyrics.pop((track.path, kind), None)
        if pending:
            self._review_online_text(pending)
            return
        if kind == 'online_versions':
            self._background(kind, tr('Поиск версий текста…'), lambda: list(self.lyrics_search.versions(track)), track=track)
        else:
            has_text = bool(self.text.get('1.0', 'end-1c').strip())
            self._background(kind, tr('Поиск текста онлайн…'), lambda: (self.lyrics_search.find(track), has_text), track=track)

    def _review_online_text(self, matches):
        current = self.text.get('1.0', 'end-1c')

        def use(text, sources):
            self._apply_online_text(text, sources)

        show_lyric_versions(self.root, current, lambda _: iter(matches), use)

    def _apply_online_text(self, text, source):
        self.tabs.select(self.text_tab)
        self._insert_text(text)
        self.status.set(tr('Текст из {0} добавлен. Проверьте его и нажмите «{1}».',
                           source, tr('Синхронизировать трек')))

    def _finish_online_search(self, kind, data, path):
        if kind == 'online_versions':
            matches, review = data, True
        else:
            match, review = data
            matches = [match] if match else []
        current = path == self._active_audio()
        if not matches:
            self.status.set(tr('Текст в онлайн-источниках не найден.') if current else
                            tr('Текст не найден для «{0}».', self._library_track_name(path)))
        elif review:
            if current:
                self.status.set(tr('Текст найден. Выберите вариант.'))
                self._review_online_text(matches)
            else:
                self.pending_lyrics[path, kind] = matches
                self.status.set(tr('Текст найден для «{0}». Откройте песню для выбора.', self._library_track_name(path)))
        elif current:
            self._apply_online_text(matches[0].text, matches[0].source)
        else:
            self.library_drafts[path] = (matches[0].text, [], [], [], [], {}, frozenset())
            self.status.set(tr('Текст найден и сохранён как черновик для «{0}».', self._library_track_name(path)))

    def _insert_text(self, content: str):
        self.text.delete('1.0', 'end')
        self.text.insert('1.0', content)
        self._text_changed()
        self.text.focus_set()

    def start_alignment(self):
        if self.busy or not self.track:
            return
        text = self.text.get('1.0', 'end-1c')
        try:
            lines = parse_lyrics(text)
        except ValueError as error:
            self.status.set(str(error))
            return
        track = self.track
        language, size = LANGUAGES[self.language.get()], MODELS[self.model.get()]

        def align():
            update = lambda message: self.events.put(('progress', message))
            marks, line_ends, weak = self.aligner.run(track, lines, language, size, update)
            return text, lines, marks, line_ends, weak

        self._background('aligned', tr('Подготовка синхронизации…'), align, track=track)

    def _load_track(self, track, *, keep_result=False):
        self.playback.close()
        if self.track is not None and self.track.preview != track.preview:
            self._release_preview(self.track.preview)
        if not keep_result:
            self._reset_result()
            self.tabs.select(self.text_tab)
        self.track = track
        self.position = 0
        if not keep_result:
            self.open_track_cover = (tk.PhotoImage(master=self.root, data=track.cover, format='PPM')
                                     if track.cover else self.empty_cover)
            self.track_cover.configure(image=self.open_track_cover)
        self._fit_name()
        try:
            self.playback.open(track.preview)
        except OSError as error:
            self.playback.close()
            self.status.set(tr('Предпрослушивание недоступно. Синхронизация доступна. {0}', error))
        else:
            if keep_result:
                self._draw_wave()
                return
            self.status.set(tr('Аудиофайл открыт. Добавьте текст и запустите синхронизацию.'))
        self._draw_wave()

    def _load_result(self, lines, marks, line_ends, weak, *, word_timed=None, cues=None, announce=True):
        self._reset_result()
        self.lines, self.marks, self.line_ends = lines, marks, line_ends
        self.weak_positions = set(getattr(weak, 'positions', ()))
        weak_rows = {row for row, _ in self.weak_positions}
        self.line_starts = [marks_row[0] for marks_row in marks]
        self.word_timed = word_timed if word_timed is not None else [True] * len(lines)
        self.countdowns = cues if cues is not None else countdown_starts(self.line_starts, self.line_ends)
        for index, (line, row) in enumerate(zip(lines, marks)):
            parent = str(index)
            self.tree.insert('', 'end', iid=parent, text=line.text, values=(format_stamp(row[0]),),
                             tags=('weak_timing',) if index in weak_rows else ())
            if not self.word_timed[index]:
                continue
            for subindex, (word, mark) in enumerate(zip(line.words, row)):
                self.tree.insert(parent, 'end', iid=f'{parent}.{subindex}',
                                 text=line.text[word.start:word.stop], values=(format_stamp(mark),),
                                 tags=('weak_timing',) if (index, subindex) in self.weak_positions else ())
        self.tree.selection_set('0')
        self.tabs.select(self.timing_tab)
        self._select_time()
        self._show_preview()
        if announce:
            count = tr('Строк в результате: {0}.', len(lines))
            self.status.set(tr('{0} Проверьте совпадение с записью перед экспортом.', count) if not weak else
                            tr('{0} Слов с неточными метками: {1}. Строки для проверки выделены красным.', count, weak))

    def _tick(self):
        while True:
            try:
                event, data = self.events.get_nowait()
            except Empty:
                break
            if event == 'batch_inventory':
                self.batch_pending = data
                self.batch_total = len(data)
                self.progress.stop()
                self._update_batch_progress()
                continue
            if event == 'library':
                if self.batch_stop is not None:
                    self.batch_inventory_ready = True
                self._show_library(*data)
                continue
            if event == 'song':
                self._update_library_song(data)
                continue
            if event == 'library_preview':
                self._attach_library_preview(*data)
                continue
            if event == 'track_details':
                self._attach_library_details(*data)
                continue
            if event == 'progress':
                if self.batch_stop is None or not (self.batch_stop.is_set() or self.batch_pause.is_set()):
                    self.status.set(data)
                continue
            job_kind, job_track = self.job_kind, self.job_track
            self.busy = False
            self.job_kind = None
            self.job_track = None
            self.music_targets = frozenset()
            if job_track is not None and (self.track is None or self.track.preview != job_track.preview):
                self._release_preview(job_track.preview)
            self.copying = False
            self.progress.stop()
            self.progress.pack_forget()
            if job_kind == 'batch':
                self._reset_batch()
            if event == 'error':
                if job_kind in ('online_text', 'online_versions'):
                    name = self._library_track_name(job_track.path)
                    self.status.set(tr('Онлайн-поиск не вернул текст для «{0}». Некоторые источники недоступны.', name))
                elif job_kind == 'aligned' and job_track.path != self._active_audio():
                    self.status.set(tr('Ошибка синхронизации «{0}». {1}', self._library_track_name(job_track.path), data))
                else:
                    self.status.set(tr('Обработка не завершилась. {0}', data))
            elif event == 'track':
                self._load_track(data)
                transcript = data.path.with_suffix('.txt')
                lrc = data.path.with_suffix('.lrc')
                transcript = transcript if transcript.is_file() else None
                lrc = lrc if lrc.is_file() else None
                if transcript or lrc or data.path in self.library_drafts:
                    self._load_song_content(FolderSong(data.path, transcript, lrc, 'existing' if lrc else 'ready'))
            elif event == 'aligned':
                text, lines, marks, ends, weak = data
                if job_track.path == self._active_audio():
                    self._load_result(lines, marks, ends, weak)
                    self.library_dirty = True
                else:
                    cues = countdown_starts([row[0] for row in marks], ends)
                    weak_positions = frozenset(getattr(weak, 'positions', ()))
                    self.library_drafts[job_track.path] = (
                        text, lines, marks, ends, [True] * len(lines), cues, weak_positions)
                    name = self._library_track_name(job_track.path)
                    self.status.set(tr('Таймкоды для «{0}» рассчитаны. Черновик доступен при открытии песни.', name))
            elif event == 'batch':
                self._finish_folder(data)
            elif event == 'folder':
                report, songs, requested, completion = data
                if report is None:
                    self.library_title.set(tr('Папка недоступна'))
                    self.library_detail.set(tr('Подключите диск или выберите другую папку.'))
                    self.status.set(tr('Папка сохранена. Выберите её ещё раз, когда диск будет доступен.'))
                else:
                    session = self.library_session.folders[self.library_folder]
                    songs = [session.restore(replace(song, state='stopped') if song.state == 'queued' else song)
                             for song in songs]
                    self._show_library(report.folder, songs, requested=requested)
                    self.status.set(tr('Треков в папке: {0}. Выделите песни для синхронизации.', len(songs)) if songs
                                    else tr('Аудиофайлы поддерживаемых форматов не найдены.'))
                    if report.entries and self.library_selected is None:
                        self.library_detail.set(report.entries[0].note)
                    if requested is not None and requested not in self.library:
                        self.status.set(tr('Трек больше не найден в папке.'))
                    elif completion:
                        self.status.set(completion)
            elif event == 'music_changed':
                self._finish_music_change(*data)
            elif event == 'copied':
                counts, notes = data
                summary = tr('Копирование завершено. Скопировано треков: {0}.', counts["copied"])
                if counts['unchanged']:
                    summary += tr(' Уже были на карте: {0}.', counts["unchanged"])
                if notes:
                    summary += tr(' Пропущено: {0}.', counts["conflict"] + counts["error"])
                self._set_operation_notes(notes)
                self.status.set(summary)
            elif event in ('online_text', 'online_versions'):
                self._controls()
                self._finish_online_search(event, data, job_track.path)
            self._controls()
        if self.playing and self.track:
            try:
                position = self.playback.position()
            except OSError as error:
                self._audio_error(error)
            else:
                self.position = min(position, self.track.duration)
                if self.position >= self.track.duration - 30:
                    self._stop_playback()
                self._update_position()
        self.root.after(70, self._tick)

    def _draw_wave(self, _=None):
        canvas = self.waveform
        canvas.delete('wave')
        width, height = canvas.winfo_width(), canvas.winfo_height()
        if not self.track:
            canvas.create_line(5, height / 2, width - 5, height / 2, fill=EDGE, tags='wave')
        else:
            axis = height - 19
            segments = max(2, min(8, width // 135))
            for step in range(segments + 1):
                x = 6 + (width - 12) * step / segments
                canvas.create_line(x, 5, x, axis, fill=GRID, tags='wave')
                seconds = self.track.duration * step // (1000 * segments)
                anchor = 'w' if step == 0 else 'e' if step == segments else 'center'
                canvas.create_text(x, height - 10, text=f'{seconds // 60}:{seconds % 60:02}', anchor=anchor,
                                   fill=MUTED, font=(MONO, 8), tags='wave')
            peaks = self.track.peaks
            bars = min(len(peaks), max(1, (width - 12) // 3))
            peak_max = max(0.06, max(peaks, default=0))
            space = max(1, width - 12) / max(1, bars)
            for index in range(bars):
                start = index * len(peaks) // bars
                end = (index + 1) * len(peaks) // bars
                peak = max(peaks[start:end])
                x = 6 + (index + 0.5) * space
                size = max(1, (axis / 2 - 5) * peak / peak_max)
                canvas.create_line(x, axis / 2 - size, x, axis / 2 + size,
                                   fill=WAVE, width=max(1, int(space * 0.55)), tags=('wave', 'wave_bar'))
        self._update_position()

    def _update_position(self):
        self.waveform.delete('head')
        if self.track:
            x = 6 + (self.waveform.winfo_width() - 12) * self.position / self.track.duration
            self.waveform.create_line(x, 3, x, self.waveform.winfo_height() - 18,
                                      fill=self.accent, width=2, tags='head')
            self.time_display.set(f'{format_stamp(self.position)} / {format_stamp(self.track.duration)}')
        self._show_preview()

    def _seek_click(self, event):
        if self.track:
            self.waveform.focus_set()
            ratio = (event.x - 6) / max(1, self.waveform.winfo_width() - 12)
            self.seek(round(self.track.duration * ratio))

    def _show_preview(self):
        text = tr('Здесь появится текущая строка')
        active = None
        if self.marks:
            index = bisect_right(self.line_starts, self.position) - 1
            if self.playing and index >= 0 and index != self.playing_line and self.root.focus_get() != self.timestamp:
                self.playing_line = index
                item = str(index)
                self.tree.selection_set(item)
                self.tree.see(item)
            countdown = self.countdowns.get(index + 1)
            if self.countdown_enabled.get() and countdown is not None and self.position >= countdown:
                text = str(COUNTDOWN_SECONDS - (self.position - countdown) // 1000)
                active = (0, len(text))
            elif index < 0:
                text = tr('До первой строки')
            else:
                line = self.lines[index]
                text = line.text
                if self.word_timed[index]:
                    word = line.words[bisect_right(self.marks[index], self.position) - 1]
                    active = (word.start, word.stop)
                else:
                    active = (0, len(text))
        if (text, active) == self.last_preview:
            return
        changed_line = self.last_preview is None or self.last_preview[0] != text
        self.last_preview = (text, active)
        if not self.marks:
            self.lyric_area.grid_remove()
        elif not self.lyric_area.winfo_manager():
            self.lyric_area.grid()
        if changed_line:
            self.preview.configure(state='normal')
            self.preview.delete('1.0', 'end')
            self.preview.insert('1.0', text)
            self.preview.tag_add('center', '1.0', 'end')
            self.preview.configure(state='disabled')
            self._fit_preview()
        self.preview.tag_remove('active', '1.0', 'end')
        self.preview.tag_remove('word', '1.0', 'end')
        if active:
            start, end = active
            # Tk counts UTF-16 code units on Windows.
            first = len(text[:start].encode('utf-16-le')) // 2
            last = len(text[:end].encode('utf-16-le')) // 2
            self.preview.tag_add('active', f'1.{first}', f'1.{last}')
            if start or end < len(text):
                self.preview.tag_add('word', f'1.{first}', f'1.{last}')
            self.preview.see(f'1.{first}')

    def seek(self, position):
        if not self.track:
            return
        self.position = min(self.track.duration, max(0, position))
        if self.playing:
            try:
                self.playback.stop()
                if self.position < self.track.duration:
                    self.playback.play(self.position)
                else:
                    self.playing = False
                    self.play.configure(text=tr('Слушать'))
            except OSError as error:
                self._audio_error(error)
        self._update_position()

    def _audio_error(self, error):
        self.playing = False
        self.play.configure(text=tr('Слушать'))
        self.status.set(tr('Не удалось воспроизвести аудио. {0}', error))

    def _stop_playback(self):
        if self.playing:
            try:
                self.playback.stop()
                self.position = min(self.track.duration, self.playback.position())
            except OSError as error:
                self._audio_error(error)
            self.playing = False
        self.playing_line = None
        self.play.configure(text=tr('Слушать'))

    def toggle_play(self):
        if not self.track or not self.playback.loaded:
            return
        if self.playing:
            self._stop_playback()
            self._update_position()
            return
        if self.position >= self.track.duration - 30:
            self.seek(0)
        try:
            self.playback.play(self.position)
        except OSError as error:
            self._audio_error(error)
        else:
            self.playing = True
            self.playing_line = None
            self.play.configure(text=tr('Пауза'))
            self._show_preview()

    def _selected(self):
        selection = self.tree.selection()
        if selection and self.marks:
            row, dot, word = selection[0].partition('.')
            return int(row), int(word) if dot else None
        return None

    def _select_time(self, _=None):
        selection = self._selected()
        if selection:
            row, word = selection
            self.edit_time.set(format_stamp(self.marks[row][word or 0]))
        self._controls()

    def _seek_row(self, event, *, start=False):
        if not self.track or not self.marks:
            return
        item = self.tree.identify_row(event.y)
        if (not item or self.tree.identify_region(event.x, event.y) not in ('tree', 'cell')
                or self.tree.identify_element(event.x, event.y).endswith('indicator')):
            return
        self.tree.selection_set(item)
        self._seek_selected_time(start)

    def _play_row(self, event):
        if event.type == tk.EventType.ButtonPress:
            self._seek_row(event, start=True)
        else:
            self._seek_selected_time(True)

    def _seek_selected_time(self, start):
        selection = self._selected()
        if selection and self.track:
            row, word = selection
            mark = self.marks[row][word or 0]
            if bisect_right(self.line_starts, mark) - 1 == row:
                self.playing_line = row
            self.seek(mark)
            if start and not self.playing:
                self.toggle_play()

    def set_from_audio(self):
        self.edit_time.set(format_stamp(self.position))
        self.apply_time()

    def apply_time(self, _=None):
        selection = self._selected()
        if not selection or not self.track or not self._can_edit_track():
            return
        row, word = selection
        current = self.marks[row]
        previous = self.marks[row - 1][-1] if row > 0 else 0
        following = self.marks[row + 1][0] if row + 1 < len(self.marks) else self.track.duration
        try:
            mark = parse_stamp(self.edit_time.get())
            if word is None:
                lower, upper = previous, following - (current[-1] - current[0])
            else:
                lower = current[word - 1] if word > 0 else previous
                upper = current[word + 1] if word + 1 < len(current) else following
            if not lower <= mark <= upper:
                raise ValueError(tr('Допустимое время от {0} до {1}.', format_stamp(lower), format_stamp(upper)))
        except ValueError as error:
            self.status.set(str(error))
            return
        last_word_start = current[-1]
        if word is None:
            shift = mark - current[0]
            self.marks[row] = [value + shift for value in current]
        else:
            if current[word] != mark and lower < mark < upper:
                self.weak_positions.discard((row, word))
            current[word] = mark
        end_shift = self.marks[row][-1] - last_word_start
        self.line_ends[row] = min(self.track.duration, self.line_ends[row] + end_shift)
        self.line_starts[row] = self.marks[row][0]
        self.countdowns = countdown_starts(self.line_starts, self.line_ends)
        self.tree.set(str(row), 'time', format_stamp(self.line_starts[row]))
        self.tree.item(str(row), tags=('weak_timing',) if any(i == row for i, _ in self.weak_positions) else ())
        if self.word_timed[row]:
            for index, value in enumerate(self.marks[row]):
                self.tree.set(f'{row}.{index}', 'time', format_stamp(value))
                self.tree.item(f'{row}.{index}', tags=('weak_timing',) if (row, index) in self.weak_positions else ())
        if self._active_audio() is not None:
            self.library_dirty = True
        self._show_preview()
        self.status.set(tr('Таймкод изменён.'))

    def export(self):
        if not self.marks or not self.track or not self._can_edit_track():
            return
        chosen = filedialog.asksaveasfilename(parent=self.root, title=tr('Сохранить для Q2 Pod'),
                                              defaultextension='.lrc', filetypes=[(tr('Текст песни LRC'), '*.lrc')],
                                              initialdir=self.track.path.parent,
                                              initialfile=self.track.path.with_suffix('.lrc').name)
        if not chosen:
            return
        path = Path(chosen)
        if path.suffix.casefold() != '.lrc':
            messagebox.showerror(tr('Сохранить LRC'), tr('Укажите имя файла с расширением .lrc.'), parent=self.root)
            return
        if path.resolve() == self.track.path.resolve():
            messagebox.showerror(tr('Сохранить LRC'), tr('Укажите отдельный файл для текста.'), parent=self.root)
            return
        try:
            countdowns = self.countdowns if self.countdown_enabled.get() else None
            save_lrc(path, render_lrc(self.lines, self.marks, self.format.get() == 'words', countdowns, self.word_timed))
        except OSError as error:
            messagebox.showerror(tr('Сохранить LRC'), str(error), parent=self.root)
        else:
            self.status.set(tr('Сохранено в {0}', path))
            if self.library_selected is not None and path.resolve() == self.library_selected.with_suffix('.lrc').resolve():
                song = self.library[self.library_selected]
                self._update_library_song(FolderSong(song.audio, song.transcript, path, 'saved',
                                                     weak_positions=frozenset(self.weak_positions)))
                self.library_drafts.pop(self.library_selected, None)
                self.library_dirty = False
            elif self.library_selected is None and path.resolve() == self.track.path.with_suffix('.lrc').resolve():
                self.library_drafts.pop(self.track.path, None)
                self.library_dirty = False

    def close(self):
        if self.job_kind == 'music_changed':
            self.status.set(tr('Дождитесь окончания работы с файлами.'))
            return
        if self.copying:
            self.status.set(tr('Дождитесь окончания копирования на карту.'))
            return
        if self.batch_stop is not None:
            self.cancel_batch()
            return
        if self.busy and not messagebox.askyesno(tr('Закрыть {0}', APP_NAME), tr('Обработка ещё идёт. Закрыть программу?'), parent=self.root):
            return
        self._remember_library()
        if not self._save_library() and not messagebox.askyesno(
                tr('Закрыть {0}', APP_NAME), tr('Закрыть без сохранения изменений библиотеки?'), parent=self.root):
            return
        self.cover_stop.set()
        try:
            self.playback.close()
            self.temp.cleanup()
        finally:
            self.root.destroy()


if __name__ == '__main__':
    os.environ.setdefault('HF_HUB_DISABLE_XET', '1')
    os.environ.setdefault('HF_HUB_DISABLE_PROGRESS_BARS', '1')
    root = tk.Tk()
    Studio(root)
    root.mainloop()
