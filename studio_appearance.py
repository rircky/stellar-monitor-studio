"""Paletas e preferências da interface do Studio."""
import json
from pathlib import Path
from tkinter import ttk

from app_paths import ROOT
from theme import atomic_save

PALETTES = {
    'Escuro': {
        'window': '#121821', 'panel': '#1b2430', 'sidebar': '#151f2b', 'field': '#243342',
        'border': '#36475a', 'text': '#f1f6fb', 'muted': '#a4b5c6', 'accent': '#7ce0c4',
        'accent_ink': '#122b25', 'hover': '#2d4351', 'selected': '#285047', 'canvas': '#182631',
        'grid': '#3b5664', 'stroke': '#71dfc5',
    },
    'Claro': {
        'window': '#eef3f5', 'panel': '#ffffff', 'sidebar': '#e2ebef', 'field': '#f3f7f8',
        'border': '#b8cbd2', 'text': '#172f3c', 'muted': '#4e6673', 'accent': '#16735e',
        'accent_ink': '#ffffff', 'hover': '#d7e8e8', 'selected': '#c6e7de', 'canvas': '#dce7eb',
        'grid': '#a1b9c2', 'stroke': '#16735e',
    },
}
CONFIG = ROOT / 'aparencia.json'


def load_choice():
    try:
        choice = json.loads(CONFIG.read_text(encoding='utf-8')).get('tema')
        return choice if choice in PALETTES else 'Escuro'
    except (OSError, ValueError, AttributeError, TypeError):
        return 'Escuro'


def save_choice(choice):
    atomic_save(CONFIG, json.dumps({'tema': choice}, ensure_ascii=False).encode())


def apply(root, choice):
    p = PALETTES[choice]
    style = ttk.Style(root)
    style.theme_use('clam')
    root.configure(background=p['window'])
    style.configure('.', font=('Sans', 10), background=p['panel'], foreground=p['text'],
                    fieldbackground=p['field'], bordercolor=p['border'],
                    lightcolor=p['field'], darkcolor=p['field'], focuscolor=p['accent'],
                    selectbackground=p['selected'], selectforeground=p['text'])
    style.configure('Work.TFrame', background=p['window'])
    style.configure('Sidebar.TFrame', background=p['sidebar'])
    style.configure('Brand.TLabel', background=p['sidebar'], foreground=p['text'], font=('Sans', 13, 'bold'))
    style.configure('SidebarMuted.TLabel', background=p['sidebar'], foreground=p['muted'])
    style.configure('PageTitle.TLabel', background=p['window'], font=('Sans', 18, 'bold'))
    style.configure('Section.TLabel', font=('Sans', 11, 'bold'))
    style.configure('Muted.TLabel', foreground=p['muted'])
    style.configure('Status.TLabel', background=p['sidebar'], foreground=p['muted'], padding=(12, 7))
    style.configure('TButton', padding=(9, 6), background=p['field'], foreground=p['text'])
    style.map('TButton', background=[('active', p['hover'])], foreground=[('disabled', p['muted'])])
    style.configure('Accent.TButton', background=p['accent'], foreground=p['accent_ink'], font=('Sans', 10, 'bold'))
    style.map('Accent.TButton', background=[('active', p['selected'])], foreground=[('active', p['text'])])
    style.configure('Nav.TButton', anchor='w', padding=(12, 10), background=p['sidebar'], borderwidth=0)
    style.map('Nav.TButton', background=[('active', p['hover'])])
    style.configure('Here.TButton', anchor='w', padding=(12, 10), background=p['selected'],
                    foreground=p['text'], borderwidth=0, font=('Sans', 10, 'bold'))
    style.map('Here.TButton', background=[('active', p['selected'])])
    style.configure('TMenubutton', padding=(9, 6), background=p['field'],
                    foreground=p['text'], arrowcolor=p['text'])
    style.map('TMenubutton', background=[('pressed', p['selected']), ('active', p['hover'])],
              foreground=[('disabled', p['muted']), ('!disabled', p['text'])],
              arrowcolor=[('disabled', p['muted']), ('!disabled', p['text'])])
    style.configure('LayerTool.TButton', padding=(2, 4), font=('DejaVu Sans', 11))
    style.map('LayerTool.TButton', background=[('selected', p['selected']), ('active', p['hover'])],
              foreground=[('selected', p['text']), ('disabled', p['muted'])])
    toggles = [('pressed', p['selected']), ('active', p['hover'])]
    for kind in ('TCheckbutton', 'TRadiobutton'):
        style.map(kind, background=toggles,
                  foreground=[('disabled', p['muted']), ('!disabled', p['text'])],
                  indicatorbackground=[('selected', p['accent']), ('!selected', p['field'])],
                  indicatorforeground=[('selected', p['accent_ink']), ('!selected', p['text'])])
    style.configure('TEntry', insertcolor=p['text'])
    style.configure('TCombobox', foreground=p['text'], arrowcolor=p['text'])
    style.map('TCombobox', background=toggles + [('readonly', p['field'])],
              fieldbackground=toggles + [('readonly', p['field'])],
              foreground=[('disabled', p['muted']), ('!disabled', p['text'])],
              arrowcolor=[('disabled', p['muted']), ('!disabled', p['text'])],
              selectbackground=[('!disabled', p['selected'])],
              selectforeground=[('!disabled', p['text'])])
    for name, key in (('background', 'field'), ('foreground', 'text'),
                      ('selectBackground', 'selected'), ('selectForeground', 'text')):
        root.option_add(f'*TCombobox*Listbox.{name}', p[key])
    style.configure('TNotebook', padding=0)
    style.configure('TNotebook.Tab', padding=(12, 8), background=p['field'], foreground=p['muted'])
    style.map('TNotebook.Tab', background=[('selected', p['panel']), ('active', p['hover'])],
              foreground=[('selected', p['text']), ('active', p['text'])])
    style.configure('Treeview', background=p['panel'], fieldbackground=p['panel'],
                    foreground=p['text'], rowheight=26)
    style.configure('Treeview.Heading', background=p['field'], foreground=p['text'], padding=(5, 5))
    style.map('Treeview', background=[('selected', p['selected'])], foreground=[('selected', p['text'])])
    style.configure('Vertical.TScrollbar', background=p['field'], troughcolor=p['panel'], arrowcolor=p['muted'])
    style.configure('Horizontal.TScrollbar', background=p['field'], troughcolor=p['panel'], arrowcolor=p['muted'])
    return p
