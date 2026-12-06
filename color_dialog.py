"""Seletor hexadecimal do editor."""
import tkinter as tk
from tkinter import ttk

def choose_hex(parent, initial='#ffffff'):
    """Own dialog: all clipboard pastes replace the entire hexadecimal field."""
    import re
    from PIL import ImageColor
    win=tk.Toplevel(parent); win.title('Cor'); win.transient(parent)
    win.resizable(False,False)
    panel=ttk.Frame(win,padding=14); panel.pack(fill='both',expand=True)
    value=tk.StringVar(value=initial if re.fullmatch(r'#[0-9a-fA-F]{6}',initial) else '#ffffff')
    result=[None]; updating=[False]
    ttk.Label(panel,text='Código hexadecimal (#RRGGBB)').pack(anchor='w')
    entry=ttk.Entry(panel,textvariable=value,width=28); entry.pack(fill='x',pady=5)
    preview=tk.Label(panel,height=3); preview.pack(fill='x',pady=5)
    error=ttk.Label(panel,text=''); error.pack(fill='x')
    sliders=[]
    def normalized():
        v=value.get().strip(); v=v if v.startswith('#') else '#'+v
        return v.lower() if re.fullmatch(r'#[0-9a-fA-F]{6}',v) else None
    def changed(*args):
        if updating[0]:return
        c=normalized(); error.configure(text='' if c else 'Informe seis dígitos hexadecimais.')
        if c:
            preview.configure(bg=c); updating[0]=True
            for var,n in zip(sliders,ImageColor.getrgb(c)):var.set(n)
            updating[0]=False
    def slide(*args):
        if updating[0]:return
        value.set('#%02x%02x%02x'%tuple(v.get() for v in sliders))
    for name in ('Vermelho','Verde','Azul'):
        row=ttk.Frame(panel); row.pack(fill='x',pady=2)
        ttk.Label(row,text=name,width=10).pack(side='left')
        var=tk.IntVar(); sliders.append(var)
        tk.Scale(row,from_=0,to=255,orient='horizontal',variable=var,length=220,command=slide).pack(side='left',fill='x',expand=True)
    def paste(event=None):
        try: value.set(win.clipboard_get().strip())
        except tk.TclError:pass
        entry.icursor('end'); return 'break'
    def accept(event=None):
        c=normalized()
        if c:result[0]=c; win.destroy()
        else:entry.focus_set()
        return 'break'
    def select_all(event=None):
        entry.selection_range(0,'end'); return 'break'
    for event in ('<<Paste>>','<Control-v>','<Control-V>','<Shift-Insert>'):entry.bind(event,paste)
    entry.bind('<Control-a>',select_all); entry.bind('<Control-A>',select_all)
    menu=tk.Menu(entry,tearoff=False); menu.add_command(label='Copiar',command=lambda:entry.event_generate('<<Copy>>')); menu.add_command(label='Colar (substituir)',command=paste)
    entry.bind('<Button-3>',lambda e:menu.tk_popup(e.x_root,e.y_root))
    buttons=ttk.Frame(panel); buttons.pack(fill='x',pady=(10,0))
    ttk.Button(buttons,text='OK',command=accept).pack(side='left',expand=True,fill='x')
    ttk.Button(buttons,text='Cancelar',command=win.destroy).pack(side='left',expand=True,fill='x',padx=(5,0))
    win.bind('<Return>',accept); win.bind('<KP_Enter>',accept); win.bind('<Escape>',lambda e:win.destroy())
    value.trace_add('write',changed); changed(); win.grab_set(); entry.focus_set(); entry.selection_range(0,'end'); parent.wait_window(win)
    return result[0]
