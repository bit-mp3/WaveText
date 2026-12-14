from difflib import SequenceMatcher
from queue import Empty, Queue
from threading import Event, Thread
import tkinter as tk
from tkinter import ttk
import unicodedata

from i18n import ReportText, localized_note, tr


def _dialog(root, title, size, *, modal=True):
    window = tk.Toplevel(root)
    window.title(title)
    if modal:
        window.transient(root)
    window.minsize(*size)
    panel = ttk.Frame(window, padding=14, style='Panel.TFrame')
    panel.pack(fill='both', expand=True)
    return window, panel


def show_operation_notes(root, notes):
    window, panel = _dialog(root, tr('Замечания по файлам'), (565, 300), modal=False)
    frame = ttk.Frame(panel, style='Panel.TFrame')
    frame.pack(fill='both', expand=True)
    style = ttk.Style(frame)
    body = tk.Text(frame, width=55, height=10, wrap='word', padx=8, pady=7, relief='flat',
                   bg=style.lookup('Treeview', 'fieldbackground'), fg=style.lookup('Treeview', 'foreground'))
    def refresh(_=None):
        position = body.yview()[0]
        body.configure(state='normal')
        body.delete('1.0', 'end')
        body.insert('1.0', '\n\n'.join(map(localized_note, notes)))
        body.configure(state='disabled')
        body.yview_moveto(position)

    refresh()
    window.bind('<<LanguageChanged>>', refresh)
    scroll = ttk.Scrollbar(frame, orient='vertical', command=body.yview)
    body.configure(yscrollcommand=scroll.set)
    scroll.pack(side='right', fill='y')
    body.pack(side='left', fill='both', expand=True)
    close = ttk.Button(panel, text=tr('Закрыть'), command=window.destroy)
    close.pack(anchor='e', pady=(8, 0))
    window.bind('<Escape>', lambda _: window.destroy())
    close.focus_set()


def _work(window, job, receive, *, modal=True):
    stop = Event()
    events = Queue()
    root = window.master

    def close(_=None):
        stop.set()
        window.destroy()

    def perform():
        try:
            result = job(stop, lambda kind, value: events.put((kind, value)))
        except Exception as error:
            events.put(('error', str(error) or type(error).__name__))
        else:
            events.put(('done', result))

    def consume():
        if stop.is_set() or not window.winfo_exists():
            return
        last_progress = None
        while True:
            try:
                kind, value = events.get_nowait()
            except Empty:
                break
            if kind in ('done', 'error'):
                receive(kind, value)
                return
            if kind == 'progress':
                last_progress = value
            else:
                receive(kind, value)
        if last_progress is not None:
            receive('progress', last_progress)
        root.after(70, consume)

    window.bind('<Escape>', close)
    window.protocol('WM_DELETE_WINDOW', close)
    if modal:
        window.grab_set()
    Thread(target=perform, daemon=True).start()
    root.after(45, consume)
    return close


