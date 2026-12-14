"""WaveText native ttk theme. Keep real buttons, comboboxes and tab traversal."""
from math import hypot
from struct import pack
import tkinter as tk
from tkinter import ttk
import zlib


BG = '#10151e'
PANEL = '#1b2330'
EDITOR = '#141b26'
EDGE = '#303d50'
INK = '#f3f6fb'
MUTED = '#b7c3d6'
ACCENT = '#78e4d0'
WAVE = '#8fa9d9'
GRID = '#29364a'
TYPE = 'Segoe UI'
MONO = 'Consolas'


def lyric_inset(text, width, measure):
    """Balance two visual lines without changing the text or its word offsets."""
    if not width < measure(text) < width * 2:
        return 0
    middle = len(text) // 2
    breaks = (text.rfind(' ', 0, middle + 1), text.find(' ', middle))
    widest = min((max(measure(text[:i]), measure(text[i + 1:])) for i in breaks if i > 0),
                 default=width)
    return max(0, (width - widest) // 2 - 2)


def _chunk(tag, data):
    return pack('!I', len(data)) + tag + data + pack('!I', zlib.crc32(tag + data))


def _tile(root, radius, fill, ring=None):
    """Tiny stretchable UI surface with alpha edges for any parent background."""
    # Tk tiles the centre for every paint. A single-pixel centre would trigger
    # hundreds of thousands of native draw calls on a large library pane.
    core = 192 if radius >= 17 else 48
    side = 2 * radius + core
    rgb = bytes.fromhex(fill[1:])
    border = bytes.fromhex(ring[1:]) if ring else None
    rows = bytearray()
    for y in range(2 * radius + 1):
        row = bytearray()
        row.append(0)
        for x in range(2 * radius + 1):
            dx = max(0, abs(x - radius) - .5)
            dy = max(0, abs(y - radius) - .5)
            depth = radius - hypot(dx, dy)
            alpha = round(255 * min(1, max(0, depth + .5)))
            pixel = (border if border and depth < 2 else rgb) + bytes([alpha])
            row.extend(pixel * (core if x == radius else 1))
        rows.extend(row * (core if y == radius else 1))
    header = pack('!2I5B', side, side, 8, 6, 0, 0, 0)
    png = (b'\x89PNG\r\n\x1a\n' + _chunk(b'IHDR', header)
           + _chunk(b'IDAT', zlib.compress(bytes(rows))) + _chunk(b'IEND', b''))
    return tk.PhotoImage(master=root, data=png, format='png')


# The keys also name the corresponding native window icon sets.
PALETTES = {
    'mint': ('Мята', ACCENT),
    'sky': ('Небо', '#86caff'),
    'iris': ('Сирень', '#c4a8ff'),
    'rose': ('Роза', '#ff9ebc'),
    'peach': ('Персик', '#ffb37e'),
}


def mix(base, accent, weight):
    rgb = zip(bytes.fromhex(base[1:]), bytes.fromhex(accent[1:]))
    return '#' + bytes(round(a + (b - a) * weight) for a, b in rgb).hex()


def bind_select_all(tree, callback):
    # Tk on Windows may return an unknown keysym for Ctrl+Ф. VK_A is stable.
    tree.bind('<Control-a>', callback)
    tree.bind('<Control-A>', callback)
    if tree.tk.call('tk', 'windowingsystem') == 'win32':
        tree.bind('<Control-KeyPress>', lambda event: callback(event) if event.keycode == 65 else None)


def apply_style(root, palette='mint'):
    style = ttk.Style(root)
    theme = 'wavetext-' + palette
    if not hasattr(root, '_wave_images'):
        root._wave_images = {}
    if theme in root._wave_images:
        style.theme_use(theme)
        return root._wave_images[theme]
    style.theme_create(theme, parent='clam')
    style.theme_use(theme)
    images = root._wave_images[theme] = {}
    accent = PALETTES[palette][1]
    selected = mix(EDITOR, accent, .24)
    tint = mix(PANEL, accent, .17)
    hover = mix(PANEL, accent, .26)
    pressed = mix(PANEL, accent, .12)

    def surface(name, radius, fill, *states):
        def image(color, outline=None):
            key = radius, color, outline
            if key not in images:
                images[key] = _tile(root, *key)
            return images[key]

        variants = [(*state.split(), image(*colors)) for state, *colors in states]
        style.element_create(name, 'image', image(fill), *variants, border=radius, padding=0,
                             width=2 * radius + 1, height=2 * radius + 1, sticky='nsew')

    def item(name, *children, **kwargs):
        if children:
            kwargs['children'] = list(children)
        return name, dict(sticky='nsew', **kwargs)

    style.configure('.', background=BG, foreground=INK, font=(TYPE, 10), borderwidth=0,
                    bordercolor=EDGE, lightcolor=EDGE, darkcolor=EDGE, focuscolor=accent,
                    selectbackground=selected, selectforeground=INK)
    style.map('.', background=[('disabled', PANEL)], foreground=[('disabled', '#a5b1c5')])
    style.configure('Muted.TLabel', foreground=MUTED)
    for kind in ('Panel', 'Shelf'):
        style.configure(kind + '.TFrame', background=PANEL)
        style.configure(kind + '.TLabel', background=PANEL, foreground=INK)
        style.configure(kind + 'Muted.TLabel', background=PANEL, foreground=MUTED)
    style.configure('Hint.TLabel', background=EDITOR, foreground=MUTED)
    surface('WaveSurface', 17, PANEL)
    style.layout('Surface.TFrame', [item('WaveSurface', item('Frame.padding'))])
    style.configure('Surface.TFrame', background=BG)

    def button(name, fill, hover, down, color, focus, font, radius, padding):
        key = 'Wave' + name.split('.')[0]
        surface(key, radius, fill, ('disabled', '#283344'), ('pressed', down),
                ('focus active', hover, focus), ('focus', fill, focus), ('active', hover))
        style.layout(name, [item(key, item('Button.padding', item('Button.label')))])
        base = BG if name in ('Nav.TButton', 'Current.TButton') else PANEL
        style.configure(name, foreground=color, background=base, anchor='center', padding=padding, width=0, font=font)
        style.map(name, background=[('', base)], foreground=[('disabled', '#99a8bd')])

    normal = TYPE, 10
    bold = TYPE, 10, 'bold'
    button('TButton', EDGE, '#40516a', '#263344', INK, accent, normal, 9, (12, 7))
    button('Action.TButton', accent, mix(accent, INK, .28), mix(accent, BG, .15), BG, INK, bold, 12, (15, 8))
    button('Folder.TButton', tint, hover, pressed, accent, accent, bold, 10, (12, 7))
    button('Nav.TButton', BG, '#202c3b', '#243243', MUTED, accent, bold, 12, (14, 8))
    style.configure('Brand.TLabel', background=BG, foreground=INK, font=(TYPE, 18, 'bold'))
    style.configure('Top.TButton', background=BG)
    style.map('Top.TButton', background=[('', BG)])
    button('Current.TButton', tint, hover, pressed, accent, accent, bold, 12, (14, 8))
    button('Danger.TButton', '#3b303b', '#523344', '#432331', '#ffb9bc', '#ffb9bc', normal, 9, (12, 7))

    surface('WaveTab', 10, PANEL, ('selected focus', GRID, accent), ('selected', GRID),
            ('focus', PANEL, accent), ('active', '#253243'))
    style.layout('TNotebook', [item('Notebook.padding')])
    style.layout('TNotebook.Tab', [item('WaveTab', item('Notebook.padding', item('Notebook.label')))])
    style.configure('TNotebook', background=PANEL, borderwidth=0, padding=0, tabmargins=0)
    style.configure('TNotebook.Tab', font=(TYPE, 11, 'bold'), padding=(14, 7), expand=0,
                    foreground=MUTED, background=PANEL)
    style.map('TNotebook.Tab', padding=[('', (14, 6))], background=[('', PANEL)],
              expand=[('selected', (0, 0, 0, 0))],
              foreground=[('selected', accent), ('active', INK)])
    for control in ('TRadiobutton', 'TCheckbutton'):
        style.configure(control, background=PANEL, foreground=INK, focuscolor=accent,
                        padding=(0, 3), indicatormargin=(1, 1, 6, 1))
        style.map(control, background=[('disabled', PANEL), ('active', PANEL)],
                  foreground=[('disabled', MUTED), ('active', accent)],
                  indicatorbackground=[('disabled', EDGE), ('selected', accent), ('!selected', EDITOR)])
    surface('WaveField', 8, EDITOR, ('focus', EDITOR, accent), ('active', EDITOR, EDGE))
    for name in ('Entry', 'Combobox'):
        inner = item(name + '.padding', item(name + '.textarea'))
        arrow = [item('Combobox.downarrow', side='right')] if name == 'Combobox' else []
        style.layout('T' + name, [item('WaveField', *arrow, inner)])
        style.configure('T' + name, background=PANEL, foreground=INK, fieldbackground=EDITOR,
                        insertcolor=INK, arrowsize=13, arrowcolor=MUTED, padding=(9, 6))
        style.map('T' + name, background=[('', PANEL)],
                  fieldbackground=[('readonly', EDITOR)], foreground=[('disabled', MUTED)],
                  selectbackground=[('readonly', EDITOR)], selectforeground=[('readonly', INK)])
    for prop, color in [('background', EDITOR), ('foreground', INK),
                        ('selectBackground', selected), ('selectForeground', INK)]:
        root.option_add('*TCombobox*Listbox.' + prop, color)

    style.configure('Treeview', background=EDITOR, fieldbackground=EDITOR, foreground=INK,
                    borderwidth=0, bordercolor=EDITOR, lightcolor=EDITOR, darkcolor=EDITOR,
                    rowheight=32, font=normal)
    style.map('Treeview', background=[('selected', selected)], bordercolor=[('focus', accent)])
    style.configure('Treeview.Heading', background=GRID, foreground=MUTED, relief='flat',
                    borderwidth=0, bordercolor=GRID, lightcolor=GRID, darkcolor=GRID, padding=(6, 5))
    style.map('Treeview.Heading', background=[('active', EDGE)])
    style.configure('Vertical.TScrollbar', troughcolor=EDITOR, background='#41516a',
                    bordercolor=EDITOR, arrowcolor=MUTED, arrowsize=12, gripcount=0)
    style.map('Vertical.TScrollbar', background=[('active', '#607692')])
    style.configure('Horizontal.TProgressbar', background=accent, troughcolor=GRID,
                    bordercolor=GRID, lightcolor=accent, darkcolor=accent)
    return images
