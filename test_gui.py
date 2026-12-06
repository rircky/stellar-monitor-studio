import tkinter as tk
from types import SimpleNamespace
from studio import Studio, render

root=tk.Tk()
app=Studio(root)
root.update()
root.geometry('1100x720')
root.update()

assert render(app.theme)[0].size==(240,240)

# Add shapes
for kind in ('rect','ellipse','line'):
    app.add(kind)
    root.update()
assert any(o['type']=='rect' for o in app.theme['objects'])
assert any(o['type']=='ellipse' for o in app.theme['objects'])
assert any(o['type']=='line' for o in app.theme['objects'])

# Zoom and undo/redo
old_zoom=app.zoom
app.set_zoom(1.5)
assert abs(app.zoom-1.5)<1e-9
app.undo()
app.redo()

# Keyboard move
app.selected=0
x0=app.theme['objects'][0]['x']
app.nudge(1,0)
assert app.theme['objects'][0]['x']==x0+1
app.undo()
assert app.theme['objects'][0]['x']==x0

# Visibility / lock toggles
app.selected=0
vis=app.theme['objects'][0]['visible']
app.toggle_visible_selected()
assert app.theme['objects'][0]['visible']!=vis
app.undo()
assert app.theme['objects'][0]['visible']==vis

locked=app.theme['objects'][0]['locked']
app.toggle_lock_selected()
assert app.theme['objects'][0]['locked']!=locked
app.undo()
assert app.theme['objects'][0]['locked']==locked

# Grid flags
app.show_grid.set(True)
app.toggle_grid()
assert app.theme['show_grid'] is True
app.snap_grid.set(True)
app.toggle_snap()
assert app.theme['snap_grid'] is True

# Delete / redo
count=len(app.theme['objects'])
app.selected=len(app.theme['objects'])-1
app.delete()
assert len(app.theme['objects'])==count-1
app.undo()
assert len(app.theme['objects'])==count
app.redo()
assert len(app.theme['objects'])==count-1

root.destroy()
print('GUI tests passed')
root=tk.Tk(); app=Studio(root); root.update()
for z in (0.5,2,3):
    app.set_zoom(z); root.update()
    def ev(x,y):
        return SimpleNamespace(x=app.origin[0]+x*app.scale-app.canvas.canvasx(0),y=app.origin[1]+y*app.scale-app.canvas.canvasy(0))
    for k in ('line','rect','square','ellipse','circle','triangle','arc','bar'):
        n=len(app.theme['objects']); app.start_draw(k); app.press(ev(40,50)); app.motion(ev(160,130)); assert app.draft is not None and len(app.theme['objects'])==n; app.release(ev(160,130)); assert len(app.theme['objects'])==n+1; assert app.draw_kind is None; app.undo(); assert len(app.theme['objects'])==n
    app.start_draw('line'); app.press(ev(10,10)); app.motion(ev(100,100)); app.cancel_draw(); assert app.draft is None
root.destroy(); print('Drawing tests passed')
root=tk.Tk(); app=Studio(root); root.update()
app.theme['objects']=[]; app.selected=None; app.refresh()
for x,y in [(40,40),(100,100),(160,160)]:
 app.start_draw('rect'); app.press(ev(x,y)); app.motion(ev(x+20,y+30)); app.release(ev(x+20,y+30))
app.press(ev(10,10)); app.motion(ev(195,200)); app.release(ev(195,200)); assert app.selection=={0,1,2}
app.align('left'); assert len({b[0] for b in app.bounds})==1
app.undo(); assert len({b[0] for b in app.bounds})==3
app.selected=0; app.refresh(); a,b,c,d=app.bounds[0]; app.press(ev(c,d)); app.motion(ev(c+20,d+10)); app.release(ev(c+20,d+10)); assert app.theme['objects'][0]['width']==40
app.undo(); assert app.theme['objects'][0]['width']==20
app.start_draw('line'); app.press(ev(30,180)); app.motion(ev(80,200)); app.release(ev(80,200)); app.press(ev(80,200)); app.motion(ev(100,210)); app.release(ev(100,210)); assert app.theme['objects'][-1]['x2']==100
root.destroy(); print('Selection, alignment and resize tests passed')
root=tk.Tk(); app=Studio(root); root.update(); app.selected=0; app.refresh(); root.update()
def entries(w):
    return [x for c in w.winfo_children() for x in ([c] if isinstance(c, __import__('tkinter').ttk.Entry) else entries(c))]
