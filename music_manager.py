from pathlib import Path
import tkinter as tk
from tkinter import filedialog, simpledialog, ttk

from i18n import tr
from library_actions import music_directory
from wave_style import bind_select_all


class MusicManager(ttk.Frame):
    def __init__(self, parent, studio):
        super().__init__(parent, padding=16, style='Surface.TFrame')
        self.studio = studio
        self.folder = None
        self.roots = []
        self.directories = {}
        self.tracks = {}
        self.path_text = tk.StringVar(self)
        self.summary = tk.StringVar(self, value=tr('Выберите папку с музыкой.'))

        navigation = ttk.Frame(self, style='Panel.TFrame')
        navigation.pack(fill='x', pady=(0, 9))
        self.up = ttk.Button(navigation, text=tr('Вверх'), command=self.go_up)
        self.up.pack(side='left')
        self.address = ttk.Entry(navigation, textvariable=self.path_text, state='readonly')
        self.address.pack(side='left', fill='x', expand=True, padx=7)
        self.choose = ttk.Button(navigation, text=tr('Открыть папку'), style='Folder.TButton', command=self.choose_folder)
        self.choose.pack(side='left')

        folder_bar = ttk.Frame(self, style='Panel.TFrame')
        folder_bar.pack(fill='x', pady=(0, 9))
        ttk.Label(folder_bar, text=tr('Сохранённые папки'), style='PanelMuted.TLabel').pack(side='left')
        self.saved = ttk.Combobox(folder_bar, state='readonly', width=27)
        self.saved.pack(side='left', padx=7)
        self.saved.bind('<<ComboboxSelected>>', self.open_saved)
        self.new = ttk.Button(folder_bar, text=tr('Новая папка'), command=self.create_folder)
        self.new.pack(side='right')
        self.refresh = ttk.Button(folder_bar, text=tr('Обновить'), command=self.reload)
        self.refresh.pack(side='right', padx=(0, 6))

        table = ttk.Frame(self, style='Panel.TFrame')
        table.pack(fill='both', expand=True)
        self.tree = ttk.Treeview(table, columns=('kind', 'lyrics'), selectmode='extended', height=10)
        self.tree.heading('#0', text=tr('Имя'), anchor='w')
        self.tree.heading('kind', text=tr('Тип'), anchor='w')
        self.tree.heading('lyrics', text=tr('Текст рядом'), anchor='w')
        self.tree.column('#0', width=450, minwidth=205)
        self.tree.column('kind', width=115, minwidth=80, stretch=False)
        self.tree.column('lyrics', width=140, minwidth=105, stretch=False)
        scroll = ttk.Scrollbar(table, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.tree.pack(side='left', fill='both', expand=True)
        self.tree.bind('<<TreeviewSelect>>', lambda _: self.update_actions())
        self.tree.bind('<Double-1>', self.double_click)
        self.tree.bind('<Return>', lambda _: self.open_item(self.tree.focus()))
        self.tree.bind('<BackSpace>', lambda _: self.go_up())
        self.tree.bind('<F5>', lambda _: self.reload())
        self.tree.bind('<Delete>', lambda _: self.recycle_tracks())
        bind_select_all(self.tree, self.select_all)

        actions = ttk.Frame(self, style='Panel.TFrame')
        actions.pack(fill='x', pady=(10, 0))
        self.select_button = ttk.Button(actions, text=tr('Выделить все'), command=self.select_all)
        self.select_button.pack(side='left')
        self.clear = ttk.Button(actions, text=tr('Снять выделение'), command=self.clear_selection)
        self.clear.pack(side='left', padx=6)
        self.copy = ttk.Button(actions, text=tr('Копировать на карту'), style='Action.TButton', command=self.copy_tracks)
        self.copy.pack(side='right')
        self.move = ttk.Button(actions, text=tr('Переместить…'), command=self.move_tracks)
        self.move.pack(side='right', padx=6)
        self.recycle = ttk.Button(actions, text=tr('В корзину…'), style='Danger.TButton', command=self.recycle_tracks)
        self.recycle.pack(side='right')
        ttk.Label(self, textvariable=self.summary, style='PanelMuted.TLabel').pack(anchor='w', pady=(7, 0))
        self.update_actions()

    def update_roots(self, roots):
        self.roots = list(roots)
        labels = [root.name or str(root) for root in self.roots]
        self.saved.configure(values=[label if labels.count(label) == 1 else str(root)
                                     for label, root in zip(labels, self.roots)])
        if self.folder in self.roots:
            self.saved.current(self.roots.index(self.folder))
        else:
            self.saved.set('')

    def selected(self):
        return [self.tracks[item] for item in self.tree.selection() if item in self.tracks]

    def update_actions(self):
        unlocked = not self.studio.busy
        selected = len(self.selected())
        for button, enabled in ((self.up, self.folder is not None and self.folder != self.folder.parent),
                                (self.choose, True), (self.saved, bool(self.roots)), (self.new, self.folder is not None),
                                (self.refresh, self.folder is not None), (self.select_button, bool(self.tracks)),
                                (self.clear, bool(self.tree.selection())), (self.copy, unlocked and bool(self.tracks)),
                                (self.move, unlocked and selected), (self.recycle, unlocked and selected)):
            button.state(['!disabled'] if enabled else ['disabled'])
        self.copy.configure(text=tr('Копировать на карту') if selected else tr('Все песни на карту'))
        if self.folder is not None:
            self.summary.set(tr('Песен: {0}   Выбрано: {1}   Папок: {2}', len(self.tracks), selected, len(self.directories)))

    def select_all(self, _=None):
        if self.tracks:
            self.tree.selection_set(*self.tracks)
            self.update_actions()
        return 'break'

    def clear_selection(self):
        self.tree.selection_remove(*self.tree.selection())
        self.update_actions()

    def show_folder(self, folder):
        try:
            folder = folder.resolve(strict=True)
            directories, tracks = music_directory(folder)
        except OSError as error:
            self.studio.status.set(tr('Не удалось открыть папку. {0}', error))
            return
        self.folder = folder
        self.path_text.set(str(folder))
        self.update_roots(self.roots)
        self.tree.delete(*self.tree.get_children())
        self.directories = {str(path): path for path in directories}
        self.tracks = {str(item.song.audio): item for item in tracks}
        for iid, path in self.directories.items():
            self.tree.insert('', 'end', iid=iid, text=path.name, values=(tr('Папка'), ''))
        for iid, item in self.tracks.items():
            song = item.song
            companions = ', '.join(ext for ext, path in (('LRC', song.lrc), ('TXT', song.transcript)) if path)
            self.tree.insert('', 'end', iid=iid, text=song.audio.name,
                             values=(song.audio.suffix[1:].upper(), companions or tr('Без текста')))
        self.update_actions()

    def refresh_language(self):
        if self.folder is None:
            self.summary.set(tr('Выберите папку с музыкой.'))
        for iid in self.directories:
            self.tree.set(iid, 'kind', tr('Папка'))
        for iid, item in self.tracks.items():
            if not (item.song.lrc or item.song.transcript):
                self.tree.set(iid, 'lyrics', tr('Без текста'))
        self.update_actions()

    def reload(self):
        if self.folder is not None:
            self.show_folder(self.folder)

    def go_up(self):
        if self.folder is not None and self.folder != self.folder.parent:
            before = self.folder
            self.show_folder(self.folder.parent)
            if str(before) in self.directories:
                self.tree.focus(str(before))
                self.tree.see(str(before))

    def open_saved(self, _=None):
        index = self.saved.current()
        if 0 <= index < len(self.roots):
            self.show_folder(self.roots[index])

    def choose_folder(self):
        chosen = filedialog.askdirectory(parent=self, title=tr('Выберите папку с музыкой'), initialdir=self.folder,
                                         mustexist=True)
        if chosen:
            self.show_folder(Path(chosen))

    def double_click(self, event):
        self.open_item(self.tree.identify_row(event.y))

    def open_item(self, item):
        if item in self.directories:
            self.show_folder(self.directories[item])
        elif item in self.tracks:
            self.studio.open_managed_track(self.tracks[item].song.audio)

    def create_folder(self):
        if self.folder is None:
            return
        name = simpledialog.askstring(tr('Новая папка'), tr('Имя папки'), parent=self)
        if not name:
            return
        name = name.strip()
        if not name or name in ('.', '..') or name.endswith('.') or any(char in name for char in '\\/:*?"<>|\0'):
            self.studio.status.set(tr('Укажите обычное имя новой папки.'))
            return
        try:
            (self.folder / name).mkdir()
        except OSError as error:
            self.studio.status.set(tr('Не удалось создать папку. {0}', error))
        else:
            self.reload()
            self.studio.status.set(tr('Создана папка «{0}».', name))

    def copy_tracks(self):
        if self.folder and self.tracks:
            items = self.selected() or list(self.tracks.values())
            self.studio.review_card_copy(self.folder, [item.song for item in items])

    def move_tracks(self):
        self.studio.change_music(self.folder, self.selected(), recycle=False)

    def recycle_tracks(self):
        self.studio.change_music(self.folder, self.selected(), recycle=True)
