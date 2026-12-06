#!/usr/bin/env python3
"""Interface e comandos de edição do Stellar Monitor Studio."""
import copy
import io
import json
import time
from queue import Empty, SimpleQueue
from threading import Event, Thread
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk
from app_paths import ROOT, assets_dir
from color_dialog import choose_hex
from frame_protocol import decode, preview
from frame_sender import simulate_send
from font_library import EMBEDDED, available_fonts, import_font, portable_theme
from stf_usb import reconnecting_stream, send_to_approved_device
from visor_dialog import VisorDialog
import studio_appearance
from studio_toolbar import color_tool, toolbar
from studio_device_page import DevicePage
from studio_library_page import LibraryPage
from theme_library import ThemeLibrary, read_theme
from sensors import LinuxSensors
from effects import DEFAULTS as EFFECT_DEFAULTS, CONDITIONS, blink_off
from simulation import numeric_examples, override
from conditional import numeric
from conditional import DEFAULTS as CONDITIONAL_DEFAULTS
from gauge import DEFAULTS as GAUGE_DEFAULTS, BAR_DIRECTIONS, ARC_DIRECTIONS
from theme import (FORMAT_DEFAULTS, DECIMAL_CHOICES, UNIT_CHOICES, GLOW_DEFAULTS, METRICS, FONTS, GRID_STEP, encode_image, default_obj_visibility, element_colors,
                   default, render, atomic_save)

