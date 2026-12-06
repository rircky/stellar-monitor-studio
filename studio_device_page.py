"""Diagnóstico atual e validação de backups, sem abrir a porta serial."""
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from backups import history, service_state
from devices import discover, eligible_devices, esptool_python, register_device, report
from hardware_config import registered_alias
from recovery import recovery_report
from visor_service import status as visor_status


class DevicePage:
    def __init__(self, studio, parent):
        self.studio = studio
        self.folder = None
        panel = ttk.Frame(parent, padding=14)
        panel.pack(fill='both', expand=True)
        bar = ttk.Frame(panel)
        bar.pack(fill='x', pady=(0, 9))
        self.summary = ttk.Label(bar, style='Section.TLabel')
        self.summary.pack(side='left')
        ttk.Button(bar, text='Copiar relatório', command=self.copy).pack(side='right')
        ttk.Button(bar, text='Atualizar', command=self.refresh).pack(side='right', padx=6)
        self.tabs = ttk.Notebook(panel)
        self.tabs.pack(fill='both', expand=True)
        diag, readings, backups = (ttk.Frame(self.tabs, padding=10) for _ in range(3))
        for tab, title in ((diag, 'Conexão'), (readings, 'Sensores'), (backups, 'Backups e recuperação')):
            self.tabs.add(tab, text=title)
        registration = ttk.Frame(diag)
        registration.pack(fill='x', pady=(0, 8))
        self.device_choice = ttk.Combobox(registration, state='readonly')
        self.device_choice.pack(side='left', fill='x', expand=True)
        ttk.Button(registration, text='Cadastrar ESP32', command=self.register).pack(side='left', padx=(6, 0))
        self.connection = self.text(diag)
        self.readings = self.text(readings)
        row = ttk.Frame(backups)
        row.pack(fill='x', pady=(0, 8))
        self.folder_choice = ttk.Combobox(row, state='readonly')
        self.folder_choice.pack(side='left', fill='x', expand=True)
        self.folder_choice.bind('<<ComboboxSelected>>', self.choose_folder)
        ttk.Button(row, text='Abrir pasta…', command=self.open_folder).pack(side='left', padx=6)
        ttk.Button(row, text='Verificar e preparar recuperação', command=self.verify).pack(side='left')
        self.recovery = self.text(backups)
        self.put(self.recovery, 'Selecione um backup existente para verificar a integridade e preparar a recuperação.')
        self.tabs.bind('<<NotebookTabChanged>>', lambda _: self.update_readings())
        self.refresh_history()

    @staticmethod
    def text(parent):
        area = ttk.Frame(parent)
        area.pack(fill='both', expand=True)
        widget = tk.Text(area, wrap='word', borderwidth=0, padx=10, pady=10)
        bar = ttk.Scrollbar(area, orient='vertical', command=widget.yview)
        widget.configure(yscrollcommand=bar.set, state='disabled')
        bar.pack(side='right', fill='y')
        widget.pack(side='left', fill='both', expand=True)
        return widget

    @staticmethod
    def put(widget, content):
        widget.configure(state='normal')
        widget.delete('1.0', 'end')
        widget.insert('1.0', content)
        widget.configure(state='disabled')

    def refresh(self):
        devices = discover()
        candidates = eligible_devices(devices)
        self.device_choice.configure(values=tuple(device.alias for device in candidates))
        try:
            alias = registered_alias()
        except (OSError, ValueError):
            alias = None
        if self.device_choice.get() not in {device.alias for device in candidates}:
            self.device_choice.set(alias or (candidates[0].alias if len(candidates) == 1 else ''))
        connected = any(device.alias == alias and device.accessible for device in candidates)
        try:
            service = visor_status()
        except (OSError, RuntimeError):
            service = 'indisponível'
        state = {'active': 'ativo', 'inactive': 'inativo', 'failed': 'com falha'}.get(service, service)
        self.summary.configure(text=f'USB: {"disponível" if connected else "aguardando visor"}  ·  Serviço: {state}')
        self.put(self.connection, report(devices, esptool_python()))
        self.refresh_history()
        self.update_readings()

    def register(self):
        alias = self.device_choice.get()
        if not messagebox.askyesno(
            'Cadastrar ESP32', 'Confirme que o dispositivo escolhido é o visor Stellar da sua BC250.',
            parent=self.studio.root,
        ):
            return
        try:
            register_device(alias)
        except (OSError, ValueError) as error:
            messagebox.showerror('Cadastrar ESP32', str(error), parent=self.studio.root)
            return
        self.refresh()

    def update_readings(self):
        if self.tabs.index(self.tabs.select()) != 1:
            return
        self.studio.sample_sensors()
        self.put(self.readings, '\n'.join(
            f'{key}  ·  {value.display()}\n{value.quality}  ·  {value.source}'
            for key, value in self.studio.readings.items()
        ))

    def refresh_history(self):
        folders = [str(folder) for folder in history()]
        if self.folder and str(self.folder) not in folders:
            folders.insert(0, str(self.folder))
        self.folder_choice.configure(values=folders)
        if not self.folder and folders:
            self.folder = Path(folders[0])
        if self.folder:
            self.folder_choice.set(str(self.folder))

    def choose_folder(self, _event=None):
        if self.folder_choice.get():
            self.folder = Path(self.folder_choice.get())

    def open_folder(self):
        selected = filedialog.askdirectory(parent=self.studio.root, title='Selecionar backup do ESP32')
        if selected:
            self.folder = Path(selected)
            self.refresh_history()
            self.verify()

    def verify(self):
        details = recovery_report(self.folder, discover(), esptool_python(), service_state())
        self.put(self.recovery, details)

    def copy(self):
        panel = (self.connection, self.readings, self.recovery)[self.tabs.index(self.tabs.select())]
        self.studio.root.clipboard_clear()
        self.studio.root.clipboard_append(panel.get('1.0', 'end-1c'))