e=next(x for x in entries(app.props) if x.get()=='#25d6af'); root.clipboard_clear(); root.clipboard_append('#ff0000'); e.event_generate('<<Paste>>'); root.update(); assert app.theme['objects'][0]['color']=='#ff0000'
e=next(x for x in entries(app.props) if x.get()=='120'); e.focus_force(); root.update(); e.delete(0,'end'); e.insert(0,'110'); e.event_generate('<KP_Enter>'); root.update(); assert app.theme['objects'][0]['x']==110
app.add('line'); root.update(); assert len([i for i in app.canvas.find_all() if app.canvas.type(i)=='rectangle'])==2
root.destroy(); print('Color paste, keypad Enter and line overlay tests passed')
root=tk.Tk(); root.update()
from studio import choose_hex
from tkinter import ttk
def exercise_dialog():
    win=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
    e=next(x for x in entries(win)); e.focus_force(); e.selection_clear(); e.icursor('end')
    root.clipboard_clear(); root.clipboard_append('#2530af'); e.event_generate('<<Paste>>'); assert e.get()=='#2530af',e.get()
    e.event_generate('<KP_Enter>')
root.after(150,exercise_dialog)
assert choose_hex(root,'#25d6af')=='#2530af'
root.destroy(); print('Color dialog replacement test passed')
root=tk.Tk(); app=Studio(root); root.update()
app.canvas.focus_force(); app.edit_text_at_point(ev(120,43)); app.release(ev(120,43)); root.update()
assert app.selection=={0}
e=app.property_fields['text']; assert e.get()=='AMD BC250'; assert e.selection_present(); assert root.focus_get()==e
e.delete(0,'end'); e.insert(0,'Novo título'); e.event_generate('<Return>'); root.update(); assert app.theme['objects'][0]['text']=='Novo título'
app.edit_text_at_point(ev(120,91)); app.release(ev(120,91)); root.update(); assert app.selection=={1}; assert root.focus_get()==app.property_fields['metric']
root.destroy(); print('Double click property tests passed')

# Invalid files must not replace the current document; undo restores its path.
import tempfile
from pathlib import Path
from unittest.mock import patch
root=tk.Tk(); app=Studio(root); root.update()
with tempfile.TemporaryDirectory() as directory:
    app.path=str(Path(directory)/'original.json'); original=app.snapshot()
    invalid=Path(directory)/'invalid.json'; invalid.write_text('{"version":2,"objects":[{}]}')
    with patch('studio.filedialog.askopenfilename',return_value=str(invalid)), patch('studio.messagebox.showerror') as error:
        app.open(); assert error.called; assert app.snapshot()==original
    with patch('studio.messagebox.askyesno',return_value=True): app.new()
    assert app.path is None; app.undo(); assert app.snapshot()==original
root.destroy(); print('Document safety tests passed')
root=tk.Tk(); app=Studio(root); root.update()
with patch('studio_device_page.discover', return_value=[]), patch('studio_device_page.esptool_python', return_value=None):
    app.show_diagnostics()
    root.update()
