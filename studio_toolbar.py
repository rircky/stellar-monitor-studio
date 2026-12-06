"""Barras compactas de comandos para o painel de camadas."""
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw, ImageTk


def toolbar(parent, title, tools):
    ttk.Label(parent, text=title, style='Muted.TLabel').pack(anchor='w', pady=(9, 4))
    row = ttk.Frame(parent)
    row.pack(fill='x')
    for column in range(5):
        row.columnconfigure(column, weight=1, uniform='tool')

    for index, (glyph, label, command) in enumerate(tools):
        button = ttk.Button(row, text=glyph, command=command, style='LayerTool.TButton', width=2)
        button.grid(row=index // 5, column=index % 5, sticky='ew', padx=1, pady=1)
        tooltip(button, label)
    return row


def color_tool(button, color):
    graphic = getattr(button, 'toolbar_graphic', None)
    if graphic is None:
        symbol = button.cget('text')
        if symbol not in ('⬭', '⛨'):
            return
        graphic = button.toolbar_graphic = symbol
    image = Image.new('RGBA', (48, 48))
    paint = ImageDraw.Draw(image)
    if graphic == '⬭':
        paint.ellipse((6, 12, 42, 36), outline=color, width=4)
    else:
        paint.arc((15, 6, 33, 27), 180, 360, fill=color, width=4)
        paint.rectangle((10, 19, 38, 42), outline=color, width=4)
    button.toolbar_image = ImageTk.PhotoImage(image.resize((16, 16), Image.Resampling.LANCZOS), master=button)
    button.configure(image=button.toolbar_image, text='', width=2)


def tooltip(button, label):
    job = None
    tip = None

    def show():
        nonlocal job, tip
        job = None
        tip = tk.Toplevel(button)
        tip.wm_overrideredirect(True)
        tip.wm_geometry(f'+{button.winfo_rootx()}+{button.winfo_rooty() + button.winfo_height() + 4}')
        ttk.Label(tip, text=label, style='Status.TLabel').pack()

    def hide(_event=None):
        nonlocal job, tip
        if job is not None:
            button.after_cancel(job)
            job = None
        if tip is not None:
            tip.destroy()
            tip = None

    def schedule(event):
        nonlocal job
        hide(event)
        job = button.after(450, show)

    for event in ('<Enter>', '<FocusIn>'):
        button.bind(event, schedule, add='+')
    for event in ('<Leave>', '<FocusOut>', '<ButtonPress>', '<Destroy>', '<Unmap>'):
        button.bind(event, hide, add='+')
