"""Bulk operations on the current recursive library, independent of the editor selection."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from i18n import localized_note, tr
from batch import SONG_LABELS
from library_actions import search_words
from wave_style import TYPE, bind_select_all


class TrackPanel(ttk.Frame):
    def __init__(self, parent, studio):
        super().__init__(parent, padding=15, style='Surface.TFrame')
        self.studio = studio
        self.checked = set()
        self.checked_lrc = set()
        self.visible = []
        self._rows = []
        self.built = False
        self.refresh_id = None
        self.query = tk.StringVar(self)
        self.replace = tk.BooleanVar(self)

        def row():
            bar = ttk.Frame(self, style='Panel.TFrame')
            bar.pack(fill='x', pady=(0, 9))
            return bar

        top = row()
        ttk.Label(top, text=tr('Треки'), font=(TYPE, 15, 'bold'), style='Panel.TLabel').pack(side='left')
        self.folders = ttk.Combobox(top, state='readonly', textvariable=studio.folder_choice, width=13)
        self.folders.pack(side='left', padx=(14, 7), expand=True, fill='x')
        self.folders.bind('<<ComboboxSelected>>', studio._switch_library_folder)
        self.browse = ttk.Button(top, text=tr('Открыть папку'), command=lambda: studio.choose_folder(run_batch=False))
        self.browse.pack(side='left')
        ttk.Label(top, text=tr('Поиск'), style='PanelMuted.TLabel').pack(side='left', padx=(18, 7))
        self.search = ttk.Entry(top, textvariable=self.query, width=14)
        self.search.pack(side='left', expand=True, fill='x')
        self.search.bind('<Escape>', lambda _: self.query.set(''))
        self.query.trace_add('write', self._filter)

        presets = row()
        self.presets = {}
        for label in ('Выделить все', 'Без LRC', 'С LRC', 'В ожидании', 'Без текста', 'Ошибки', 'Снять'):
            button = ttk.Button(presets, text=tr(label), command=lambda key=label: self.choose(key))
            button.pack(side='left', padx=(0, 6))
            self.presets[label] = button
        self.counter = ttk.Label(presets, style='PanelMuted.TLabel', anchor='e', width=1)
        self.counter.pack(side='right', fill='x', expand=True)

        listing = ttk.Frame(self, style='Panel.TFrame')
        listing.pack(expand=True, fill='both')
        columns = ('pick', 'name', 'audio', 'lyrics', 'status')
        self.tree = ttk.Treeview(listing, columns=columns, show='headings', selectmode='none', height=4)
        for key, title, size in zip(columns, ('☐', tr('Исполнитель и название'), tr('Формат'), tr('Текст'), tr('Статус')),
                                    (46, 290, 90, 120, 192)):
            anchor = 'center' if key == 'pick' else 'w'
            self.tree.heading(key, text=title, anchor=anchor)
            self.tree.column(key, width=size, minwidth=140 if key == 'name' else size,
                             anchor=anchor, stretch=key == 'name')
        self.tree.heading('pick', command=self._toggle_all)
        self.tree.tag_configure('error', foreground='#ffc1b8')
        self.set_color(studio.accent)
        scroll = ttk.Scrollbar(listing, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.tree.pack(side='left', expand=True, fill='both')
        self.empty = ttk.Label(self.tree, style='Hint.TLabel')
        self.tree.bind('<ButtonPress-1>', self._click)
        self.tree.bind('<Double-Button-1>', self._open)
        self.tree.bind('<Return>', self._open)
        self.tree.bind('<space>', self._toggle_focused)
        self.tree.bind('<Up>', lambda _: self._move(-1))
        self.tree.bind('<Down>', lambda _: self._move(1))
        bind_select_all(self.tree, lambda _: self.choose('Выделить все'))
        self.tree.bind('<Escape>', lambda _: self.choose('Снять'))

        self.hint = ttk.Label(self, style='PanelMuted.TLabel', width=1)
        self.hint.pack(fill='x', pady=(6, 9))
        settings = row()
        self.menus = []
        for title, variable, width in [(tr('Язык'), studio.language, 13), (tr('Модель'), studio.model, 9)]:
            ttk.Label(settings, text=title, style='PanelMuted.TLabel').pack(side='left', padx=(0, 6))
            menu = ttk.Combobox(settings, textvariable=variable, values=variable.labels, state='readonly', width=width)
            menu.pack(side='left', padx=(0, 14))
            self.menus.append(menu)
        self.online = ttk.Checkbutton(settings, text=tr('Текст из сети'), variable=studio.batch_online_enabled)
        self.online.pack(side='left')
        self.overwrite = ttk.Checkbutton(settings, text=tr('Обновить готовые LRC'), variable=self.replace,
                                         command=self.update_actions)
        self.overwrite.pack(side='right')
        actions = ttk.Frame(self, style='Panel.TFrame')
        actions.pack(fill='x')
        self.run = ttk.Button(actions, text=tr('Создать LRC'), style='Action.TButton', command=self._run)
        self.run.pack(side='right')
        self.copy = ttk.Button(actions, text=tr('На карту'), style='Folder.TButton', command=self._copy)
        self.copy.pack(side='right', padx=8)
        self.progress = ttk.Label(actions, style='PanelMuted.TLabel')
        self.progress.pack(side='right', padx=(0, 6))
        self.scope = ttk.Label(actions, style='Panel.TLabel', width=1)
        self.scope.pack(side='left', fill='x', expand=True)

    def set_color(self, accent):
        for tag in ('saved', 'existing'):
            self.tree.tag_configure(tag, foreground=accent)

    def show(self):
        self.pack(fill='both', expand=True)
        if not self.built:
            self._build()
        elif self.studio.library_selected in self.studio.library:
            self._paint(self.studio.library_selected)

    def reset(self):
        self.built = False
        self.checked.clear()
        self.checked_lrc.clear()
        self.visible.clear()
        self.replace.set(False)
        self.query.set('')
        if self.studio.tracks_mode:
            self._build()

    def _build(self):
        # Include rows detached by the last search.
        self.tree.delete(*self._rows)
        self._rows = [str(path) for path in self.studio.library]
        for item in self._rows:
            self.tree.insert('', 'end', iid=item)
        self.built = True
        for path in self.studio.library:
            self._paint(path)
        self._filter()

    def _paint(self, path):
        song = self.studio.library[path]
        source = (tr('Черновик') if path in self.studio.library_drafts else 'LRC' if song.lrc else
                  'TXT' if song.transcript else tr('Нет'))
        self.tree.item(str(path), values=('☑' if path in self.checked else '☐', self.studio._library_track_name(path),
                                          path.suffix[1:].upper(), source, tr(SONG_LABELS[song.state])), tags=(song.state,))

    def update_song(self, path):
        if self.built:
            self._paint(path)
            if path in self.checked and self.studio.library[path].lrc:
                self.checked_lrc.add(path)
            else:
                self.checked_lrc.discard(path)
            if self.refresh_id is None:
                self.refresh_id = self.after_idle(self._refresh)

    def _refresh(self):
        self.refresh_id = None
        if self.query.get():
            self._filter()
        else:
            self.update_actions()

    def _filter(self, *_):
        if not self.built:
            return
        words = search_words(self.query.get())

        def matches(path):
            name = ' '.join(search_words(self.studio._library_track_name(path) + ' ' + path.stem))
            return all(word in name for word in words)

        visible = [path for path in self.studio.library if not words or matches(path)]
        if self.visible == visible:
            self.update_actions()
            return
        self.visible = visible
        self.tree.set_children('', *map(str, self.visible))
        self._select(self.checked.intersection(self.visible))
        if self.visible and self.tree.focus() not in set(map(str, self.visible)):
            self.tree.focus(str(self.visible[0]))

    def _select(self, paths):
        self.replace.set(False)
        for path in self.checked ^ paths:
            self.tree.set(str(path), 'pick', '☑' if path in paths else '☐')
        self.checked = paths
        self.checked_lrc = {p for p in paths if self.studio.library[p].lrc}
        self.tree.selection_set(*map(str, paths))
        self.update_actions()
        return 'break'

    def choose(self, label):
        def match(song):
            if label == 'Без LRC':
                return song.lrc is None
            if label == 'С LRC':
                return song.lrc is not None
            if label == 'Ошибки':
                return song.state == 'error'
            if label == 'В ожидании':
                return song.state == 'stopped'
            if label == 'Без текста':
                return not (song.lrc or song.transcript or song.audio in self.studio.library_drafts)
            return label == 'Выделить все'
        return self._select({path for path in self.visible if match(self.studio.library[path])})

    def _toggle_all(self):
        self.choose('Снять' if len(self.checked) == len(self.visible) else 'Выделить все')

    def _click(self, event):
        item = self.tree.identify_row(event.y)
        if item and self.tree.identify_region(event.x, event.y) == 'cell':
            self.studio._outside_appearance(event)
            self.tree.focus_set()
            self.tree.focus(item)
            return self._toggle_focused()

    def _move(self, step):
        current = self.tree.focus()
        if current:
            item = self.tree.next(current) if step > 0 else self.tree.prev(current)
            if item:
                self.tree.focus(item)
                self.tree.see(item)
        return 'break'

    def _toggle_focused(self, _=None):
        item = self.tree.focus()
        if item and Path(item) in self.visible:
            path = Path(item)
            self.replace.set(False)
            if path in self.checked:
                self.checked.remove(path)
                self.checked_lrc.discard(path)
            else:
                self.checked.add(path)
                if self.studio.library[path].lrc:
                    self.checked_lrc.add(path)
            self.tree.selection_toggle(item)
            self._paint(path)
            self.update_actions()
        return 'break'

    def _open(self, event):
        item = self.tree.focus() if event.keysym == 'Return' else self.tree.identify_row(event.y)
        if item and Path(item) in self.visible:
            if event.keysym != 'Return':
                if self.tree.identify_column(event.x) == '#1':
                    return 'break'
                # The first click toggled a checkbox. Opening the editor should
                # leave the original batch selection intact.
                self._toggle_focused()
            self.studio._open_report_track(self.studio.library_folder, Path(item))
        return 'break'

    def _targets(self):
        return frozenset(self.checked if self.replace.get() else self.checked - self.checked_lrc)

    def _run(self):
        self.studio.start_group(self._targets(), replace_existing=self.replace.get())
        self.replace.set(False)
        self.update_actions()

    def _copy(self):
        self.studio.review_card_copy(self.studio.library_folder,
                                     [self.studio.library[p] for p in self.visible if p in self.checked])

    def update_actions(self):
        if not self.studio.tracks_mode or not self.built:
            return
        count, visible = len(self.checked), len(self.visible)
        total = len(self.studio.library)
        unlocked = not self.studio.busy
        self.counter.configure(text=tr('Выбрано {0} из {1}', count, visible))
        self.tree.heading('pick', text='☑' if count and count == visible else '☐')
        if visible:
            self.empty.place_forget()
        else:
            self.empty.configure(text=tr('Совпадений нет') if total else tr('Идёт сканирование…') if not unlocked else
                                 tr('Откройте папку с музыкой, чтобы выбрать треки'))
            self.empty.place(relx=.5, rely=.55, anchor='center')
        targets = count if self.replace.get() else count - len(self.checked_lrc)
        self.run.configure(text=(tr('Обновить LRC') if self.replace.get() else tr('Создать LRC'))
                           + (f' ({targets})' if count else ''))
        self.copy.configure(text=tr('На карту ({0})', count) if count else tr('На карту'))
        self.scope.configure(text=tr('Готовые LRC будут заменены после подтверждения.') if self.replace.get()
                             else tr('Готовые LRC пропускаются.'))
        note = self.studio.library[next(iter(self.checked))].note if count == 1 else ''
        self.hint.configure(text=' '.join(localized_note(note).split()) or
                            tr('Клик или пробел отмечает трек. Двойной клик или Enter открывает редактор.'))
        for button, active in ((self.browse, unlocked), (self.folders, unlocked and self.studio.folder_choices),
                               (self.run, unlocked and targets), (self.copy, unlocked and count),
                               (self.overwrite, unlocked and count), (self.online, unlocked)):
            button.state(['!disabled'] if active else ['disabled'])
        for menu in self.menus:
            menu.state(['!disabled'] if unlocked else ['disabled'])
        for key, button in self.presets.items():
            button.state(['!disabled'] if (count if key == 'Снять' else visible) else ['disabled'])