assert app.current_page == 'Dispositivo'
assert app.device_page.tabs.index('current') == 1
assert app.device_page.readings.cget('background') == app.palette['field']
root.destroy(); print('Device page and sensor diagnostics passed')
root=tk.Tk(); app=Studio(root); root.update(); app.add('bar'); root.update()
assert 'gauge_metric' not in app.property_fields
cb=next(w for w in app.props.winfo_children() if isinstance(w,ttk.Checkbutton) and w.cget('text')=='Vincular a um sensor')
cb.invoke(); root.update(); assert app.theme['objects'][-1]['gauge_enabled']; assert 'gauge_metric' in app.property_fields
w=app.property_fields['gauge_metric']; w.set('GPU temperatura'); w.event_generate('<<ComboboxSelected>>'); root.update(); assert app.theme['objects'][-1]['gauge_metric']=='GPU temperatura'
w=app.property_fields['gauge_max']; w.focus_force(); root.update(); w.delete(0,'end'); w.insert(0,'85.5'); w.event_generate('<KP_Enter>'); root.update(); assert app.theme['objects'][-1]['gauge_max']=='85.5'
app.undo(); assert app.theme['objects'][-1].get('gauge_max','100')=='100'
app.redo(); assert app.theme['objects'][-1]['gauge_max']=='85.5'
assert app.canvas.cget('background')==app.palette['canvas']
root.destroy(); print('Dynamic gauge UI tests passed')
root=tk.Tk();app=Studio(root);root.update();app.selected=1;app.refresh()
cb=next(w for w in app.props.winfo_children() if isinstance(w,ttk.Checkbutton) and w.cget('text')=='Ativar brilho');cb.invoke();root.update()
cb=next(w for w in app.props.winfo_children() if isinstance(w,ttk.Checkbutton) and w.cget('text')=='Intensidade vinculada ao sensor');cb.invoke();root.update();assert 'glow_metric' in app.property_fields
cb=next(w for w in app.props.winfo_children() if isinstance(w,ttk.Checkbutton) and w.cget('text')=='Ativar intermitência condicional');cb.invoke();root.update();assert 'blink_threshold' in app.property_fields
app.show_simulator();root.update();assert app.sim_tree.exists('CPU temperatura');app.sim_tree.selection_set('CPU temperatura');root.update()
app.sim_entry.focus_force();root.update();app.sim_entry.delete(0,'end');app.sim_entry.insert(0,'60.125');app.sim_entry.event_generate('<KP_Enter>');root.update();assert app.current_metrics()['CPU temperatura'].value==60.125
assert app.blink_phases(.75)==(True,)
assert app.blink_phases(.25)==(False,)
app.mode.set('Real');app.switch_source();assert app.current_metrics() is app.readings
app.mode.set('Simulado');app.switch_source();assert app.current_metrics()['CPU temperatura'].value==60.125
app.sim_window.destroy();root.destroy();print('Dynamic effects and simulator UI tests passed')
def test_device_backup_page():
    root = tk.Tk()
    app = Studio(root)
    with patch('studio_device_page.discover', return_value=[]), patch('studio_device_page.esptool_python', return_value=None), patch('studio_device_page.history', return_value=[]):
        app.show_page('Dispositivo')
        page = app.device_page
        assert len(page.tabs.tabs()) == 3
        page.tabs.select(2)
        page.verify()
        assert 'NÃO PREPARADO' in page.recovery.get('1.0', 'end')
        page.copy()
        assert 'NÃO PREPARADO' in root.clipboard_get()
    root.destroy()


test_device_backup_page()
print('Backup verification and report actions passed')


def test_rgb565_preview_export():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from frame_protocol import decode, rgb565

    root = tk.Tk()
    app = Studio(root)
    app.show_frame_preview()
    window = app.frame_window
    app.show_frame_preview()
    assert app.frame_window is window
    root.update()
    body = window.winfo_children()[0]
    actions = next(widget for widget in body.winfo_children() if isinstance(widget, ttk.Frame))
    buttons = {button.cget('text'): button for button in actions.winfo_children()}
    with TemporaryDirectory() as tmp:
        destination = Path(tmp) / 'quadro.stf'
        with patch('studio.filedialog.asksaveasfilename', return_value=str(destination)):
            buttons['Exportar STF1'].invoke()
            first = destination.read_bytes()
            original_objects = app.theme['objects']
            app.theme['objects'] = []
            buttons['Exportar STF1'].invoke()
            assert destination.read_bytes() == first
            buttons['Atualizar quadro'].invoke()
            buttons['Exportar STF1'].invoke()
        destination_payload = destination.read_bytes()
        sequence, payload = decode(destination_payload)
        assert sequence == 1
        assert payload == rgb565(render(app.theme, app.current_metrics())[0])
        assert payload != decode(first)[1]
        assert {file.read_bytes() for file in Path(tmp).glob('*.bak')} == {first}
    from time import monotonic, sleep
    with patch('studio.send_to_approved_device', return_value=1) as send:
        buttons['Enviar por USB'].invoke()
        deadline = monotonic() + 3
        while app.frame_usb_results is not None and monotonic() < deadline:
            root.update()
            sleep(0.02)
        assert app.frame_usb_results is None
        assert send.call_args.args[0] == destination_payload
        assert any(isinstance(widget, ttk.Label) and widget.cget('text') == 'ACK 1 recebido do ESP32'
                   for widget in body.winfo_children())
    save_button = next(widget for widget in body.winfo_children()
                       if isinstance(widget, ttk.Button) and 'offline' in widget.cget('text'))
    with patch('studio.send_to_approved_device', return_value=1) as save:
        save_button.invoke()
        deadline = monotonic() + 3
        while app.frame_usb_results is not None and monotonic() < deadline:
            root.update()
            sleep(0.02)
        save.assert_called_once_with(destination_payload, save=True)
        assert app.frame_usb_results is None

    sent = []

    def fake_stream(next_image, on_ack, on_wait, stop):
        while not stop.is_set():
            image = next_image()
            if image is None:
                return
            sent.append(rgb565(image))
            on_ack(len(sent))
            if len(sent) == 1:
                on_wait()
            stop.wait(1)

    with patch('studio.reconnecting_stream', side_effect=fake_stream):
        buttons['Iniciar contínuo'].invoke()
        assert buttons['Enviar por USB'].instate(['disabled'])
        deadline = monotonic() + 4
        while not sent and monotonic() < deadline:
            root.update()
            sleep(0.02)
        app.theme['objects'] = original_objects
        while len(sent) < 2 and monotonic() < deadline:
            root.update()
            sleep(0.02)
        assert len(sent) == 2 and sent[0] != sent[1]
        buttons['Iniciar contínuo'].invoke()
        deadline = monotonic() + 3
        while app.frame_stream_stop is not None and monotonic() < deadline:
            root.update()
            sleep(0.02)
        assert app.frame_stream_stop is None
        assert buttons['Enviar por USB'].instate(['!disabled'])

    app.show_page('Editor')
    app.show_frame_preview()
    assert app.frame_window is window
    root.destroy()