class Studio:
    @property
    def selected(self):
        return min(self.selection) if self.selection else None

    @selected.setter
    def selected(self,value):
        self.selection=set() if value is None else {value}

    def __init__(self,root):
        self.root=root
        assets = assets_dir(ROOT)
        self.window_icons = [tk.PhotoImage(master=root, file=assets / f'stellar-{size}.png')
                             for size in (32, 64, 128, 256)]
        root.iconphoto(True, *self.window_icons)
        self.collector=LinuxSensors()
        self.live=False
        self.readings={}
        self.live_values={}
        self.sim_window=None
        self.frame_window=None
        self.frame_usb_results=None
        self.frame_stream_stop=None
        self.sim_overrides={}
        self.anim_start=time.monotonic()
        self.last_phases=()
        root.title('Stellar Monitor Studio — V1.0.1')
        root.geometry('1260x810')
        root.minsize(1080,680)
        self.theme=default()
        self.selected=None
        self.marquee=None
        self.path=None
        self.history=[]
        self.future=[]
        self.drag=None
        self.draw_kind=None
        self.draw_start=None
        self.draft=None
        self.zoom=1.75
        self.scale=1.75
        self.origin=(0,0)
        self.bounds=[]
        self.photo=None
        self.appearance = tk.StringVar(value=studio_appearance.load_choice())
        self.palette = studio_appearance.apply(root, self.appearance.get())
        layout = ttk.Frame(root, style='Work.TFrame')
        layout.pack(fill='both', expand=True)
        layout.columnconfigure(1, weight=1)
        layout.rowconfigure(0, weight=1)

        sidebar = ttk.Frame(layout, padding=(12, 17, 12, 12), style='Sidebar.TFrame', width=160)
        self.sidebar = sidebar
        sidebar.grid(row=0, column=0, sticky='nsew')
        sidebar.pack_propagate(False)
        ttk.Label(sidebar, image=self.window_icons[0], style='SidebarMuted.TLabel').pack(anchor='w', padx=5, pady=(0, 8))
        ttk.Label(sidebar, text='STELLAR', style='Brand.TLabel').pack(anchor='w', padx=5)
        ttk.Label(sidebar, text='Monitor Studio', style='SidebarMuted.TLabel').pack(anchor='w', padx=5, pady=(2, 20))
        self.navigation = {}
        for name in ('Editor', 'Biblioteca', 'Visor', 'Dispositivo'):
            button = ttk.Button(sidebar, text=name, style='Nav.TButton', command=lambda page=name: self.show_page(page))
            button.pack(fill='x', pady=2)
            self.navigation[name] = button
        appearance = ttk.Frame(sidebar, style='Sidebar.TFrame')
        appearance.pack(side='bottom', fill='x')
        ttk.Label(appearance, text='Aparência', style='SidebarMuted.TLabel').pack(anchor='w', pady=(0, 5))
        theme_choice = ttk.Combobox(appearance, textvariable=self.appearance,
                                    values=tuple(studio_appearance.PALETTES), state='readonly', width=11)
        theme_choice.pack(fill='x')
        theme_choice.bind('<<ComboboxSelected>>', lambda _: self.change_appearance())

        workspace = ttk.Frame(layout, padding=(13, 12, 13, 7), style='Work.TFrame')
        workspace.grid(row=0, column=1, sticky='nsew')
        self.page_title = ttk.Label(workspace, style='PageTitle.TLabel')
        self.page_title.pack(anchor='w', pady=(0, 10))
        self.page_host = ttk.Frame(workspace, style='Work.TFrame')
        self.page_host.pack(fill='both', expand=True)
        self.pages = {name: ttk.Frame(self.page_host, style='Work.TFrame') for name in self.navigation}
        self.current_page = None

        editor = self.pages['Editor']
        top = ttk.Frame(editor, padding=(8, 6))
        top.pack(fill='x', pady=(0, 8))
        file_menu = ttk.Menubutton(top, text='Arquivo')
        file_menu.configure(menu=self.menu(file_menu, [
            ('Novo tema', self.new), ('Abrir tema…', self.open), ('Salvar como…', lambda: self.save(True)),
            ('Exportar PNG…', self.export),
        ]))
        file_menu.pack(side='left', padx=(0, 6))
        ttk.Button(top, text='Salvar tema', style='Accent.TButton', command=self.save).pack(side='left', padx=(0, 10))
        ttk.Button(top, text='Desfazer', command=self.undo).pack(side='left', padx=2)
        ttk.Button(top, text='Refazer', command=self.redo).pack(side='left', padx=2)
        self.document_name = ttk.Label(top, style='Muted.TLabel')
        self.document_name.pack(side='right', padx=6)

        body = ttk.Frame(editor, style='Work.TFrame')
        body.pack(fill='both', expand=True)
        left = ttk.Frame(body, width=187, padding=9)
        left.pack(side='left', fill='y')
        left.pack_propagate(False)
        right = ttk.Frame(body, width=274, padding=10)
        right.pack(side='right', fill='y')
        right.pack_propagate(False)
        center = ttk.Frame(body, padding=9)
        center.pack(side='left', fill='both', expand=True, padx=8)

        ttk.Label(left, text='Camadas', style='Section.TLabel').pack(anchor='w', pady=(0, 8))
        layer_area = ttk.Frame(left)
        self.layers = tk.Listbox(layer_area, borderwidth=0, highlightthickness=0,
                                 height=4, exportselection=False, selectmode=tk.EXTENDED)
        self.layers.bind('<<ListboxSelect>>', self.pick)
        layer_area.pack(fill='both', expand=True)
        layer_area.columnconfigure(0, weight=1)
        layer_area.rowconfigure(0, weight=1)
        self.layers.grid(row=0, column=0, sticky='nsew')
        self.layer_scroll = ttk.Scrollbar(layer_area, orient='vertical', command=self.layers.yview)
        self.layer_scroll.grid(row=0, column=1, sticky='ns')
        self.layers.configure(yscrollcommand=self.update_layer_scroll)

        ttk.Label(left, text='Ferramentas', style='Section.TLabel').pack(anchor='w', pady=(7, 0))
        self.show_grid = tk.BooleanVar(value=self.theme.get('show_grid', False))
        self.snap_grid = tk.BooleanVar(value=self.theme.get('snap_grid', False))
        self.options_toolbar = toolbar(left, 'Opções', [
            ('◩', 'Cor de fundo do visor', self.bg),
            ('▦', 'Mostrar grade', lambda: self.set_grid_option(self.show_grid, self.toggle_grid)),
            ('⊞', 'Ajustar à grade', lambda: self.set_grid_option(self.snap_grid, self.toggle_snap)),
        ])
        self.grid_buttons = self.options_toolbar.winfo_children()[1:]
        for flag in (self.show_grid, self.snap_grid):
            flag.trace_add('write', self.update_grid_buttons)
        self.update_grid_buttons()
        tools = [
            ('T', 'Adicionar texto', lambda: self.add('text')),
            ('%', 'Adicionar indicador', lambda: self.add('metric')),
            ('▧', 'Importar imagem', lambda: self.add('image')),
        ]
        tools.extend((symbol, title, lambda kind=kind: self.start_draw(kind))
                     for symbol, title, kind in (
                         ('╱', 'Desenhar linha', 'line'), ('▭', 'Desenhar retângulo', 'rect'),
                         ('□', 'Desenhar quadrado', 'square'), ('⬭', 'Desenhar elipse', 'ellipse'),
                         ('○', 'Desenhar círculo', 'circle'), ('△', 'Desenhar triângulo', 'triangle'),
                         ('◠', 'Desenhar arco circular', 'arc'), ('━', 'Desenhar barra', 'bar'),
                     ))
        self.add_toolbar = toolbar(left, 'Adicionar', tools)
        organize = [
            ('↑', 'Subir camada', lambda: self.move(1)),
            ('↓', 'Descer camada', lambda: self.move(-1)),
            ('▣', 'Duplicar camada', self.duplicate),
            ('◉', 'Alternar visibilidade', self.toggle_visible_selected),
            ('×', 'Excluir seleção', self.delete),
            ('⛨', 'Alternar bloqueio', self.toggle_lock_selected),
        ]
        self.organize_toolbar = toolbar(left, 'Organizar camadas', organize)
        alignment = [
            ('⊕', 'Centralizar no visor', self.center_both),
            ('↦', 'Centralizar em X', self.center_x),
            ('↧', 'Centralizar em Y', self.center_y),
        ]
        alignment.extend((symbol, label, lambda mode=mode: self.align(mode))
                        for symbol, label, mode in (
                            ('⊢', 'Alinhar à esquerda', 'left'), ('↔', 'Alinhar centro horizontal', 'cx'),
                            ('⊣', 'Alinhar à direita', 'right'), ('⊤', 'Alinhar no topo', 'top'),
                            ('↕', 'Alinhar centro vertical', 'cy'), ('⊥', 'Alinhar na base', 'bottom'),
                            ('⇿', 'Distribuir horizontalmente', 'dx'), ('⇳', 'Distribuir verticalmente', 'dy'),
                        ))
        self.align_toolbar = toolbar(left, 'Alinhamento', alignment)

        header = ttk.Frame(center)
        header.pack(fill='x', pady=(0, 7))
        ttk.Label(header, text='Visor · 240 × 240', style='Section.TLabel').pack(side='left')
        self.mode = tk.StringVar(value='Simulado')
        self.source_selector = ttk.Menubutton(header, textvariable=self.mode, width=12)
        source_menu = self.menu(self.source_selector, [])
        for mode in ('Simulado', 'Real'):
            source_menu.add_radiobutton(label=mode, variable=self.mode, value=mode, command=self.switch_source)
        source_menu.add_separator()
        source_menu.add_command(label='Ajustar valores simulados…', command=self.show_simulator)
        self.source_selector.configure(menu=source_menu)
        self.source_selector.pack(side='right')
        self.sensor_status = ttk.Label(center, text='Valores simulados', style='Muted.TLabel')
        self.sensor_status.pack(anchor='w', pady=(0, 6))
        controls = ttk.Frame(center)
        controls.pack(side='bottom', fill='x', pady=(7, 0))
        ttk.Button(controls, text='−', width=3, command=lambda: self.set_zoom(self.zoom-.25)).pack(side='left')
        self.zoom_var = tk.StringVar(value='175%')
        combo = ttk.Combobox(controls, textvariable=self.zoom_var,
                             values=[f'{z}%' for z in range(50, 301, 25)], width=6, state='readonly')
        combo.pack(side='left', padx=4)
        combo.bind('<<ComboboxSelected>>', lambda _: self.set_zoom(int(self.zoom_var.get()[:-1])/100))
        ttk.Button(controls, text='+', width=3, command=lambda: self.set_zoom(self.zoom+.25)).pack(side='left')
        ttk.Button(controls, text='Ajustar', command=self.fit_zoom).pack(side='left', padx=4)

        viewport=ttk.Frame(center); viewport.pack(fill='both',expand=True)
        viewport.rowconfigure(0,weight=1); viewport.columnconfigure(0,weight=1)
        self.canvas=tk.Canvas(viewport, highlightthickness=1)
        self.canvas.grid(row=0,column=0,sticky='nsew')
        for orient,row,col in [('vertical',0,1),('horizontal',1,0)]:
            bar=ttk.Scrollbar(viewport,orient=orient,command=self.canvas.yview if orient=='vertical' else self.canvas.xview)
            bar.grid(row=row,column=col,sticky='ns' if orient=='vertical' else 'ew')
            self.canvas.configure(**{('yscrollcommand' if orient=='vertical' else 'xscrollcommand'):bar.set})
        self.canvas.bind('<Button-1>',self.press)
        self.canvas.bind('<Double-Button-1>',self.edit_text_at_point)
        self.canvas.bind('<B1-Motion>',self.motion)
        self.canvas.bind('<ButtonRelease-1>',self.release)
        self.canvas.bind('<Configure>',lambda e:self.refresh(False))
        self.canvas.bind('<Control-Button-4>',lambda e:self.set_zoom(self.zoom+.25))
        self.canvas.bind('<Control-Button-5>',lambda e:self.set_zoom(self.zoom-.25))
        self.canvas.bind('<MouseWheel>',self.mouse_wheel)

        ttk.Label(right,text='Propriedades',style='Section.TLabel').pack(anchor='w')
        prop_area=ttk.Frame(right); prop_area.pack(fill='both',expand=True,pady=(6,0))
        self.prop_canvas=tk.Canvas(prop_area,highlightthickness=0)
        prop_scroll=ttk.Scrollbar(prop_area,orient='vertical',command=self.prop_canvas.yview)
        prop_scroll.pack(side='right',fill='y'); self.prop_canvas.pack(side='left',fill='both',expand=True)
        self.prop_canvas.configure(yscrollcommand=prop_scroll.set)
        self.props=ttk.Frame(self.prop_canvas,padding=(2,2,6,2))
        prop_window=self.prop_canvas.create_window(0,0,window=self.props,anchor='nw')
        self.props.bind('<Configure>',lambda e:self.prop_canvas.configure(scrollregion=self.prop_canvas.bbox('all')))
        self.prop_canvas.bind('<Configure>',lambda e:self.prop_canvas.itemconfigure(prop_window,width=e.width))
        footer = ttk.Frame(workspace, style='Sidebar.TFrame')
        footer.pack(fill='x', pady=(8, 0))
        ttk.Label(footer, text='Desenvolvido por: Rircky - Powered by Codex',
                  style='Status.TLabel').pack(side='right')
        self.status = ttk.Label(footer, text='', style='Status.TLabel')
        self.status.pack(side='left', fill='x', expand=True)
        self.pages['Editor'].pack(fill='both', expand=True)
        self.current_page = 'Editor'
        self.page_title.configure(text='Editor')
        self.navigation['Editor'].configure(style='Here.TButton')
        self.library_page = None
        self.device_page = None
        self.visor_tabs = None
        self.palettize(root)
        root.bind('<Configure>',lambda e:self.status.configure(wraplength=max(300,root.winfo_width()-24)) if e.widget is root else None,add='+')

        root.bind('<Escape>',lambda e:self.cancel_draw() if self.current_page == 'Editor' else None)
        root.bind('<Delete>',self.delete_key)
        root.bind('<Control-z>',lambda e:self.undo())
        root.bind('<Control-y>',lambda e:self.redo())
        root.bind('<Control-s>',lambda e:self.save() if self.current_page == 'Editor' else None)
        root.bind('<Up>',lambda e:self.nudge(0,-1))
        root.bind('<Down>',lambda e:self.nudge(0,1))
        root.bind('<Left>',lambda e:self.nudge(-1,0))
        root.bind('<Right>',lambda e:self.nudge(1,0))
        root.bind('<Shift-Up>',lambda e:self.nudge(0,-10))
        root.bind('<Shift-Down>',lambda e:self.nudge(0,10))
        root.bind('<Shift-Left>',lambda e:self.nudge(-10,0))
        root.bind('<Shift-Right>',lambda e:self.nudge(10,0))
        self.status.configure(text='Abra ou crie um tema para editar.')
        self.refresh()
        self.sensor_job=self.root.after(1000,self.sensor_tick)
        self.anim_job=self.root.after(100,self.animation_tick)
        self.root.bind('<Destroy>',self.stop_timers,add='+')
        self.root.protocol('WM_DELETE_WINDOW',self.close_studio)

    def close_studio(self):
        if self.frame_stream_stop is not None:
            self.frame_stream_stop.set()
        if self.frame_stream_stop is not None or self.frame_usb_results is not None:
            self.root.after(100, self.close_studio)
            return
        if self.library_page is not None:
            self.library_page.hide()
        self.root.destroy()

    def stop_timers(self,event):
        if event.widget is self.root:
            for job in (self.sensor_job,self.anim_job):
                self.root.after_cancel(job)

    @staticmethod
    def menu(parent, entries):
        menu = tk.Menu(parent, tearoff=False)
        for text, action in entries:
            menu.add_command(label=text, command=action)
        return menu

    def palettize(self, widget):
        palette = self.palette
        if isinstance(widget, (tk.Toplevel, tk.Tk)):
            widget.configure(background=palette['window'])
        elif isinstance(widget, ttk.Button) and widget.cget('style') == 'LayerTool.TButton':
            color_tool(widget, palette['text'])
        elif isinstance(widget, tk.Menu):
            widget.configure(background=palette['panel'], foreground=palette['text'],
                             activebackground=palette['selected'], activeforeground=palette['text'],
                             selectcolor=palette['accent'])
        elif isinstance(widget, (tk.Text, tk.Listbox)):
            widget.configure(background=palette['field'], foreground=palette['text'],
                             selectbackground=palette['selected'], selectforeground=palette['text'])
            if isinstance(widget, tk.Text):
                widget.configure(insertbackground=palette['text'])
        elif isinstance(widget, tk.Canvas):
            widget.configure(background=palette['canvas'] if widget is self.canvas else palette['panel'],
                             highlightbackground=palette['border'], highlightcolor=palette['accent'])
        for child in widget.winfo_children():
            self.palettize(child)

    def change_appearance(self):
        choice = self.appearance.get()
        if choice not in studio_appearance.PALETTES:
            return
        self.palette = studio_appearance.apply(self.root, choice)
        self.palettize(self.root)
        self.refresh(False)
        if self.library_page is not None and self.current_page == 'Biblioteca':
            page = self.library_page
            page.preview(page.groups[page.tab.index('current')])
        try:
            studio_appearance.save_choice(choice)
        except OSError as error:
            self.status.configure(text=str(error))

    def show_page(self, page):
        if page == self.current_page:
            return
        if self.library_page is not None and self.current_page == 'Biblioteca':
            self.library_page.hide()
        if self.current_page:
            self.pages[self.current_page].pack_forget()
            self.navigation[self.current_page].configure(style='Nav.TButton')
        self.current_page = page
        self.pages[page].pack(fill='both', expand=True)
        self.page_title.configure(text=page)
        self.navigation[page].configure(style='Here.TButton')
        self.status.configure(text='')
        if page == 'Biblioteca':
            if self.library_page is None:
                self.library_page = LibraryPage(self, self.pages[page])
            self.library_page.show()
        elif page == 'Visor':
            if self.visor_tabs is None:
                self.create_visor_page()
            else:
                self.visor_program.reload()
        elif page == 'Dispositivo':
            if self.device_page is None:
                self.device_page = DevicePage(self, self.pages[page])
            self.device_page.refresh()
        self.palettize(self.pages[page])

    def create_visor_page(self):
        host = self.pages['Visor']
        self.visor_tabs = ttk.Notebook(host)
        self.visor_tabs.pack(fill='both', expand=True)
        settings = ttk.Frame(self.visor_tabs, padding=2)
        manual = ttk.Frame(self.visor_tabs, padding=2)
        self.visor_tabs.add(settings, text='Programação')
        self.visor_tabs.add(manual, text='Prévia e teste')
        self.visor_program = VisorDialog(
            settings, lambda: self.frame_stream_stop is not None or self.frame_usb_results is not None,
            lambda: self.show_page('Dispositivo'),
        )
        self.build_frame_preview(manual)
        self.visor_tabs.bind('<<NotebookTabChanged>>', self.visor_tab_changed)

    def visor_tab_changed(self, _event=None):
        if (self.visor_tabs.select() == str(self.frame_window) and
                self.frame_stream_stop is None and self.frame_usb_results is None):
            self.capture_visor_frame()


    def switch_source(self):
        self.live=self.mode.get()=="Real"
        if self.live:
            self.collector=LinuxSensors(); self.sample_sensors()
        else:self.update_sim_status()
        self.refresh(False)

    def sample_sensors(self):
        self.readings=self.collector.sample()
        self.live_values={k:v.display() for k,v in self.readings.items()}
        if self.live:self.sensor_status.configure(text=f"Real: {sum(v.value is not None for v in self.readings.values())}/{len(self.readings)} disponíveis")


    def sensor_tick(self):
        try:
            if self.live:
                self.sample_sensors()
                if self.live and self.drag is None and self.draw_start is None and self.marquee is None:self.refresh(False)
        finally:self.sensor_job=self.root.after(1000,self.sensor_tick)

    def current_metrics(self):
        return self.readings if self.live else METRICS | self.sim_overrides

    def update_sim_status(self):
        if not self.live:
            self.sensor_status.configure(text=f"Simulado: {len(self.sim_overrides)} ajustados" if self.sim_overrides else "Valores simulados")

    def animation_tick(self):
        try:
            elapsed=time.monotonic()-self.anim_start
            phases=self.blink_phases(elapsed)
            if phases!=self.last_phases and self.drag is None and self.draw_start is None and self.marquee is None:
                self.refresh(False)
        finally:
            self.anim_job=self.root.after(100,self.animation_tick)

    def blink_phases(self,elapsed):
        metrics=self.current_metrics()
        return tuple(blink_off(o,metrics,elapsed) for o in self.theme['objects'] if o.get('blink_enabled') and o.get('visible',True))

    def show_simulator(self):
        if self.sim_window is not None and self.sim_window.winfo_exists():
            self.sim_window.lift();return
        win=self.sim_window=tk.Toplevel(self.root)
        win.title('Simulador de sensores — somente dados simulados')
        win.geometry('680x530');win.minsize(520,400);win.configure(bg=self.palette['window'])
        frame=ttk.Frame(win,padding=12);frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='Ajustes temporários • não alteram o hardware nem o tema',wraplength=480).pack(anchor='w')
        ttk.Button(frame,text='Ativar modo Simulado',command=lambda:(self.mode.set('Simulado'),self.switch_source())).pack(anchor='w',pady=5)
        style=ttk.Style(win)
        style.configure('Simulation.Treeview',background='#202630',fieldbackground='#202630',foreground='#e6edf3',rowheight=24)
        style.configure('Simulation.Treeview.Heading',background='#303844',foreground='#ffffff')
        style.map('Simulation.Treeview',background=[('selected','#007d83')],foreground=[('selected','#ffffff')])
        area=ttk.Frame(frame);area.pack(fill='both',expand=True)
        tree=ttk.Treeview(area,columns=('value','state'),show='tree headings',selectmode='browse')
        for k,label,w in (('#0','Variável',200),('value','Valor simulado',140),('state','Origem',110)):
            tree.heading(k,text=label);tree.column(k,width=w)
        scroll=ttk.Scrollbar(area,command=tree.yview);tree.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');tree.pack(fill='both',expand=True)
        examples=numeric_examples(METRICS)
        key=tk.StringVar(value=next(iter(examples)))
        val=tk.StringVar(); unit=tk.StringVar(); msg=tk.StringVar()
        row=ttk.Frame(frame);row.pack(fill='x',pady=(8,3))
        ttk.Label(row,textvariable=key).pack(side='left')
        entry=ttk.Entry(row,textvariable=val,width=15);entry.pack(side='left',padx=8)
        ttk.Label(row,textvariable=unit).pack(side='left')
        def reload():
            for k,v in examples.items():
                reading=self.sim_overrides.get(k)
                values=((f'{reading.value} {reading.unit}'.strip() if reading.value is not None else '—') if reading is not None else v,'Manual' if reading is not None else 'Padrão')
                if tree.exists(k):tree.item(k,values=values)
                else:tree.insert('','end',iid=k,text=k,values=values)
        def select(event=None):
            if tree.selection():key.set(tree.selection()[0])
            k=key.get();r=self.sim_overrides.get(k);base=override(examples,k,str(numeric(examples[k])))
            val.set(str(base.value if r is None or r.value is None else r.value));unit.set(base.unit);msg.set('')
        def apply(unavailable=False):
            try:self.sim_overrides[key.get()]=override(examples,key.get(),val.get(),unavailable)
            except ValueError as e:msg.set(str(e));return
            reload();self.update_sim_status();self.refresh(False);msg.set('Aplicado ao modo Simulado.' if not self.live else 'Salvo na simulação; modo Real continua ativo.')
        def reset(all_values=False):
            if all_values:self.sim_overrides.clear()
            else:self.sim_overrides.pop(key.get(),None)
            reload();select();self.update_sim_status();self.refresh(False)
        buttons=ttk.Frame(frame);buttons.pack(fill='x',pady=4)
        for label,fn in [('Aplicar',apply),('Indisponível',lambda:apply(True)),('Restaurar variável',reset),('Restaurar todas',lambda:reset(True))]:
            ttk.Button(buttons,text=label,command=fn).pack(side='left',padx=2)
        ttk.Label(frame,textvariable=msg,wraplength=480).pack(anchor='w')
        entry.bind('<Return>',lambda e:apply());entry.bind('<KP_Enter>',lambda e:apply())
        tree.bind('<<TreeviewSelect>>',select)
        reload();tree.selection_set(key.get());select()
        self.sim_tree=tree;self.sim_entry=entry


    def show_diagnostics(self):
        self.show_page('Dispositivo')
        self.device_page.tabs.select(1)

    def is_text_input(self,widget):
        return isinstance(widget,(tk.Entry,ttk.Entry,ttk.Combobox,tk.Text,tk.Spinbox))

    def snapshot(self):
        return (copy.deepcopy(self.theme), self.path, set(self.selection))

    def checkpoint(self):
        self.history.append(self.snapshot())
        self.history=self.history[-50:]
        self.future.clear()

    def undo(self):
        if self.history:
            self.future.append(self.snapshot())
            self.theme,self.path,self.selection=self.history.pop()
            self._normalize_theme()
            self.selection={i for i in self.selection if i<len(self.theme['objects'])}
            self.show_grid.set(self.theme.get('show_grid',False))
            self.snap_grid.set(self.theme.get('snap_grid',False))
            self.refresh()

    def redo(self):
        if self.future:
            self.history.append(self.snapshot())
            self.theme,self.path,self.selection=self.future.pop()
            self._normalize_theme()
            self.selection={i for i in self.selection if i<len(self.theme['objects'])}
            self.show_grid.set(self.theme.get('show_grid',False))
            self.snap_grid.set(self.theme.get('snap_grid',False))
            self.refresh()

    def _normalize_theme(self):
        self.theme.setdefault('version',2)
        for o in self.theme.get('objects',[]):
            if o.get('type')=='arc':
                o.setdefault('start',0); o.setdefault('end',359)
        self.theme.setdefault('background','#101820')
        self.theme.setdefault('show_grid',False)
        self.theme.setdefault('snap_grid',False)
        self.theme.setdefault('objects',[])
        for o in self.theme['objects']:
            default_obj_visibility(o)

    def mouse_wheel(self,event):
        if event.state & 0x4:
            delta=1 if event.delta>0 else -1
            return self.set_zoom(self.zoom+(0.25*delta))

    def set_zoom(self,value):
        self.zoom=max(.5,min(3.0,value))
        self.zoom_var.set(f'{round(self.zoom*100)}%')
        self.refresh(False)
        return 'break'

    def fit_zoom(self):
        self.set_zoom(min(self.canvas.winfo_width(),self.canvas.winfo_height())/240)

    def _snap(self,val):
        if self.snap_grid.get():
            return max(0,min(239,round(val/GRID_STEP)*GRID_STEP))
        return max(0,min(239,round(val)))

    def delete_key(self,event):
        if self.current_page != 'Editor' or self.is_text_input(event.widget):
            return
        self.delete()
        return 'break'

    def movable(self):
        return [i for i in sorted(self.selection) if i<len(self.bounds) and self.bounds[i] is not None and not self.theme['objects'][i].get('locked')]

    @staticmethod
    def translate(o,dx,dy):
        o['x']+=round(dx); o['y']+=round(dy)
        if o['type']=='line':
            o['x2']+=round(dx); o['y2']+=round(dy)

    def nudge(self,dx,dy):
        if self.current_page != 'Editor' or self.is_text_input(self.root.focus_get()):return
        ids=self.movable()
        if ids:
            self.checkpoint()
            for i in ids:self.translate(self.theme['objects'][i],dx,dy)
            self.refresh()
        return 'break'

    def align(self,mode):
        ids=self.movable()
        if len(ids)<2:return
        boxes={i:self.bounds[i] for i in ids}
        a=min(b[0] for b in boxes.values()); b=min(v[1] for v in boxes.values())
        c=max(v[2] for v in boxes.values()); d=max(v[3] for v in boxes.values())
        if mode in ('dx','dy'):
            if len(ids)<3:return
            axis=0 if mode=='dx' else 1
            ids.sort(key=lambda i:boxes[i][axis]); start=min(v[axis] for v in boxes.values()); end=max(v[axis+2] for v in boxes.values())
            gap=(end-start-sum(boxes[i][axis+2]-boxes[i][axis] for i in ids))/(len(ids)-1)
            self.checkpoint()
            for i in ids:
                box=boxes[i]; delta=start-box[axis]; self.translate(self.theme['objects'][i],delta if axis==0 else 0,delta if axis==1 else 0); start+=box[axis+2]-box[axis]+gap
        else:
            self.checkpoint()
            for i in ids:
                x,y,z,w=boxes[i]; dx={'left':a-x,'cx':(a+c-x-z)/2,'right':c-z}.get(mode,0); dy={'top':b-y,'cy':(b+d-y-w)/2,'bottom':d-w}.get(mode,0)
                self.translate(self.theme['objects'][i],dx,dy)
        self.refresh()

    def update_layer_scroll(self, first, last):
        self.layer_scroll.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            self.layer_scroll.grid_remove()
        else:
            self.layer_scroll.grid()

    @staticmethod
    def set_grid_option(flag, command):
        flag.set(not flag.get())
        command()

    def update_grid_buttons(self, *_):
        for button, flag in zip(self.grid_buttons, (self.show_grid, self.snap_grid)):
            button.state(['selected' if flag.get() else '!selected'])

    def toggle_grid(self):
        self.checkpoint()
        self.theme['show_grid']=self.show_grid.get()
        self.refresh(False)

    def toggle_snap(self):
        self.checkpoint()
        self.theme['snap_grid']=self.snap_grid.get()
        self.refresh(False)

    def refresh(self,props=True):
        self._normalize_theme()
        elapsed=time.monotonic()-self.anim_start
        self.last_phases=self.blink_phases(elapsed)
        im,self.bounds=render(self.theme,self.current_metrics(),elapsed)
        if self.draft is not None:
            im,_=render(dict(self.theme,objects=self.theme['objects']+[self.draft]),self.current_metrics(),elapsed)
        n=round(240*self.zoom)
        self.scale=n/240
        w=max(n,self.canvas.winfo_width())
        h=max(n,self.canvas.winfo_height())
        self.origin=((w-n)//2,(h-n)//2)
        self.photo=ImageTk.PhotoImage(im.resize((n,n),Image.Resampling.NEAREST))
        self.canvas.delete('all')
        self.canvas.configure(scrollregion=(0,0,w,h))
        self.canvas.create_image(*self.origin,image=self.photo,anchor='nw')
        left, top = self.origin
        self.canvas.create_oval(left, top, left + n - 1, top + n - 1, outline=self.palette['border'])
        if self.theme.get('show_grid',False):
            step=max(8,int(GRID_STEP*self.scale))
            ox,oy=self.origin
            for i in range(0,n+1,step):
                self.canvas.create_line(ox+i,oy,ox+i,oy+n,fill=self.palette['grid'])
                self.canvas.create_line(ox,oy+i,ox+n,oy+i,fill=self.palette['grid'])
        for i in sorted(self.selection):
            if i>=len(self.bounds) or self.bounds[i] is None:continue
            box=self.bounds[i]
            if self.theme['objects'][i]['type']!='line':
                self.canvas.create_rectangle(*self.screen_box(box),outline=self.palette['stroke'],dash=(4,3),width=2)
        for name,x,y in self.handles():
            px,py=self.screen_box((x,y)); self.canvas.create_rectangle(px-4,py-4,px+4,py+4,fill='#ffffff',outline=self.palette['stroke'])
        if self.marquee:
            a,b=self.marquee; self.canvas.create_rectangle(*self.screen_box((*a,*b)),outline=self.palette['stroke'],dash=(4,2),width=2)
        self.document_name.configure(text=Path(self.path).name if self.path else 'Tema sem título')
        if props:
            self.layers.delete(0,'end')
            for o in self.theme['objects']:
                prefix=('● ' if o.get('visible',True) else '○ ')+('[B] ' if o.get('locked') else '')
                self.layers.insert('end',prefix+(o.get('text') or o.get('metric') or {'line':'Linha','rect':'Retângulo','ellipse':'Elipse','triangle':'Triângulo','arc':'Arco','bar':'Barra','image':'Imagem'}.get(o['type'],o['type'])))
            for i in self.selection:self.layers.selection_set(i)
            self.properties()

    def screen_box(self,box):
        return [v*self.scale+self.origin[i%2] for i,v in enumerate(box)]

    def handles(self):
        if len(self.selection)!=1 or not self.movable():return []
        i=self.selected; o=self.theme['objects'][i]; a,b,c,d=self.bounds[i]
        if o['type']=='line':return [('p1',o['x'],o['y']),('p2',o['x2'],o['y2'])]
        if o['type'] not in ('rect','ellipse','triangle','arc','bar','image'):return []
        return [('nw',a,b),('ne',c,b),('sw',a,d),('se',c,d)]

    def pick(self,e):
        ids=set(self.layers.curselection())
        if ids!=self.selection:
            self.selection=ids; self.refresh()

    def point(self,e):
        return ((self.canvas.canvasx(e.x)-self.origin[0])/self.scale,(self.canvas.canvasy(e.y)-self.origin[1])/self.scale)

    def start_draw(self,kind):
        self.cancel_draw()
        self.draw_kind=kind
        self.canvas.configure(cursor='crosshair')
        self.status.configure(text='Desenhar: clique e arraste no display. Esc cancela.')

    def cancel_draw(self):
        self.draw_kind=self.draw_start=self.draft=None
        self.canvas.configure(cursor='')
        self.status.configure(text='Modo de edição | Fonte: '+self.mode.get())
        self.refresh(False)

    def make_shape(self,a,b):
        x1,y1=a; x2,y2=b; k=self.draw_kind
        color, track = element_colors(self.theme['background'])
        if k in ('circle','square','arc'):
            size=min(abs(x2-x1),abs(y2-y1))
            x2=x1+(size if x2>=x1 else -size); y2=y1+(size if y2>=y1 else -size)
        w,h=abs(x2-x1),abs(y2-y1)
        o=dict(type=k,x=min(x1,x2)+w//2,y=min(y1,y2)+h//2,visible=True,locked=False,color=color)
        if k=='line':
            o.update(x=x1,y=y1,x2=x2,y2=y2,width=3)
        elif k=='arc':
            o.update(size=max(1,w//2),width=3,start=0,end=359)
        elif k=='bar':
            o.update(width=max(1,w),height=max(1,h),value=50,track=track)
        else:
            o.update(type={'square':'rect','circle':'ellipse'}.get(k,k),width=max(1,w),height=max(1,h),outline=color,fill='#00000000',stroke=2)
        return o

    def press(self,e):
        self.canvas.focus_set()
        x,y=self.point(e)
        if self.draw_kind:
            if 0<=x<240 and 0<=y<240:
                self.selected=None
                self.draw_start=(self._snap(x),self._snap(y))
                self.draft=None
                self.refresh()
            return
        additive=bool(getattr(e,'state',0)&0x5)
        for name,hx,hy in self.handles():
            if abs(x-hx)*self.scale<=7 and abs(y-hy)*self.scale<=7:
                i=self.selected; self.drag={'mode':'resize','start':(x,y),'orig':{i:copy.deepcopy(self.theme['objects'][i])},'handle':name,'box':self.bounds[i],'saved':False}; return
        for i in reversed(range(len(self.bounds))):
            box=self.bounds[i]; obj=self.theme['objects'][i]
            if obj.get('locked') or box is None:continue
            a,b,c,d=box
            if a<=x<=c and b<=y<=d:
                if additive:
                    self.selection.symmetric_difference_update({i}); self.refresh(); return
                if i not in self.selection:self.selected=i
                self.drag={'mode':'move','start':(x,y),'orig':{j:copy.deepcopy(self.theme['objects'][j]) for j in self.movable()},'saved':False}
                self.refresh(); return
        base=set(self.selection) if additive else set(); self.selection=base.copy()
        self.marquee=((x,y),(x,y)); self.drag={'mode':'marquee','start':(x,y),'base':base}; self.refresh()

    def edit_text_at_point(self,e):
        if self.draw_kind or getattr(e,'state',0)&0x5:
            self.press(e)
            return 'break'
        x,y=self.point(e)
        for i in reversed(range(len(self.bounds))):
            box=self.bounds[i]; obj=self.theme['objects'][i]
            if box is None or obj.get('locked'):continue
            a,b,c,d=box
            if a<=x<=c and b<=y<=d:
                if obj['type'] not in ('text','metric'):break
                self.selected=i; self.drag=None; self.marquee=None
                self.refresh()
                self.root.update_idletasks()
                self.prop_canvas.yview_moveto(0)
                w=self.property_fields.get('text' if obj['type']=='text' else 'metric')
                if w is not None:
                    self.root.after_idle(lambda w=w:self.focus_property(w))
                return 'break'
        self.press(e)
        return 'break'

    def motion(self,e):
        if self.draw_kind:
            if self.draw_start is not None:
                x,y=self.point(e)
                self.draft=self.make_shape(self.draw_start,(self._snap(x),self._snap(y)))
                self.refresh(False)
            return
        if self.drag is None:return
        x,y=self.point(e); drag=self.drag; sx,sy=drag['start']; dx=x-sx; dy=y-sy
        if drag['mode']=='marquee':
            self.marquee=((sx,sy),(x,y)); a,c=sorted((sx,x)); b,d=sorted((sy,y))
            self.selection=drag['base']|{i for i,box in enumerate(self.bounds) if box and not self.theme['objects'][i].get('locked') and a<=box[0] and b<=box[1] and c>=box[2] and d>=box[3]}; self.refresh(False); return
        if not drag['saved']:
            if abs(dx)+abs(dy)<0.5:return
            self.checkpoint(); drag['saved']=True
        if drag['mode']=='move':
            if self.snap_grid.get():
                o=next(iter(drag['orig'].values())); dx=self._snap(o['x']+dx)-o['x']; dy=self._snap(o['y']+dy)-o['y']
            for i,o in drag['orig'].items():
                self.theme['objects'][i]=copy.deepcopy(o); self.translate(self.theme['objects'][i],dx,dy)
        else:
            i,o=next(iter(drag['orig'].items())); obj=copy.deepcopy(o); h=drag['handle']; a,b,c,d=drag['box']; x=self._snap(x); y=self._snap(y)
            if h=='p1':obj.update(x=x,y=y)
            elif h=='p2':obj.update(x2=x,y2=y)
            else:
                ax=c if 'w' in h else a; ay=d if 'n' in h else b
                w=max(1,abs(x-ax)); height=max(1,abs(y-ay))
                if obj['type']=='arc' or (obj['type'] in ('rect','ellipse') and o['width']==o['height']) or getattr(e,'state',0)&1:
                    w=height=max(2,min(w,height))
                if obj['type']=='arc':
                    r=max(1,w//2); obj.update(size=r,x=round(ax+(r if x>=ax else -r)),y=round(ay+(r if y>=ay else -r)))
                else:obj.update(width=w,height=height,x=round(ax+(w/2 if x>=ax else -w/2)),y=round(ay+(height/2 if y>=ay else -height/2)))
            self.theme['objects'][i]=obj
        self.refresh(False)

    def focus_property(self,w):
        if w.winfo_exists():
            w.focus_set()
            if not isinstance(w,ttk.Combobox):w.selection_range(0,'end'); w.icursor('end')

    def release(self,e):
        if self.drag is None and self.marquee is None and not self.draw_kind:return
        if self.draw_kind:
            if self.draw_start is None:return
            x,y=self.point(e); end=(self._snap(x),self._snap(y)); a=self.draw_start
            valid=(end!=a if self.draw_kind=='line' else end[0]!=a[0] and end[1]!=a[1])
            if valid:
                o=self.make_shape(a,end)
                self.checkpoint(); self.theme['objects'].append(o); self.selected=len(self.theme['objects'])-1
            self.cancel_draw(); self.refresh(); return
        self.drag=None
        self.marquee=None
        self.refresh()

    def add(self,kind):
        color, track = element_colors(self.theme['background'])
        o={'type':kind,'x':120,'y':120,'size':20,'color':color,'font':FONTS[0],'visible':True,'locked':False}
        self.cancel_draw()
        if kind=='text':
            o['text']='Novo texto'
        if kind=='metric':
            o['metric']=next(iter(METRICS))
        if kind=='image':
            p=filedialog.askopenfilename(filetypes=[('Imagens','*.png *.jpg *.jpeg *.bmp *.webp')])
            if not p:
                return
            try:
                o.update(data=encode_image(p),width=100,height=100,opacity=100)
            except Exception as e:
                messagebox.showerror('Imagem',str(e))
                return
        if kind=='arc':
            o.update(size=110,width=3,start=0,end=359)
        if kind=='bar':
            o.update(width=100,height=8,value=50,track=track)
        if kind=='rect':
            o.update(width=100,height=60,outline=color,fill='#00000000',stroke=2)
        if kind=='ellipse':
            o.update(width=100,height=60,outline=color,fill='#00000000',stroke=2)
        if kind=='line':
            o.update(x=60,y=60,x2=180,y2=180,width=3)
        self.checkpoint()
        self.theme['objects'].append(o)
        self.selected=len(self.theme['objects'])-1
        self.refresh()

    def change(self,k,v):
        o=self.theme['objects'][self.selected]
        self.checkpoint()
        if k=='conditional_enabled' and v and o['type']=='image':o.setdefault('conditional_target','Brilho')
        o[k]=v
        self.refresh()

    def properties(self):
        self.property_fields={}
        for w in self.props.winfo_children():
            w.destroy()
        if self.selected is None:
            ttk.Label(self.props,text='Selecione um elemento.').pack()
            return
        if len(self.selection)>1:
            ttk.Label(self.props,text=f'{len(self.selection)} camadas selecionadas').pack(anchor='w')
            ttk.Label(self.props,text='Use Alinhar camadas ou arraste a seleção.',wraplength=250).pack(anchor='w',pady=8)
            return
        o=self.theme['objects'][self.selected]

        ttk.Label(self.props,text={'line':'LINHA','rect':'RETÂNGULO','ellipse':'ELIPSE','triangle':'TRIÂNGULO','arc':'ARCO','bar':'BARRA','image':'IMAGEM','text':'TEXTO','metric':'INDICADOR'}.get(o['type'],o['type'].upper())).pack(anchor='w')

        flags=ttk.Frame(self.props)
        flags.pack(fill='x',pady=6)
        vis_var=tk.BooleanVar(value=o.get('visible',True))
        lock_var=tk.BooleanVar(value=o.get('locked',False))
        ttk.Checkbutton(flags,text='Visível',variable=vis_var,command=lambda:self.set_flag('visible',vis_var.get())).pack(side='left')
        ttk.Checkbutton(flags,text='Bloqueado',variable=lock_var,command=lambda:self.set_flag('locked',lock_var.get())).pack(side='left',padx=8)

        defaults = FORMAT_DEFAULTS | GLOW_DEFAULTS | CONDITIONAL_DEFAULTS | GAUGE_DEFAULTS | EFFECT_DEFAULTS
        def field(k,label,lo=None,hi=None,choices=None):
            ttk.Label(self.props,text=label).pack(anchor='w',pady=(7,0))
            v=tk.StringVar(value=str(o.get(k,defaults.get(k,''))))
            w=ttk.Combobox(self.props,textvariable=v,values=choices,state='readonly') if choices else ttk.Entry(self.props,textvariable=v)
            w.pack(fill='x')
            self.property_fields[k]=w
            def apply(e=None):
                current=o.get(k,defaults.get(k,''))
                try:
                    if lo is not None:
                        val=max(lo,min(hi,int(float(v.get()))))
                    else:
                        val=v.get()
                except (ValueError, OverflowError):
                    return
                if val!=current and self.selected is not None and self.theme['objects'][self.selected] is o:
                    self.change(k,val)
            w.bind('<<ComboboxSelected>>' if choices else '<Return>',apply)
            if not choices:w.bind('<KP_Enter>',apply)
            w.bind('<FocusOut>',lambda e:apply())

        def color_field(key,label,initial='#ffffff'):
            ttk.Label(self.props,text=label).pack(anchor='w',pady=(7,0))
            row=ttk.Frame(self.props); row.pack(fill='x')
            v=tk.StringVar(value=o.get(key,initial))
            entry=ttk.Entry(row,textvariable=v,width=12); entry.pack(side='left',fill='x',expand=True)
            def apply(event=None):
                import re
                val=v.get().strip()
                if not val.startswith('#'):val='#'+val
                if re.fullmatch(r'#[0-9a-fA-F]{6}',val) or (key=='fill' and val=='#00000000'):
                    if val!=o.get(key,initial) and self.selected is not None and self.theme['objects'][self.selected] is o:
                        self.change(key,val)
                else:
                    v.set(o.get(key,initial))
                return 'break'
            def paste(event=None):
                try:val=self.root.clipboard_get().strip()
                except tk.TclError:return 'break'
                v.set(val); apply(); return 'break'
            def choose():
                c=choose_hex(self.root,o.get(key,initial))
                if c:self.change(key,c)
            entry.bind('<<Paste>>',paste)
            entry.bind('<Control-v>',paste)
            entry.bind('<Control-V>',paste)
            entry.bind('<Shift-Insert>',paste)
            entry.bind('<Return>',apply); entry.bind('<KP_Enter>',apply); entry.bind('<FocusOut>',apply)
            ttk.Button(row,text='Cor',width=4,command=choose).pack(side='right',padx=(3,0))
            if key=='fill':ttk.Button(self.props,text='Sem preenchimento',command=lambda:self.change(key,'#00000000')).pack(fill='x',pady=2)

        field('x','Posição X',0,239)
        field('y','Posição Y',0,239)

        if o['type'] in ('text','metric'):
            field('text','Texto') if o['type']=='text' else field('metric','Variável',choices=list(METRICS))
            if o['type']=='metric':
                field('decimals','Casas decimais',choices=DECIMAL_CHOICES)
                field('unit_mode','Unidade de engenharia',choices=UNIT_CHOICES)
            field('font','Fonte',choices=available_fonts(self.theme.get(EMBEDDED)))
            ttk.Button(self.props, text='Importar fonte…', command=self.import_theme_font).pack(anchor='w', pady=(3, 0))
            field('size','Tamanho',6,90)
        if o['type']=='arc':
            field('size','Raio',5,120); field('width','Espessura',1,20); field('start','Ângulo inicial',0,359); field('end','Ângulo final',0,359)
        if o['type'] in ('image','bar','rect','ellipse','triangle'):
            field('width','Largura',1,240); field('height','Altura',1,240)
        if o['type']=='image':
            field('opacity','Opacidade (%)',0,100)
        if o['type']=='bar':
            if not o.get('gauge_enabled',False):field('value','Valor fixo (%)',0,100)
            color_field('color','Cor da barra','#25d6af')
            color_field('track','Cor do trilho','#444444')
        elif o['type'] in ('rect','ellipse','triangle'):
            field('stroke','Espessura da borda',1,20)
            color_field('outline','Cor da borda','#25d6af')
            color_field('fill','Cor de preenchimento','#00000000')
        elif o['type']=='line':
            field('x2','Linha até X',0,239); field('y2','Linha até Y',0,239); field('width','Espessura',1,20)
            color_field('color','Cor','#25d6af')
        elif o['type']!='image':
            color_field('color','Cor')

        if o['type'] in ('arc','bar'):
            ttk.Separator(self.props).pack(fill='x',pady=10)
            ttk.Label(self.props,text='INDICADOR GRÁFICO',font=('Sans',10,'bold')).pack(anchor='w')
            gv=tk.BooleanVar(value=o.get('gauge_enabled',False))
            ttk.Checkbutton(self.props,text='Vincular a um sensor',variable=gv,
                            command=lambda:self.change('gauge_enabled',gv.get())).pack(anchor='w',pady=4)
            if gv.get():
                field('gauge_metric','Variável de referência',choices=[k for k in METRICS if k not in ('Relógio','Data','Tempo ligado')])
                field('gauge_min','Escala mínima (0% do percurso)')
                field('gauge_max','Escala máxima (100% do percurso)')
                field('gauge_direction','Sentido de preenchimento',choices=BAR_DIRECTIONS if o['type']=='bar' else ARC_DIRECTIONS)
                tv=tk.BooleanVar(value=o.get('gauge_track',True))
                ttk.Checkbutton(self.props,text='Mostrar trilho',variable=tv,command=lambda:self.change('gauge_track',tv.get())).pack(anchor='w',pady=4)
                if o['type']=='arc' and tv.get():color_field('track','Cor do trilho','#444444')
                ttk.Label(self.props,text='Use mínimo < máximo na unidade do sensor (ponto decimal). Fora da escala: limita a 0–100%. Sem leitura ou escala inválida: somente o trilho, se ativado. O sentido normal do arco é horário.',wraplength=240,justify='left').pack(anchor='w',pady=4)

        ttk.Separator(self.props).pack(fill='x',pady=10)
        ttk.Label(self.props,text='BRILHO (GLOW)',font=('Sans',10,'bold')).pack(anchor='w')
        glow_var=tk.BooleanVar(value=o.get('glow_enabled',False))
        ttk.Checkbutton(self.props,text='Ativar brilho',variable=glow_var,
                        command=lambda:self.change('glow_enabled',glow_var.get())).pack(anchor='w',pady=4)
        if glow_var.get():
            field('glow_mode','Tipo de brilho',choices=['Externo','Interno','Ambos'])
            color_field('glow_color','Cor do brilho','#25d6af')
            field('glow_intensity','Intensidade (%)',0,100)
            field('glow_spread','Dispersão (px)',1,30)
            dv=tk.BooleanVar(value=o.get('glow_dynamic',False))
            ttk.Checkbutton(self.props,text='Intensidade vinculada ao sensor',variable=dv,command=lambda:self.change('glow_dynamic',dv.get())).pack(anchor='w',pady=4)
            if dv.get():
                field('glow_metric','Sensor do brilho',choices=list(numeric_examples(METRICS)))
                field('glow_min','Valor inferior do sensor')
                field('glow_at_min','Intensidade no inferior (%)',0,100)
                field('glow_max','Valor superior do sensor')
                field('glow_at_max','Intensidade no superior (%)',0,100)
                ttk.Label(self.props,text='Interpolação linear; sem leitura válida, usa a intensidade fixa.',wraplength=240).pack(anchor='w',pady=4)

        ttk.Separator(self.props).pack(fill='x',pady=10)
        ttk.Label(self.props,text='CORES CONDICIONAIS',font=('Sans',10,'bold')).pack(anchor='w')
        cv=tk.BooleanVar(value=o.get('conditional_enabled',False))
        ttk.Checkbutton(self.props,text='Ativar cor condicional',variable=cv,
                        command=lambda:self.change('conditional_enabled',cv.get())).pack(anchor='w')
        if cv.get():
            field('conditional_metric','Variável de referência',choices=[k for k in METRICS if k not in ('Relógio','Data','Tempo ligado')])
            field('conditional_mode','Transição',choices=['Degradê','Faixas'])
            targets=['Brilho'] if o['type']=='image' else ['Cor e brilho','Cor','Brilho']
            if o['type'] in ('rect','ellipse','triangle'):targets.append('Preenchimento')
            field('conditional_target','Aplicar em',choices=targets)
            for key,label in [('low','Ponto inferior'),('mid','Ponto intermediário'),('high','Ponto superior')]:
                field('conditional_'+key,label+' (valor na unidade do sensor)')
                color_field('conditional_color_'+key,'Cor '+label.lower(),CONDITIONAL_DEFAULTS['conditional_color_'+key])
            ttk.Label(self.props,text='Limites crescentes. Faixas: abaixo do intermediário; do intermediário até antes do superior; a partir do superior. Sem leitura válida ou limites inválidos: cor original. Ative o Glow para colorir o brilho.',wraplength=240).pack(anchor='w',pady=4)

        ttk.Separator(self.props).pack(fill='x',pady=10)
        ttk.Label(self.props,text='INTERMITÊNCIA',font=('Sans',10,'bold')).pack(anchor='w')
        bv=tk.BooleanVar(value=o.get('blink_enabled',False))
        ttk.Checkbutton(self.props,text='Ativar intermitência condicional',variable=bv,command=lambda:self.change('blink_enabled',bv.get())).pack(anchor='w')
        if bv.get():
            field('blink_metric','Sensor de referência',choices=list(numeric_examples(METRICS)))
            field('blink_condition','Condição',choices=CONDITIONS)
            field('blink_threshold','Limite (unidade do sensor)')
            field('blink_hz','Frequência (0.2–2 Hz)',choices=['0.2','0.5','1','1.5','2'])
            ttk.Label(self.props,text='Pisca a camada inteira com 50% de tempo visível. Sem leitura válida: permanece visível. PNG exporta a fase visível.',wraplength=240).pack(anchor='w',pady=4)

        help_text=(
            'Enter ou sair do campo aplica a edição.\n'
            'Setas movem o objeto. Shift+setas move 10 px.\n'
            'Objetos bloqueados não podem ser arrastados.'
        )
        ttk.Label(self.props,text=help_text,wraplength=240,justify='left').pack(pady=8)

    def set_flag(self,key,value):
        self.checkpoint()
        self.theme['objects'][self.selected][key]=value
        self.refresh()

    def bg(self):
        c=choose_hex(self.root,self.theme['background'])
        if c:
            self.checkpoint()
            self.theme['background']=c
            self.refresh()

    def move(self,n):
        if len(self.selection)!=1:return
        i=self.selected
        if i is not None and 0<=i+n<len(self.theme['objects']):
            self.checkpoint()
            a=self.theme['objects']
            a[i],a[i+n]=a[i+n],a[i]
            self.selected=i+n
            self.refresh()

    def duplicate(self):
        if len(self.selection)!=1:return
        if self.selected is not None:
            self.checkpoint()
            o=copy.deepcopy(self.theme['objects'][self.selected])
            if o['type']=='line':
                o['x']=min(239,o['x']+8); o['y']=min(239,o['y']+8)
                o['x2']=min(239,o.get('x2',180)+8); o['y2']=min(239,o.get('y2',180)+8)
            else:
                o['x']=min(239,o['x']+8); o['y']=min(239,o['y']+8)
            self.theme['objects'].append(o)
            self.selected=len(self.theme['objects'])-1
            self.refresh()

    def delete(self):
        ids=[i for i in self.selection if not self.theme['objects'][i].get('locked')]
        if ids:
            self.checkpoint()
            for i in sorted(ids,reverse=True):self.theme['objects'].pop(i)
            self.selected=None; self.refresh()

    def center_x(self):
        if len(self.selection)!=1:return
        if self.selected is None:
            return
        self.checkpoint()
        self._center_x_no_checkpoint()
        self.refresh()

    def center_y(self):
        if len(self.selection)!=1:return
        if self.selected is None:
            return
        self.checkpoint()
        self._center_y_no_checkpoint()
        self.refresh()

    def _center_x_no_checkpoint(self):
        o=self.theme['objects'][self.selected]
        if o['type']=='line':
            dx=120-((o['x']+o.get('x2',180))/2)
            o['x']=max(0,min(239,round(o['x']+dx)))
            o['x2']=max(0,min(239,round(o.get('x2',180)+dx)))
        else:
            o['x']=120

    def _center_y_no_checkpoint(self):
        o=self.theme['objects'][self.selected]
        if o['type']=='line':
            dy=120-((o['y']+o.get('y2',180))/2)
            o['y']=max(0,min(239,round(o['y']+dy)))
            o['y2']=max(0,min(239,round(o.get('y2',180)+dy)))
        else:
            o['y']=120

    def center_both(self):
        if len(self.selection)!=1:return
        if self.selected is None:
            return
        self.checkpoint()
        self._center_x_no_checkpoint()
        self._center_y_no_checkpoint()
        self.refresh()

    def toggle_visible_selected(self):
        if len(self.selection)!=1:return
        if self.selected is None:
            return
        self.checkpoint()
        o=self.theme['objects'][self.selected]
        o['visible']=not o.get('visible',True)
        self.refresh()

    def toggle_lock_selected(self):
        if len(self.selection)!=1:return
        if self.selected is None:
            return
        self.checkpoint()
        o=self.theme['objects'][self.selected]
        o['locked']=not o.get('locked',False)
        self.refresh()

    def new(self):
        if messagebox.askyesno('Novo','Criar novo tema? Alterações não salvas serão descartadas.'):
            self.checkpoint()
            self.theme=default()
            self.path=None
            self.selected=None
            self.show_grid.set(self.theme.get('show_grid',False))
            self.snap_grid.set(self.theme.get('snap_grid',False))
            self.refresh()

    @staticmethod
    def read_theme(path):
        return read_theme(Path(path))

    def open(self):
        path = filedialog.askopenfilename(initialdir=ROOT / 'temas',
                                          filetypes=[('Tema Stellar','*.json')])
        if path:
            self.open_path(path)

    def open_path(self, path):
        try:
            theme = self.read_theme(path)
            library = ThemeLibrary(ROOT)
            return self.open_document(theme, None if library.protected(path) else path)
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            messagebox.showerror('Tema inválido', str(error))
            return False

    def open_document(self, theme, path=None):
        render(theme)
        if not messagebox.askyesno('Abrir', 'Substituir o tema atual? Salve antes se necessário.'):
            return False
        self.checkpoint()
        self.theme = theme
        self._normalize_theme()
        self.path = str(path) if path is not None else None
        self.selected = None
        self.show_grid.set(self.theme.get('show_grid', False))
        self.snap_grid.set(self.theme.get('snap_grid', False))
        self.refresh()
        return True

    def import_theme_font(self):
        filename = filedialog.askopenfilename(
            parent=self.root, title='Importar fonte', filetypes=[('Fonte TrueType ou OpenType', '*.ttf *.otf')],
        )
        if not filename:
            return
        try:
            name = import_font(Path(filename), embedded=self.theme.get(EMBEDDED))
            self.change('font', name)
            self.status.configure(text='Fonte importada: ' + name)
        except (OSError, ValueError) as error:
            messagebox.showerror('Importar fonte', str(error), parent=self.root)

    def save(self,as_new=False):
        try:
            library = ThemeLibrary(ROOT)
            if as_new or not self.path or library.protected(self.path):
                library.personal.mkdir(parents=True, exist_ok=True)
                path = filedialog.asksaveasfilename(initialdir=library.personal, defaultextension='.json',
                                                    filetypes=[('Tema Stellar', '*.json')])
            else:
                path = self.path
            if path:
                if library.protected(path):
                    raise ValueError('Tema oficial protegido. Salve uma cópia em Meus temas.')
                self.theme['show_grid']=self.show_grid.get()
                self.theme['snap_grid']=self.snap_grid.get()
                self.theme['version']=2
                atomic_save(path, json.dumps(portable_theme(self.theme), ensure_ascii=False, indent=2).encode())
                self.path = path
                self.document_name.configure(text=Path(path).name)
                self.status.configure(text='Tema salvo: ' + path)
        except (OSError, ValueError, TypeError, KeyError) as error:
            messagebox.showerror('Salvar', str(error))

    def show_visor_programming(self):
        self.show_page('Visor')
        self.visor_tabs.select(0)

    def show_frame_preview(self):
        self.show_page('Visor')
        self.visor_tabs.select(self.frame_window)

    def build_frame_preview(self, window):
        self.frame_window = window
        body = ttk.Frame(window, padding=12)
        body.pack(fill='both', expand=True)
        display = ttk.Label(body)
        display.pack()
        status = ttk.Label(body, wraplength=340)
        status.pack(pady=6)
        actions = ttk.Frame(body)
        actions.pack()
        packet = None

        def render_current_frame():
            elapsed = time.monotonic() - self.anim_start
            image, _ = render(self.theme, self.current_metrics(), elapsed)
            return image

        def capture():
            nonlocal packet
            try:
                _, captured = simulate_send(render_current_frame())
                _, pixels = decode(captured)
                photo = ImageTk.PhotoImage(preview(pixels), master=window)
            except Exception as error:
                messagebox.showerror('Prévia RGB565', str(error), parent=window)
                return
            display.configure(image=photo)
            display.image = photo
            packet = captured
            export_button.state(['!disabled'])
            if self.frame_usb_results is None and self.frame_stream_stop is None:
                usb_button.state(['!disabled'])
                save_usb_button.state(['!disabled'])
            if self.frame_stream_stop is None and self.frame_usb_results is None:
                status.configure(text='Quadro capturado · prévia RGB565')

        def export_packet():
            captured = packet
            if captured is None:
                return
            path = filedialog.asksaveasfilename(
                parent=window, defaultextension='.stf', filetypes=[('Quadro STF1', '*.stf')],
            )
            if not path:
                return
            try:
                atomic_save(path, captured)
            except OSError as error:
                messagebox.showerror('Exportar quadro', str(error), parent=window)
                return
            self.status.configure(text='Quadro STF1 exportado: ' + path)

        def poll_usb():
            try:
                message = self.frame_usb_results.get_nowait()
            except Empty:
                window.after(100, poll_usb)
                return
            self.frame_usb_results = None
            status.configure(text=message)
            usb_button.state(['!disabled'])
            save_usb_button.state(['!disabled'])
            stream_button.state(['!disabled'])

        def send_usb(save=False):
            if self.visor_program.sending:
                status.configure(text='Aguarde o envio da programação do visor.')
                return
            captured = packet
            if captured is None or self.frame_usb_results is not None or self.frame_stream_stop is not None:
                return
            results = SimpleQueue()
            self.frame_usb_results = results
            usb_button.state(['disabled'])
            save_usb_button.state(['disabled'])
            stream_button.state(['disabled'])
            status.configure(text='Consultando receptor STF1 por USB…')

            def worker():
                try:
                    if save:
                        sequence = send_to_approved_device(captured, save=True)
                        results.put(f'Quadro offline salvo no ESP32 · ACK {sequence}')
                    else:
                        sequence = send_to_approved_device(captured)
                        results.put(f'ACK {sequence} recebido do ESP32')
                except (ImportError, OSError, RuntimeError, ValueError) as error:
                    results.put(f'Envio interrompido: {error}')

            Thread(target=worker, daemon=True).start()
            poll_usb()

        def stream_usb():
            if self.visor_program.sending:
                status.configure(text='Aguarde o envio da programação do visor.')
                return
            if self.frame_usb_results is not None or self.frame_stream_stop is not None:
                return
            stop = Event()
            self.frame_stream_stop = stop
            frames = SimpleQueue()
            results = SimpleQueue()
            capture_error = None
            usb_button.state(['disabled'])
            save_usb_button.state(['disabled'])
            stream_button.configure(text='Parar contínuo', command=stop_stream)
            status.configure(text='Iniciando envio contínuo…')

            def next_image():
                results.put(('capture', None))
                while not stop.is_set():
                    try:
                        return frames.get(timeout=0.1)
                    except Empty:
                        continue
                return None

            def worker():
                message = 'Envio contínuo encerrado.'
                try:
                    reconnecting_stream(
                        next_image,
                        lambda sequence: results.put(('ack', sequence)),
                        lambda: results.put(('wait', None)),
                        stop,
                    )
                except (ImportError, OSError, RuntimeError, ValueError) as error:
                    message = f'Envio contínuo interrompido: {error}'
                results.put(('done', message))

            def supply_frame():
                nonlocal capture_error
                if stop.is_set() or self.frame_stream_stop is not stop:
                    return
                try:
                    frames.put(render_current_frame())
                except Exception as error:
                    capture_error = str(error)
                    stop.set()

            def poll_stream():
                try:
                    event, result = results.get_nowait()
                except Empty:
                    window.after(100, poll_stream)
                    return
                if event != 'done':
                    if not stop.is_set():
                        if event == 'capture':
                            supply_frame()
                        elif event == 'ack':
                            status.configure(text=f'Contínuo · ACK {result} recebido')
                        elif event == 'wait':
                            status.configure(text='Aguardando reconexão do ESP32 aprovado…')
                    window.after(100, poll_stream)
                    return
                self.frame_stream_stop = None
                status.configure(text=capture_error or result)
                stream_button.configure(text='Iniciar contínuo', command=stream_usb)
                stream_button.state(['!disabled'])
                if packet is not None:
                    usb_button.state(['!disabled'])
                    save_usb_button.state(['!disabled'])

            Thread(target=worker, daemon=True).start()
            poll_stream()

        def stop_stream():
            if self.frame_stream_stop is not None:
                self.frame_stream_stop.set()
                stream_button.state(['disabled'])
                status.configure(text='Encerrando envio contínuo…')

        ttk.Button(actions, text='Atualizar quadro', command=capture).pack(side='left', padx=4)
        export_button = ttk.Button(actions, text='Exportar STF1', command=export_packet)
        export_button.pack(side='left', padx=4)
        export_button.state(['disabled'])
        usb_button = ttk.Button(actions, text='Enviar por USB', command=send_usb)
        usb_button.pack(side='left', padx=4)
        usb_button.state(['disabled'])
        stream_button = ttk.Button(actions, text='Iniciar contínuo', command=stream_usb)
        stream_button.pack(side='left', padx=4)
        save_usb_button = ttk.Button(body, text='Salvar quadro offline no visor',
                                     command=lambda: send_usb(save=True))
        save_usb_button.pack(pady=(6, 0))
        save_usb_button.state(['disabled'])
        self.capture_visor_frame = capture
        capture()

    def export(self):
        p=filedialog.asksaveasfilename(defaultextension='.png',filetypes=[('PNG','*.png')])
        if p:
            try:
                b=io.BytesIO(); render(self.theme,self.current_metrics())[0].save(b,format='PNG'); atomic_save(p,b.getvalue())
                self.status.configure(text='PNG exportado: '+p)
            except Exception as e:
                messagebox.showerror('Exportar',str(e))

if __name__=='__main__':
    root=tk.Tk(); Studio(root); root.mainloop()
