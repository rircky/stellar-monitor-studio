"""Bibliotecas e programação do visor no editor."""
from queue import Empty, SimpleQueue
from threading import Thread
from time import monotonic
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageDraw, ImageTk

from animation_pack import CAPACITY, HEADER, SIZES, pack
from hardware_config import registered_alias
from theme import render
from theme_library import ThemeLibrary
from visor_player import (
    ANIMATION_SUFFIXES, Animation, Profile, ROOT, asset, identify_local_animation, library, local_animation_settings,
)
from visor_migration import load_programming
from visor_service import deactivate, send_programming, status


class VisorDialog:
    PREVIEW_SIZE = 160

    def __init__(self, host, usb_busy, show_devices):
        self.window = host
        self.usb_busy = usb_busy
        self.show_devices = show_devices
        self.sending = False
        self.programming_load_failed = False
        try:
            profile = load_programming(ROOT)
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            profile = Profile()
            self.programming_load_failed = True
            messagebox.showwarning('Programação do visor', str(error), parent=self.window)
        panel = ttk.Frame(self.window, padding=14)
        panel.pack(fill='both', expand=True)
        panel.columnconfigure(0, weight=2, uniform='visor')
        panel.columnconfigure(1, weight=3, uniform='visor')
        panel.rowconfigure(1, weight=1)

        self.catalog = ThemeLibrary(ROOT)
        self.theme_keys = ()
        self.theme_label = tk.StringVar()
        self.theme = tk.StringVar(value=profile.theme)
        self.info_seconds = tk.StringVar(value=str(profile.info_seconds))
        self.animation_seconds = tk.StringVar(value=str(profile.animation_seconds))
        self.animation_source = tk.StringVar()
        settings = local_animation_settings(ROOT) if identify_local_animation(ROOT) else None
        size, fps = settings if settings and settings[0] in SIZES else (120, 8)
        self.resolution = tk.StringVar(value=str(size))
        self.fps = tk.StringVar(value=str(fps))
        self.animation = None
        self.animation_job = None
        self.animation_mask = Image.new('L', (240, 240))
        ImageDraw.Draw(self.animation_mask).ellipse((0, 0, 239, 239), fill=255)
        self.sequence = ttk.Label(panel, style='Section.TLabel')
        self.sequence.grid(row=0, column=0, columnspan=2, sticky='ew', pady=(0, 12))

        timing = ttk.LabelFrame(panel, text='Ciclo do visor', padding=12)
        timing.grid(row=1, column=0, sticky='nsew', padx=(0, 10))
        timing.columnconfigure(0, weight=1)
        self.theme_choice = self.stacked_choice(timing, 0, 'Tema das informações', self.theme_label)
        self.theme_choice.bind('<<ComboboxSelected>>', self.choose_theme)
        info_duration = self.stacked_duration(timing, 2, 'Tempo de informações (s)', self.info_seconds)
        animation_duration = self.stacked_duration(timing, 4, 'Tempo de animação local (s)', self.animation_seconds)
        self.program_controls = (self.theme_choice, info_duration, animation_duration)
        self.theme_preview = self.preview_area(timing, 7, 'Prévia do tema · dados simulados')

        local_panel = ttk.LabelFrame(panel, text='Animação local no ESP32', padding=12)
        local_panel.grid(row=1, column=1, sticky='nsew')
        local_panel.columnconfigure(0, weight=1)
        self.local_label = ttk.Label(local_panel, style='Section.TLabel', wraplength=340)
        self.local_label.grid(row=0, column=0, sticky='w', pady=(0, 12))
        self.animation_choice = self.stacked_choice(local_panel, 1, 'Arquivo para medir ou gravar', self.animation_source)
        options = ttk.Frame(local_panel)
        options.grid(row=3, column=0, sticky='w')
        resolution = self.stacked_choice(options, 0, 'Resolução quadrada (px)', self.resolution, tuple(map(str, SIZES)))
        resolution.configure(width=11)
        ttk.Label(options, text='Quadros por segundo').grid(row=0, column=1, sticky='w', padx=(12, 0), pady=(0, 4))
        fps = ttk.Entry(options, textvariable=self.fps, width=10)
        fps.grid(row=1, column=1, sticky='w', padx=(12, 0), pady=(0, 11))

        local_actions = ttk.Frame(local_panel)
        local_actions.grid(row=4, column=0, sticky='w')
        self.measure_button = ttk.Button(local_actions, text='Calcular tamanho', command=self.measure)
        self.measure_button.pack(side='left', padx=(0, 6))
        self.animation_feedback = ttk.Label(local_panel, wraplength=360)
        self.animation_feedback.grid(row=5, column=0, sticky='w', pady=(6, 0))
        self.animation_preview = self.preview_area(local_panel, 7, 'Prévia da animação')
        self.animation_preview.bind('<Map>', self.refresh_animation_preview)
        self.animation_preview.bind('<Unmap>', self.stop_animation_preview)
        self.animation_preview.bind('<Destroy>', self.stop_animation_preview)
        self.animation_inputs = (self.animation_choice, resolution, fps)

        actions = ttk.Frame(panel)
        actions.grid(row=2, column=0, columnspan=2, pady=(10, 0), sticky='ew')
        both_button = ttk.Button(actions, text='Enviar informações e animação',
                                 command=self.start, style='Accent.TButton')
        self.info_button = ttk.Button(actions, text='Enviar só informações',
                                      command=lambda: self.start(send_animation=False))
        self.animation_button = ttk.Button(actions, text='Enviar só animação',
                                           command=lambda: self.start(send_info=False))
        self.buttons = [both_button, self.info_button, self.animation_button]
        for button in self.buttons:
            button.pack(side='left', padx=(0, 6))

        management = ttk.Frame(panel)
        management.grid(row=3, column=0, columnspan=2, pady=(6, 0), sticky='ew')
        for label, action in (
            ('Desativar segundo plano', self.stop), ('Consultar serviço', self.inspect_status),
        ):
            button = ttk.Button(management, text=label, command=action)
            button.pack(side='left', padx=(0, 6))
            self.buttons.append(button)
        self.buttons.append(self.measure_button)
        self.feedback = ttk.Label(panel, wraplength=630)
        self.feedback.grid(row=4, column=0, columnspan=2, sticky='w', pady=(8, 0))
        self.reload()
        self.theme.trace_add('write', self.refresh_theme_preview)
        self.animation_source.trace_add('write', self.animation_selection_changed)
        for value in (self.resolution, self.fps):
            value.trace_add('write', lambda *_: self.animation_feedback.configure(text=''))
        for value in (self.info_seconds, self.animation_seconds):
            value.trace_add('write', self.update_sequence)
        self.update_sequence()

    def update_sequence(self, *_):
        self.sequence.configure(
            text=f'Informações ({self.info_seconds.get()} s)  →  Animação local ({self.animation_seconds.get()} s)  ↻'
        )

    @staticmethod
    def stacked_choice(panel, row, label, variable, values=()):
        ttk.Label(panel, text=label).grid(row=row, column=0, sticky='w', pady=(0, 4))
        choice = ttk.Combobox(panel, textvariable=variable, values=values, state='readonly')
        choice.grid(row=row+1, column=0, sticky='ew', pady=(0, 11))
        return choice

    @staticmethod
    def stacked_duration(panel, row, label, variable):
        ttk.Label(panel, text=label).grid(row=row, column=0, sticky='w', pady=(0, 4))
        entry = ttk.Entry(panel, textvariable=variable, width=10)
        entry.grid(row=row+1, column=0, sticky='w', pady=(0, 11))
        return entry

    @staticmethod
    def preview_area(panel, row, title):
        panel.rowconfigure(row - 1, weight=1)
        area = ttk.Frame(panel)
        area.grid(row=row, column=0, sticky='sw', pady=(8, 0))
        ttk.Label(area, text=title, style='Muted.TLabel').pack(anchor='w', pady=(0, 4))
        image = ttk.Label(area, wraplength=190)
        image.pack(anchor='w')
        return image

    def set_preview(self, label, image):
        photo = ImageTk.PhotoImage(
            image.resize((self.PREVIEW_SIZE, self.PREVIEW_SIZE), Image.Resampling.LANCZOS), master=label
        )
        label.configure(image=photo, text='')
        label.image = photo

    @staticmethod
    def preview_message(label, message):
        label.configure(image='', text=message)
        label.image = None

    def choose_theme(self, _event):
        index = self.theme_choice.current()
        if index >= 0:
            self.theme.set(self.theme_keys[index])

    def refresh_theme_preview(self, *_):
        key = self.theme.get()
        if key in self.theme_keys:
            self.theme_choice.current(self.theme_keys.index(key))
        else:
            self.theme_label.set(key)
        try:
            theme = self.catalog.document(key)
            self.set_preview(self.theme_preview, render(theme, self.catalog.samples if key in self.catalog.factory else None)[0])
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            self.preview_message(self.theme_preview, str(error))

    def stop_animation_preview(self, *_):
        if self.animation_job is not None:
            self.animation_preview.after_cancel(self.animation_job)
            self.animation_job = None
        if self.animation is not None:
            self.animation.close()
            self.animation = None

    def refresh_animation_preview(self, *_):
        self.stop_animation_preview()
        if not self.animation_preview.winfo_ismapped():
            return
        if not self.animation_source.get():
            self.preview_message(self.animation_preview, 'Selecione uma animação')
            return
        try:
            path = asset(ROOT, 'animes', self.animation_source.get(), ANIMATION_SUFFIXES)
            self.animation = Animation(path)
        except (OSError, ValueError) as error:
            self.preview_message(self.animation_preview, str(error))
            return
        started = monotonic()

        def tick():
            self.animation_job = None
            try:
                frame = self.animation.frame(monotonic() - started)
                frame.putalpha(self.animation_mask)
                self.set_preview(self.animation_preview, frame)
            except (OSError, ValueError) as error:
                self.stop_animation_preview()
                self.preview_message(self.animation_preview, str(error))
                return
            self.animation_job = self.animation_preview.after(50, tick)

        tick()

    def animation_selection_changed(self, *_):
        self.animation_feedback.configure(text='')
        self.refresh_animation_preview()

    def reload(self):
        entries = self.catalog.entries()
        self.theme_keys = tuple(entry.key for entry in entries)
        self.theme_choice.configure(values=tuple(f'{entry.name} · {entry.origin}' for entry in entries))
        files = library(ROOT, 'animes', ANIMATION_SUFFIXES)
        self.animation_choice.configure(values=files)
        local = identify_local_animation(ROOT)
        if self.animation_source.get() not in files:
            self.animation_source.set(local[0] if local else (files[0] if files else ''))
        self.local_label.configure(text=f'Registrada: {local[0]}' if local else 'Sem arquivo local registrado no Studio')
        self.refresh_theme_preview()

    def animation_options(self):
        selected = self.animation_source.get()
        if not selected:
            raise ValueError('Selecione uma animação.')
        try:
            resolution, rate = int(self.resolution.get()), int(self.fps.get())
            if resolution not in SIZES or not 1 <= rate <= 30:
                raise ValueError
        except ValueError:
            raise ValueError('Escolha a resolução e uma taxa inteira de 1 a 30 FPS.') from None
        return asset(ROOT, 'animes', selected, ANIMATION_SUFFIXES), resolution, rate

    def measure(self):
        output = self.animation_feedback
        try:
            path, resolution, rate = self.animation_options()
        except ValueError as error:
            output.configure(text=str(error))
            return

        def work():
            data, duration = pack(path, size=resolution, fps=rate)
            count = HEADER.unpack_from(data)[3]
            return (f'{duration / 1000:.2f} s · {count} quadros · '
                    f'{len(data)} de {CAPACITY} bytes ({len(data) / CAPACITY:.1%})')

        self.run_task(work, None, feedback=output, pending='Medindo…', controls=self.animation_inputs)

    def start(self, *, send_info=True, send_animation=True):
        try:
            alias = registered_alias()
        except (OSError, ValueError) as error:
            self.feedback.configure(text=str(error))
            return
        if alias is None:
            messagebox.showinfo('Cadastrar ESP32',
                                'Selecione o visor em Dispositivo → Conexão e clique em Cadastrar ESP32. '
                                'Depois volte a Visor e escolha o que enviar.',
                                parent=self.window)
            self.show_devices()
            return
        if send_info and self.programming_load_failed:
            if not messagebox.askyesno(
                'Programação do visor',
                'Não foi possível recuperar a programação anterior. Salvar esta programação no lugar dela?',
                parent=self.window,
            ):
                return
        try:
            profile = None
            if send_info:
                profile = Profile(self.theme.get(), float(self.info_seconds.get()), float(self.animation_seconds.get()))
            animation, resolution, rate = self.animation_options() if send_animation else (None, None, None)
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            self.feedback.configure(text=str(error))
            return

        def send():
            changed = send_programming(ROOT, profile, animation, size=resolution, fps=rate)
            result = []
            if profile is not None:
                result.append('Informações e tempos aplicados.')
            if animation is not None:
                outcome = 'gravada' if changed else 'já presente'
                result.append(f'{animation.name}: animação {outcome} no ESP32.')
            return ' '.join(result)

        def applied():
            if send_info:
                self.programming_load_failed = False
            self.reload()

        pending = 'Enviando informações e animação…'
        if not send_animation:
            pending = 'Enviando informações e tempos…'
        elif not send_info:
            pending = 'Enviando animação…'
        self.run_task(send, None, pending=pending, controls=(*self.program_controls, *self.animation_inputs),
                      on_success=applied, uses_usb=True)

    def stop(self):
        self.run_task(deactivate, 'Atualização em segundo plano desativada.')

    def inspect_status(self):
        self.run_task(lambda: {
            'active': 'Serviço em execução.',
            'inactive': 'Serviço inativo.',
            'failed': 'Serviço com falha. Consulte o journal do usuário.',
        }.get(status(), 'Serviço indisponível.'), None)

    def run_task(self, action, success, *, feedback=None, pending='Consultando serviço…',
                    controls=(), on_success=None, uses_usb=False):
        feedback = self.feedback if feedback is None else feedback
        if uses_usb and self.usb_busy():
            feedback.configure(text='Encerre o envio em Prévia e teste antes de continuar.')
            return
        self.sending = uses_usb
        results = SimpleQueue()
        locked = (*self.buttons, *controls)
        for widget in locked:
            widget.state(['disabled'])
        feedback.configure(text=pending)

        def worker():
            try:
                result = action()
                results.put((True, success or result))
            except (ImportError, OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError) as error:
                results.put((False, str(error)))

        def poll():
            try:
                succeeded, result = results.get_nowait()
            except Empty:
                self.window.after(100, poll)
                return
            self.sending = False
            for widget in locked:
                widget.state(['!disabled'])
            if succeeded and on_success is not None:
                on_success()
            feedback.configure(text=result)

        Thread(target=worker).start()
        self.window.after(100, poll)