test_rgb565_preview_export()
print('RGB565 preview, frozen capture, export and backup passed')


def test_visor_programming():
    from pathlib import Path
    from shutil import copytree
    from tempfile import TemporaryDirectory
    from time import monotonic, sleep
    from visor_player import Profile, ROOT
    from animation_upload import record_source

    root = tk.Tk()
    app = Studio(root)
    with TemporaryDirectory() as directory:
        previous = Path(directory) / 'previous'
        library = Path(directory) / 'upgrade'
        copytree(ROOT / 'temas', previous / 'temas')
        copytree(ROOT / 'temas', library / 'temas')
        animation = '03-stellar-bc250.gif'
        (previous / 'animes').mkdir()
        clip = previous / 'animes' / animation
        clip.write_bytes((ROOT / 'animes' / animation).read_bytes())
        record_source(previous, clip, '19d50cca')
        Profile('tema_exemplo_indicadores.json', 15, 8).save(previous)
        with (patch('visor_dialog.ROOT', library),
              patch('visor_migration.service_project', return_value=previous),
              patch('visor_dialog.registered_alias', return_value='/dev/serial/by-id/registered-esp32'),
              patch('devices.expected_device'),
              patch('animation_upload.install_for_programming', return_value=('19d50cca', True)) as install,
              patch('visor_service.status', return_value='inactive'),
              patch('visor_service.activate') as activate):
            app.show_visor_programming()
            dialog = app.visor_program
            app.show_visor_programming()
            assert dialog is app.visor_program
            root.update()
            first_preview = dialog.theme_preview.image
            dialog.theme.set('tema_exemplo_glow.json')
            assert dialog.theme_preview.image is not first_preview
            assert '→  Animação local (8 s)' in dialog.sequence.cget('text')
            assert dialog.buttons[0].cget('text') == 'Enviar informações e animação'
            with (patch('visor_dialog.registered_alias', return_value=None),
                  patch('visor_dialog.messagebox.showinfo') as hint,
                  patch.object(dialog, 'show_devices') as show_devices):
                dialog.buttons[0].invoke()
                hint.assert_called_once()
                show_devices.assert_called_once()
                install.assert_not_called()
            dialog.buttons[0].invoke()
            deadline = monotonic() + 2
            while dialog.buttons[0].instate(['disabled']) and monotonic() < deadline:
                root.update()
                sleep(0.02)
            assert dialog.buttons[0].instate(['!disabled'])
            assert 'gravada no ESP32' in dialog.feedback.cget('text')
            install.assert_called_once()
            activate.assert_called_once_with(library)
            profile = Profile.load(library)
            assert profile.theme == 'tema_exemplo_glow.json'
            assert (profile.info_seconds, profile.animation_seconds) == (15, 8)

            def wait_for_send(button):
                deadline = monotonic() + 2
                while button.instate(['disabled']) and monotonic() < deadline:
                    root.update()
                    sleep(0.02)
                assert button.instate(['!disabled'])

            install.reset_mock()
            activate.reset_mock()
            dialog.fps.set('inválido')
            dialog.info_seconds.set('18')
            dialog.info_button.invoke()
            wait_for_send(dialog.info_button)
            assert 'Informações e tempos aplicados.' in dialog.feedback.cget('text')
            assert Profile.load(library).info_seconds == 18
            install.assert_not_called()
            activate.assert_called_once_with(library)

            activate.reset_mock()
            dialog.fps.set('8')
            dialog.info_seconds.set('inválido')
            dialog.animation_button.invoke()
            wait_for_send(dialog.animation_button)
            assert 'animação gravada no ESP32' in dialog.feedback.cget('text')
            install.assert_called_once()
            activate.assert_not_called()
            assert Profile.load(library).info_seconds == 18
    root.destroy()


