"""Bibliotecas do editor com visualização dos arquivos selecionados."""
from pathlib import Path
from shutil import copyfile
from time import monotonic
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageDraw, ImageTk
from font_library import EMBEDDED, available_fonts, get_font, import_font
from theme_library import ALL, FACTORY, IMPORTED, PERSONAL, ThemeLibrary
from visor_player import ANIMATION_SUFFIXES, Animation, ROOT, library


class LibraryPage:
    def __init__(self, studio, parent):
        self.studio = studio
        self.parent = parent
        self.groups = ('Temas', 'Animações', 'Fontes')
        self.tab = ttk.Notebook(parent)
        self.tab.pack(fill='both', expand=True)
        self.trees = {}
        self.previews = {}
        self.animation = None
        self.animation_job = None
        self.active = False
        self.catalog = ThemeLibrary(ROOT)
        self.entries = {}
        self.thumbnails = {}
        self.query = tk.StringVar()
        self.origin = tk.StringVar(value=ALL)
        self.category = tk.StringVar(value=ALL)
        self.metric = tk.StringVar(value=ALL)
        self.preview_mode = tk.StringVar(value='Original')
        for group in self.groups:
            page = ttk.Frame(self.tab, padding=14)
            self.tab.add(page, text=group)
            columns = ttk.Panedwindow(page, orient='horizontal')
            columns.pack(fill='both', expand=True)
            files = ttk.Frame(columns, padding=(0, 0, 10, 0))
            preview = ttk.Frame(columns, padding=10)
            columns.add(files, weight=2)
            columns.add(preview, weight=3)
            toolbar = ttk.Frame(files)
            toolbar.pack(fill='x', pady=(0, 8))
            ttk.Button(toolbar, text='Importar…', command=lambda kind=group: self.import_files(kind)).pack(side='left')
            if group == 'Temas':
                ttk.Button(toolbar, text='Abrir no editor', style='Accent.TButton',
                           command=self.open_theme).pack(side='left', padx=6)
                self.build_theme_catalog(files, preview)
                continue
            if group == 'Animações':
                ttk.Button(toolbar, text='Editar programação', style='Accent.TButton',
                           command=lambda: studio.show_page('Visor')).pack(side='left', padx=6)
            tree = ttk.Treeview(files, columns=('arquivo',), show='headings', selectmode='browse')
            tree.heading('arquivo', text='Arquivo')
            tree.column('arquivo', minwidth=145, width=265)
            scroll = ttk.Scrollbar(files, command=tree.yview)
            tree.configure(yscrollcommand=scroll.set)
            scroll.pack(side='right', fill='y')
            tree.pack(side='left', fill='both', expand=True)
            tree.bind('<<TreeviewSelect>>', lambda _event, kind=group: self.preview(kind))
            self.trees[group] = tree
            image = ttk.Label(preview, anchor='center', text='Selecione um arquivo')
            image.pack(fill='both', expand=True)
            self.previews[group] = image
        self.tab.bind('<<NotebookTabChanged>>', lambda _: self.preview(self.groups[self.tab.index('current')]))
        self.refresh()

    def build_theme_catalog(self, files, preview):
        filters = ttk.Frame(files)
        filters.pack(fill='x', pady=(0, 8))
        filters.columnconfigure(1, weight=1)
        ttk.Label(filters, text='Buscar por nome').grid(row=0, column=0, sticky='w', padx=(0, 8), pady=2)
        ttk.Entry(filters, textvariable=self.query).grid(row=0, column=1, sticky='ew', pady=2)
        self.filters = []
        for row, (label, value) in enumerate((('Origem', self.origin), ('Categoria', self.category),
                                             ('Informação', self.metric)), start=1):
            ttk.Label(filters, text=label).grid(row=row, column=0, sticky='w', padx=(0, 8), pady=2)
            combo = ttk.Combobox(filters, textvariable=value, state='readonly', width=20)
            combo.grid(row=row, column=1, sticky='ew', pady=2)
            self.filters.append(combo)
        for value in (self.query, self.origin, self.category, self.metric):
            value.trace_add('write', lambda *_: self.filter_themes())
        pane = ttk.Frame(files)
        pane.pack(fill='both', expand=True)
        ttk.Style(files).configure('Themes.Treeview', rowheight=52)
        tree = ttk.Treeview(pane, columns=('categoria',), show='tree headings', selectmode='browse',
                            style='Themes.Treeview')
        tree.heading('#0', text='Tema')
        tree.heading('categoria', text='Categoria')
        tree.column('#0', width=185, minwidth=120)
        tree.column('categoria', width=122, minwidth=85)
        scroll = ttk.Scrollbar(pane, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        tree.pack(side='left', fill='both', expand=True)
        tree.bind('<<TreeviewSelect>>', lambda _: self.preview('Temas'))
        tree.bind('<Double-Button-1>', lambda _: self.open_theme())
        self.trees['Temas'] = tree
        self.theme_title = ttk.Label(preview, style='Section.TLabel', wraplength=350)
        self.theme_title.pack(anchor='w')
        self.theme_details = ttk.Label(preview, style='Muted.TLabel', wraplength=350)
        self.theme_details.pack(anchor='w', pady=(3, 8))
        actions = ttk.Frame(preview)
        actions.pack(side='bottom', fill='x', pady=(8, 0))
        self.theme_actions = []
        for row, col, label, action in (
            (0, 0, 'Usar no visor', self.use_theme), (0, 1, 'Duplicar', self.copy_theme),
            (0, 2, 'Exportar', self.export_theme), (1, 0, 'Renomear', self.rename_theme),
            (1, 1, 'Excluir', self.delete_theme),
        ):
            button = ttk.Button(actions, text=label, command=action)
            button.grid(row=row, column=col, padx=(0, 5), pady=(0, 4), sticky='w')
            self.theme_actions.append(button)
        mode = ttk.Combobox(preview, textvariable=self.preview_mode, values=('Original', 'RGB565'),
                            state='readonly', width=11)
        mode.pack(side='top', anchor='w', pady=(0, 3))
        mode.bind('<<ComboboxSelected>>', lambda _: self.preview('Temas'))
        self.previews['Temas'] = ttk.Label(preview, anchor='center', text='Selecione um tema')
        self.previews['Temas'].pack(fill='both', expand=True)

    def filter_themes(self):
        tree = self.trees['Temas']
        selected = self.name('Temas')
        tree.delete(*tree.get_children())
        for entry in self.catalog.filter(self.entries.values(), self.query.get(), self.origin.get(),
                                         self.category.get(), self.metric.get()):
            if entry.key not in self.thumbnails:
                try:
                    image = self.catalog.image(entry)
                    self.thumbnails[entry.key] = ImageTk.PhotoImage(
                        image.resize((42, 42), Image.Resampling.LANCZOS), master=tree)
                except (OSError, ValueError, TypeError, KeyError, AttributeError):
                    self.thumbnails[entry.key] = ''
            tree.insert('', 'end', entry.key, text=entry.name, image=self.thumbnails[entry.key],
                        values=(entry.category or entry.origin,))
        if selected and tree.exists(selected):
            tree.selection_set(selected)
        if self.tab.index('current') == 0:
            self.preview('Temas')

    def refresh(self):
        collections = {
            'Animações': library(ROOT, 'animes', ANIMATION_SUFFIXES),
            'Fontes': available_fonts(self.studio.theme.get(EMBEDDED)),
        }
        self.entries = {entry.key: entry for entry in self.catalog.entries()}
        self.thumbnails = {}
        for combo, variable, values in zip(self.filters, (self.origin, self.category, self.metric), (
            (FACTORY, PERSONAL, IMPORTED),
            sorted({entry.category for entry in self.entries.values() if entry.category}),
            sorted({metric for entry in self.entries.values() for metric in entry.metrics}),
        )):
            combo.configure(values=(ALL, *values))
            if variable.get() not in (ALL, *values):
                variable.set(ALL)
        self.filter_themes()
        for group, items in collections.items():
            tree = self.trees[group]
            before = tree.selection()
            tree.delete(*tree.get_children())
            for name in items:
                tree.insert('', 'end', name, values=(name,))
            if before and tree.exists(before[0]):
                tree.selection_set(before[0])

    def show(self):
        self.active = True
        self.refresh()
        self.preview(self.groups[self.tab.index('current')])

    def stop_animation(self):
        if self.animation_job is not None:
            self.parent.after_cancel(self.animation_job)
            self.animation_job = None
        if self.animation is not None:
            self.animation.close()
            self.animation = None

    def hide(self):
        self.active = False
        self.stop_animation()

    def name(self, kind):
        choices = self.trees[kind].selection()
        return choices[0] if choices else None

    def selected_theme(self):
        return self.entries.get(self.name('Temas'))

    def open_theme(self):
        entry = self.selected_theme()
        if entry is None:
            return
        try:
            theme = self.catalog.document(entry.key)
            if self.studio.open_document(theme, None if entry.factory else entry.path):
                self.studio.show_page('Editor')
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            messagebox.showerror('Tema inválido', str(error), parent=self.parent)

    def use_theme(self):
        entry = self.selected_theme()
        if entry is not None:
            self.studio.show_visor_programming()
            self.studio.visor_program.theme.set(entry.key)
            self.studio.visor_program.feedback.configure(text='Tema selecionado. Use Enviar informações e animação para aplicar.')

    def copy_theme(self):
        entry = self.selected_theme()
        if entry is None:
            return
        name = simpledialog.askstring('Duplicar tema', 'Nome da cópia', initialvalue=f'{entry.name} - cópia',
                                      parent=self.parent)
        if name:
            self.change_theme(lambda: self.catalog.duplicate(entry, name), 'personal:')

    def rename_theme(self):
        entry = self.selected_theme()
        if entry is None:
            return
        name = simpledialog.askstring('Renomear tema', 'Novo nome', initialvalue=entry.name, parent=self.parent)
        if name:
            def rename():
                self.catalog.rename(entry, name)
                if self.studio.path and Path(self.studio.path).resolve() == entry.path.resolve():
                    self.studio.theme['library_name'] = self.catalog.visible_name(name)
            self.change_theme(rename)

    def export_theme(self):
        entry = self.selected_theme()
        if entry is None:
            return
        filename = filedialog.asksaveasfilename(parent=self.parent, defaultextension='.json',
                                                initialfile=f'{entry.name}.json', filetypes=[('Tema Stellar', '*.json')])
        if filename:
            self.change_theme(lambda: self.catalog.export_theme(entry, Path(filename)))

    def delete_theme(self):
        entry = self.selected_theme()
        if entry is None:
            return
        from visor_player import Profile
        from visor_migration import configured_project

        try:
            active = configured_project()
            roots = {ROOT, active} if active is not None else {ROOT}
            for root in roots:
                if (root / 'programacao.json').is_file() and Profile.load(root).theme == entry.key:
                    messagebox.showwarning('Excluir tema', 'Selecione outro tema na programação do visor primeiro.',
                                           parent=self.parent)
                    return
        except (OSError, RuntimeError, ValueError) as error:
            messagebox.showerror('Excluir tema', str(error), parent=self.parent)
            return
        if messagebox.askyesno('Excluir tema', f'Enviar “{entry.name}” para os backups de exclusão?',
                               parent=self.parent):
            def remove():
                self.catalog.archive(entry)
                if self.studio.path and Path(self.studio.path).resolve() == entry.path.resolve():
                    self.studio.path = None
            self.change_theme(remove)

    def change_theme(self, action, prefix=''):
        try:
            path = action()
            self.refresh()
            if prefix and path is not None:
                self.origin.set(PERSONAL if prefix == 'personal:' else IMPORTED)
                self.category.set(ALL)
                self.metric.set(ALL)
                self.query.set('')
                key = prefix + path.name
                self.trees['Temas'].selection_set(key)
                self.trees['Temas'].see(key)
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            messagebox.showerror('Biblioteca', str(error), parent=self.parent)

    def set_preview(self, kind, image):
        photo = ImageTk.PhotoImage(image, master=self.parent)
        label = self.previews[kind]
        label.configure(image=photo, text='')
        label.image = photo

    def preview(self, kind):
        if not self.active or self.groups[self.tab.index('current')] != kind:
            return
        self.stop_animation()
        name = self.name(kind)
        if kind == 'Temas':
            entry = self.entries.get(name)
            self.theme_title.configure(text=entry.name if entry else '')
            details = [entry.origin, entry.category, entry.description] if entry else []
            self.theme_details.configure(text=' · '.join(filter(None, details)))
            for index, button in enumerate(self.theme_actions):
                button.state(['!disabled' if entry and (index < 3 or not entry.factory) else 'disabled'])
        if not name:
            label = self.previews[kind]
            label.configure(image='', text='Selecione um tema' if kind == 'Temas' else 'Selecione um arquivo')
            label.image = None
            return
        try:
            if kind == 'Temas':
                image = self.catalog.image(entry, quantized=self.preview_mode.get() == 'RGB565')
                self.set_preview(kind, image.resize((300, 300), Image.Resampling.BICUBIC))
            elif kind == 'Fontes':
                colors = self.studio.palette
                preview = Image.new('RGB', (280, 180), colors['panel'])
                drawing = ImageDraw.Draw(preview)
                attached = self.studio.theme.get(EMBEDDED)
                drawing.text((140, 66), 'Aa 24 °C', font=get_font(name, 36, attached),
                             fill=colors['text'], anchor='mm')
                drawing.text((140, 128), 'Stellar BC250', font=get_font(name, 23, attached),
                             fill=colors['muted'], anchor='mm')
                self.set_preview(kind, preview)
            else:
                self.animation = Animation(ROOT / 'animes' / name)
                start = monotonic()

                def tick():
                    self.set_preview(kind, self.animation.frame(monotonic() - start))
                    self.animation_job = self.parent.after(75, tick)

                tick()
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            self.previews[kind].configure(image='', text=str(error), wraplength=280)
            self.stop_animation()

    def import_files(self, kind):
        filetypes = {
            'Temas': ('Tema Stellar', '*.json'),
            'Animações': ('GIF ou WebP animado', '*.gif *.webp'),
            'Fontes': ('Fonte TrueType ou OpenType', '*.ttf *.otf'),
        }
        files = filedialog.askopenfilenames(parent=self.studio.root, filetypes=[filetypes[kind]])
        last = None
        try:
            for entry in files:
                path = Path(entry)
                if kind == 'Fontes':
                    last = import_font(path, embedded=self.studio.theme.get(EMBEDDED))
                    continue
                if kind == 'Temas':
                    last = self.catalog.import_theme(path).name
                    continue
                Animation(path).close()
                target = ROOT / 'animes' / path.name
                if target.exists():
                    if not path.samefile(target):
                        raise ValueError(f'Já existe um arquivo chamado {path.name}.')
                else:
                    copyfile(path, target)
                last = path.name
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            messagebox.showerror('Importar arquivos', str(error), parent=self.studio.root)
        self.refresh()
        if last and kind == 'Temas':
            self.origin.set(IMPORTED)
            self.category.set(ALL)
            self.metric.set(ALL)
            self.query.set('')
            last = 'imported:' + last
        if last and self.trees[kind].exists(last):
            self.trees[kind].selection_set(last)
            self.trees[kind].see(last)