def show_report(root, title, column, task, open_track=None):
    window, panel = _dialog(root, title, (690, 415), modal=False)
    message = ReportText('Чтение файлов…')
    summary = tk.StringVar(window, value=message)
    ttk.Label(panel, textvariable=summary, style='Panel.TLabel', wraplength=650).pack(anchor='w', pady=(0, 9))
    frame = ttk.Frame(panel, style='Panel.TFrame')
    frame.pack(fill='both', expand=True)
    table = ttk.Treeview(frame, columns=('file', 'detail'), selectmode='browse', height=9)
    for key, name, width in (('#0', column, 135), ('file', tr('Файл'), 315), ('detail', tr('Подробности'), 160)):
        table.heading(key, text=name, anchor='w')
        table.column(key, width=width, minwidth=width // 2, stretch=key != '#0')
    scrollbar = ttk.Scrollbar(frame, orient='vertical', command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side='right', fill='y')
    table.pack(side='left', fill='both', expand=True)
    path = tk.StringVar(window)
    detail = tk.StringVar(window)
    ttk.Entry(panel, textvariable=path, state='readonly').pack(fill='x', pady=(9, 3))
    ttk.Label(panel, textvariable=detail, wraplength=640, style='PanelMuted.TLabel').pack(fill='x')
    footer = ttk.Frame(panel, style='Panel.TFrame')
    footer.pack(fill='x', pady=(8, 0))
    close_button = ttk.Button(footer, text=tr('Остановить'), command=lambda: close())
    close_button.pack(side='right')
    rows = []

    def select(_=None):
        selection = table.selection()
        row = rows[int(selection[0])] if selection else None
        path.set(str(row.path) if row else '')
        detail.set(localized_note(row.detail) if row else '')
        if open_track is not None:
            open_button.state(['!disabled'] if row and row.folder is not None else ['disabled'])
        return row

    def open_selected(_=None):
        row = select()
        if row and row.folder is not None and open_track(row.folder, row.path):
            close()

    if open_track is not None:
        open_button = ttk.Button(footer, text=tr('Открыть трек'), command=open_selected, state='disabled',
                                 style='Action.TButton')
        open_button.pack(side='right', padx=(0, 6))
        table.bind('<Return>', open_selected)
        table.bind('<Double-1>', lambda event: open_selected() if table.identify_row(event.y) else None)
    table.bind('<<TreeviewSelect>>', select)

    def refresh(_=None):
        summary.set(localized_note(message))
        for index, row in enumerate(rows):
            table.item(str(index), text=localized_note(row.label),
                       values=(row.path.name or str(row.path), localized_note(row.detail)))
        select()

    window.bind('<<LanguageChanged>>', refresh)

    def receive(kind, value):
        nonlocal message
        if kind == 'progress':
            message = value
            summary.set(localized_note(message))
            return
        close_button.configure(text=tr('Закрыть'))
        if kind == 'error':
            message = ReportText('Проверку не удалось завершить. {0}', value)
            summary.set(message)
            return
        message = value.summary
        rows.extend(value.rows)
        for index in range(len(rows)):
            table.insert('', 'end', iid=str(index))
        refresh()
        if rows:
            table.selection_set('0')
            table.focus('0')
            table.focus_set()

    close = _work(window, lambda stop, emit: task(stop, lambda text: emit('progress', text)), receive, modal=False)
    close_button.focus_set()


def _lyrics_panel(parent):
    frame = ttk.Frame(parent, style='Panel.TFrame')
    combo = ttk.Combobox(frame, state='readonly', width=27)
    combo.pack(fill='x', pady=(0, 6))
    style = ttk.Style(frame)
    bg = style.lookup('Treeview', 'fieldbackground')
    fg = style.lookup('Treeview', 'foreground')
    text = tk.Text(frame, width=30, height=15, state='disabled', bg=bg, fg=fg,
                   font=('Segoe UI', 11), wrap='word', padx=8, pady=6, relief='flat')
    text.tag_configure('difference', background=style.lookup('Treeview', 'background', ('selected',)))
    scroll = ttk.Scrollbar(frame, orient='vertical', command=text.yview)
    text.configure(yscrollcommand=scroll.set)
    scroll.pack(side='right', fill='y')
    text.pack(side='left', fill='both', expand=True)
    return frame, combo, text


def show_lyric_versions(root, current, lookup, use):
    window, panel = _dialog(root, tr('Версии текста'), (760, 500))
    status = tk.StringVar(window, value=tr('Поиск по источникам…'))
    ttk.Label(panel, textvariable=status, style='PanelMuted.TLabel', wraplength=710).pack(fill='x', pady=(0, 8))
    comparison = ttk.Frame(panel, style='Panel.TFrame')
    comparison.pack(fill='both', expand=True)
    comparison.columnconfigure((0, 1), weight=1, uniform='compare')
    comparison.rowconfigure(0, weight=1)
    left, first, text_a = _lyrics_panel(comparison)
    right, second, text_b = _lyrics_panel(comparison)
    left.grid(row=0, column=0, sticky='nsew', padx=(0, 5))
    right.grid(row=0, column=1, sticky='nsew', padx=(5, 0))
    footer = ttk.Frame(panel, style='Panel.TFrame')
    footer.pack(fill='x', pady=(9, 0))
    close_button = ttk.Button(footer, text=tr('Закрыть'), command=lambda: close())
    close_button.pack(side='left')
    use_button = ttk.Button(footer, text=tr('Вставить текст справа'), style='Action.TButton', state='disabled',
                            command=lambda: use_selected())
    use_button.pack(side='right')
    variants = [(current, [tr('Редактор')])] if current.strip() else []
    online_start = len(variants)
    known = {}

    def render(_=None):
        choices = first.current(), second.current()
        lines = [variants[index][0].splitlines() if index >= 0 else [] for index in choices]
        for control, content in zip((text_a, text_b), lines):
            control.configure(state='normal')
            control.delete('1.0', 'end')
            control.insert('1.0', '\n'.join(content))
            control.configure(state='disabled')
        if min(choices) >= 0 and max(map(len, lines)) <= 1500:
            for operation, first_start, first_end, second_start, second_end in SequenceMatcher(None, *lines).get_opcodes():
                if operation != 'equal':
                    text_a.tag_add('difference', f'{first_start + 1}.0', f'{first_end + 1}.0')
                    text_b.tag_add('difference', f'{second_start + 1}.0', f'{second_end + 1}.0')
        use_button.state(['!disabled'] if choices[1] >= online_start else ['disabled'])

    def refresh():
        a, b = first.current(), second.current()
        captions = [tr('{0}. {1}  ·  {2} строк', index + 1, ", ".join(sources), len(text.splitlines()))
                    for index, (text, sources) in enumerate(variants)]
        for widget in first, second:
            widget.configure(values=captions)
        if variants:
            first.current(max(0, a))
            second.current(max(0, b))
        render()

    def receive(kind, value):
        if kind == 'match':
            key = unicodedata.normalize('NFKC', value.text).casefold()
            key = '\n'.join(' '.join(line.split()) for line in key.splitlines() if line.strip())
            existing = known.get(key)
            if existing is None:
                known[key] = len(variants)
                variants.append((value.text, [value.source]))
            elif value.source not in variants[existing][1]:
                variants[existing][1].append(value.source)
            refresh()
            if existing is None and (len(known) == 1 or
                                     (not online_start and len(known) == 2 and second.current() == 0)):
                second.current(len(variants) - 1)
                render()
            status.set(tr('Поиск продолжается. Найдено версий: {0}.', len(known)))
        elif kind == 'done':
            status.set(tr('Найдено версий онлайн: {0}.', len(known)) if known else tr('Подходящего текста в источниках нет.'))
        elif kind == 'error':
            status.set(tr('Поиск завершился с ошибкой. {0}', value))

    def use_selected():
        index = second.current()
        if index >= online_start:
            text, sources = variants[index]
            close()
            use(text, ', '.join(sources))

    def search(stop, emit):
        for match in lookup(stop.is_set):
            if stop.is_set():
                return
            emit('match', match)

    first.bind('<<ComboboxSelected>>', render)
    second.bind('<<ComboboxSelected>>', render)
    refresh()
    close = _work(window, search, receive)
    first.focus_set()