test_visor_programming()
print('Background display programming, theme selection and service controls passed')


def test_theme_font_import():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from font_library import FONTS_DIR, EMBEDDED
    import json

    root = tk.Tk()
    app = Studio(root)
    app.selected = 0
    app.refresh()
    with TemporaryDirectory() as directory:
        library = Path(directory) / 'fontes'
        font_file = Path(directory) / 'Minha fonte.ttf'
        font_file.write_bytes((FONTS_DIR / 'FiraSans-Italic.ttf').read_bytes())
        with patch('font_library.FONTS_DIR', library):
            with patch('studio.filedialog.askopenfilename', return_value=str(font_file)):
                app.import_theme_font()
            assert app.theme['objects'][0]['font'] == font_file.name
            assert font_file.name in app.property_fields['font'].cget('values')
            theme_file = Path(directory) / 'tema.json'
            with patch('studio.filedialog.asksaveasfilename', return_value=str(theme_file)):
                app.save(True)
            saved = json.loads(theme_file.read_text(encoding='utf-8'))
            assert font_file.name in saved[EMBEDDED]
            app.undo()
            assert app.theme['objects'][0]['font'] != font_file.name
    root.destroy()


test_theme_font_import()
print('Theme font import, portable save and undo passed')


def test_navigation_and_saved_appearance():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from studio_appearance import PALETTES, load_choice

    with TemporaryDirectory() as directory:
        preferences = Path(directory) / 'aparencia.json'
        with patch('studio_appearance.CONFIG', preferences):
            root = tk.Tk()
            app = Studio(root)
            root.update()
            assert app.current_page == 'Editor'
            app.appearance.set('Claro')
            app.change_appearance()
            assert load_choice() == 'Claro'
            assert app.canvas.cget('background') == PALETTES['Claro']['canvas']
            app.navigation['Biblioteca'].invoke()
            assert app.current_page == 'Biblioteca'
            library = app.library_page
            assert len(library.tab.tabs()) == 3
            library.trees['Temas'].selection_set('tema_exemplo_indicadores.json')
            root.update()
            assert library.previews['Temas'].image.width() == 300
            with patch('studio.messagebox.askyesno', return_value=True):
                library.open_theme()
            assert app.current_page == 'Editor' and app.path.endswith('tema_exemplo_indicadores.json')
            app.appearance.set('Escuro')
            app.change_appearance()
            assert load_choice() == 'Escuro'
            root.destroy()


test_navigation_and_saved_appearance()
print('Sidebar navigation, library preview and persistent light/dark appearance passed')


def test_factory_library_in_existing_tabs():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from theme_library import ALL, FACTORY, IMPORTED, PERSONAL

    root = tk.Tk()
    app = Studio(root)
    root.geometry('1080x680')
    with TemporaryDirectory() as directory, patch.dict('os.environ', XDG_DATA_HOME=directory):
        app.show_page('Biblioteca')
        root.update()
        library = app.library_page
        tree = library.trees['Temas']
        assert [library.tab.tab(tab, 'text') for tab in library.tab.tabs()] == ['Temas', 'Animações', 'Fontes']
        library.origin.set(FACTORY)
        assert len(tree.get_children()) == 20
        for key in tree.get_children():
            tree.selection_set(key)
            library.preview('Temas')
            assert library.previews['Temas'].image.width() == 300
            assert tree.item(key, 'image')
            assert library.theme_details.cget('text')
        library.query.set('ocean')
        assert tree.get_children() == ('factory:ocean_glass',)
        library.category.set('Minimalistas')
        assert not tree.get_children()
        library.category.set(ALL)
        library.metric.set('Relógio')
        tree.selection_set('factory:ocean_glass')
        library.preview('Temas')
        assert library.theme_actions[3].instate(['disabled'])
        assert library.theme_actions[4].instate(['disabled'])
        assert library.theme_actions[0].winfo_ismapped()
        library.preview_mode.set('RGB565')
        library.preview('Temas')
        assert library.previews['Temas'].image.width() == 300
        entry = library.selected_theme()
        previous = entry.path.read_bytes()
        with patch('studio.messagebox.askyesno', return_value=True):
            library.open_theme()
        assert app.current_page == 'Editor' and app.path is None
        with (patch('studio.filedialog.asksaveasfilename', return_value=str(entry.path)),
              patch('studio.messagebox.showerror') as rejected):
            app.save()
        rejected.assert_called_once()
        assert entry.path.read_bytes() == previous
        app.show_page('Biblioteca')
        tree.selection_set(entry.key)
        with patch('studio_library_page.simpledialog.askstring', return_value='Minha cópia'):
            library.copy_theme()
        copy = library.selected_theme()
        assert copy.origin == PERSONAL and copy.name == 'Minha cópia'
        exported = Path(directory) / 'Tema externo.json'
        with patch('studio_library_page.filedialog.asksaveasfilename', return_value=str(exported)):
            library.export_theme()
        with patch('studio_library_page.filedialog.askopenfilenames', return_value=[str(exported)]):
            library.import_files('Temas')
        assert library.selected_theme().origin == IMPORTED
        library.use_theme()
        assert app.current_page == 'Visor'
        assert app.visor_program.theme.get().startswith('imported:')
        assert app.visor_program.theme_preview.image
        app.show_page('Biblioteca')
        library.tab.select(1)
        root.update()
        library.trees['Animações'].selection_set('03-stellar-bc250.gif')
        root.update()
        assert library.animation_job is not None
        library.tab.select(2)
        root.update()
        library.trees['Fontes'].selection_set('DejaVuSans.ttf')
        root.update()
        assert library.previews['Fontes'].image.width() == 280
        assert library.animation_job is None
    root.destroy()


test_factory_library_in_existing_tabs()
print('Factory themes, protected editing, applying, import and existing library tabs passed')


def test_layer_toolbars_and_selectors():
    root = tk.Tk()
    app = Studio(root)
    root.update()
    assert app.layers.winfo_rooty() < app.add_toolbar.winfo_rooty() < app.organize_toolbar.winfo_rooty()
    assert app.options_toolbar.winfo_rooty() < app.add_toolbar.winfo_rooty()
    assert app.organize_toolbar.winfo_rooty() < app.align_toolbar.winfo_rooty()
    assert len(app.organize_toolbar.winfo_children()) == 6
    assert not app.layer_scroll.winfo_ismapped()
    app.grid_buttons[0].invoke()
    assert app.show_grid.get() and app.grid_buttons[0].instate(['selected'])
    app.undo()
    assert not app.show_grid.get() and app.grid_buttons[0].instate(['!selected'])
    style = ttk.Style(root)
    assert style.lookup('TMenubutton', 'background', ('active',)) == app.palette['hover']
    assert style.lookup('TMenubutton', 'background', ('pressed',)) == app.palette['selected']
    assert style.lookup('TMenubutton', 'foreground', ('active',)) == app.palette['text']
    app.add_toolbar.winfo_children()[0].invoke()
    assert app.theme['objects'][-1]['type'] == 'text'
    count = len(app.theme['objects'])
    app.organize_toolbar.winfo_children()[2].invoke()
    assert len(app.theme['objects']) == count + 1
    app.organize_toolbar.winfo_children()[4].invoke()
    assert len(app.theme['objects']) == count
    app.theme['objects'] *= 12
    app.refresh()
    root.update()
    assert app.layer_scroll.winfo_ismapped()
    app.theme['objects'] = []
    app.refresh()
    root.update()
    assert not app.layer_scroll.winfo_ismapped()
    root.destroy()


test_layer_toolbars_and_selectors()
print('Layer toolbar order, grid controls and automatic scrollbar passed')


def test_visor_inline_animation_tools():
    from time import monotonic, sleep
    from animation_pack import HEADER

    root = tk.Tk()
    app = Studio(root)
    root.geometry('1080x680')
    package = HEADER.pack(b'SAN1', 120, 120, 2, 0, 0)

    def wait_for_tool(dialog):
        deadline = monotonic() + 2
        while dialog.measure_button.instate(['disabled']) and monotonic() < deadline:
            root.update()
            sleep(0.02)
        assert dialog.measure_button.instate(['!disabled'])

    with (patch('visor_dialog.identify_local_animation', return_value=('03-stellar-bc250.gif', '19d50cca')),
          patch('visor_dialog.pack', return_value=(package, 1250)) as pack):
        app.show_visor_programming()
        root.update()
        dialog = app.visor_program
        assert '03-stellar-bc250.gif' in dialog.local_label.cget('text')
        assert dialog.animation_source.get() == '03-stellar-bc250.gif'
        assert dialog.theme_preview.winfo_ismapped() and dialog.theme_preview.image
        assert dialog.animation_preview.winfo_ismapped() and dialog.animation_preview.image
        assert dialog.animation_preview.winfo_rooty() + dialog.animation_preview.winfo_height() <= root.winfo_rooty() + 680
        assert 'Animação local' in dialog.sequence.cget('text')
        first = dialog.animation_preview.image
        dialog.animation_source.set('01-arcade.gif')
        assert dialog.animation_preview.image is not first
        dialog.fps.set('abc')
        dialog.measure_button.invoke()
        assert '1 a 30 FPS' in dialog.animation_feedback.cget('text')
        pack.assert_not_called()
        dialog.fps.set('10')
        dialog.measure_button.invoke()
        assert dialog.buttons[0].instate(['disabled'])
        wait_for_tool(dialog)
        assert '1.25 s' in dialog.animation_feedback.cget('text')
        assert pack.call_args.args[0].name == '01-arcade.gif'
        assert pack.call_args.kwargs == {'size': 120, 'fps': 10}
        assert not hasattr(dialog, 'install_button')
        assert not any(isinstance(child, tk.Toplevel) for child in root.winfo_children())
        app.visor_tabs.select(app.frame_window)
        root.update()
        assert dialog.animation is None and dialog.animation_job is None
        app.visor_tabs.select(dialog.window)
        root.update()
        assert dialog.animation_job is not None
        app.show_page('Editor')
        root.update()
        assert dialog.animation is None and dialog.animation_job is None
    root.destroy()


test_visor_inline_animation_tools()
print('Inline Visor tools, both previews and animation lifecycle passed')


def test_properties_states_and_contrasting_elements():
    root = tk.Tk()
    app = Studio(root)
    root.update()
    style = ttk.Style(root)
    for mode in ('Escuro', 'Claro'):
        app.palette = __import__('studio_appearance').apply(root, mode)
        for state in ('active', 'pressed'):
            assert style.lookup('TCheckbutton', 'foreground', (state,)) == app.palette['text']
            assert style.lookup('TCheckbutton', 'background', (state,)) in (app.palette['hover'], app.palette['selected'])
            assert style.lookup('TCombobox', 'foreground', ('readonly', state)) == app.palette['text']
    for background, color in (('#f5f5f5', '#000000'), ('#111820', '#ffffff')):
        app.theme['background'] = background
        app.add('text')
        assert app.theme['objects'][-1]['color'] == color
        app.add('metric')
        assert app.theme['objects'][-1]['color'] == color
        app.start_draw('rect')
        shape = app.make_shape((40, 40), (140, 120))
        assert shape['outline'] == color
        app.start_draw('bar')
        bar = app.make_shape((40, 40), (140, 50))
        assert bar['color'] == color and bar['track'] not in (background, color)
    assert app.theme['objects'][-4]['color'] == '#000000'
    root.destroy()


test_properties_states_and_contrasting_elements()
print('Property control contrast and contrasting element colors passed')
