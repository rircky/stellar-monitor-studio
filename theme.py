"""Modelo, renderização e persistência de temas (sem interface gráfica)."""
import base64
import io
import os
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageColor, ImageOps, ImageFilter, ImageChops

METRICS={
    'CPU temperatura':'46.6 °C','GPU temperatura':'44.0 °C','CPU uso':'32 %','GPU uso':'48 %',
    'RAM':'8.2 GB','Núcleos ativos':'6','SSD temperatura':'39 °C','FPS':'60','Relógio':'19:54','Consumo':'75 W'
}
from sensors import EXAMPLES, Reading
from conditional import styled
from gauge import draw_gauge
from effects import intensity, blink_off
from font_library import EMBEDDED, LEGACY_FONTS, get_font
METRICS.update(EXAMPLES)
FONTS=list(LEGACY_FONTS)
GRID_STEP=20


FORMAT_DEFAULTS = {'decimals':'Original', 'unit_mode':'Completa'}
DECIMAL_CHOICES = ['Original','0','1','2','3']
UNIT_CHOICES = ['Completa','Oculta','Resumida']
SHORT_UNITS = {'°C':'°','°F':'°','RPM':'rpm'}


def format_metric(value, obj):
    """Display-only formatting; retain raw numeric precision until rendering."""
    import re
    if isinstance(value, Reading):
        if value.value is None: return '—'
        if isinstance(value.value, str): return value.display()
        number, unit = value.value, value.unit
        original = value.display().removesuffix(' '+unit) if unit else value.display()
    else:
        match = re.fullmatch(r'([+-]?\d+(?:\.\d+)?)(?:\s+(.+)|([°%].*))?', str(value))
        if not match: return str(value)
        original, unit = match.group(1), match.group(2) or match.group(3) or ''
        number = float(original)
    decimals = str(obj.get('decimals','Original'))
    text = f'{number:.{int(decimals)}f}' if decimals in DECIMAL_CHOICES[1:] else original
    mode = obj.get('unit_mode','Completa')
    if mode == 'Oculta': return text
    if mode == 'Resumida':
        unit = SHORT_UNITS.get(unit,unit)
        return text + unit if unit in ('°','%') else f'{text} {unit}'.strip()
    return f'{text} {unit}'.strip()


def encode_image(path):
    with Image.open(path) as im:
        im.thumbnail((720,720))
        out=io.BytesIO()
        im.convert('RGBA').save(out,format='PNG')
    return base64.b64encode(out.getvalue()).decode()


def element_colors(background):
    """Choose the higher-contrast foreground and a quieter gauge track."""
    rgb = ImageColor.getcolor(background, 'RGB')

    def linear(value):
        value /= 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    luminance = sum(weight * linear(channel) for weight, channel in zip((.2126, .7152, .0722), rgb))
    white_contrast = 1.05 / (luminance + .05)
    black_contrast = (luminance + .05) / .05
    target = 255 if white_contrast >= black_contrast else 0
    color = '#ffffff' if target else '#000000'
    track = '#' + ''.join(f'{round(channel * .70 + target * .30):02x}' for channel in rgb)
    return color, track


def default_obj_visibility(o):
    o.setdefault('visible',True)
    o.setdefault('locked',False)
    return o


def default():
    theme={
        'version':2,
        'background':'#101820',
        'show_grid':False,
        'snap_grid':False,
        'objects':[
            {'type':'text','text':'AMD BC250','x':120,'y':43,'size':17,'color':'#25d6af','font':FONTS[1]},
            {'type':'metric','metric':'CPU temperatura','x':120,'y':91,'size':32,'color':'#ffffff','font':FONTS[1]},
            {'type':'text','text':'CPU','x':120,'y':119,'size':13,'color':'#25d6af','font':FONTS[0]},
            {'type':'metric','metric':'GPU temperatura','x':120,'y':158,'size':32,'color':'#ffffff','font':FONTS[1]},
            {'type':'text','text':'GPU','x':120,'y':186,'size':13,'color':'#25d6af','font':FONTS[0]},
        ]
    }
    for o in theme['objects']:
        default_obj_visibility(o)
    return theme


def font(o, embedded=None):
    return get_font(o.get('font', FONTS[0]), o.get('size', 20), embedded)


def shape_bbox_center(x,y,w,h):
    return (x-w//2,y-h//2,x-w//2+w,y-h//2+h)


def line_bbox(o):
    x1,y1,x2,y2=o['x'],o['y'],o.get('x2',180),o.get('y2',180)
    pad=max(6,o.get('width',3))
    return (min(x1,x2)-pad,min(y1,y2)-pad,max(x1,x2)+pad,max(y1,y2)+pad)


GLOW_DEFAULTS = {'glow_enabled':False, 'glow_color':'#25d6af',
                 'glow_intensity':80, 'glow_spread':12, 'glow_mode':'Externo'}


def apply_glow(canvas, layer, obj):
    """Composite a colored halo from the object's alpha, independent of its color."""
    alpha = layer.getchannel('A')
    strength = max(0, min(100, int(obj.get('glow_intensity',80)))) / 100
    radius = max(1, min(30, int(obj.get('glow_spread',12))))
    mode = obj.get('glow_mode','Externo')
    color = obj.get('glow_color','#25d6af')
    # For outlined geometry, inside/outside refer to the enclosed area,
    # not to the few opaque pixels making up the stroke.
    region = Image.new('L', canvas.size)
    draw = ImageDraw.Draw(region)
    kind = obj['type']; x,y = obj['x'],obj['y']
    geometric = kind in ('arc','rect','ellipse','triangle')
    if kind == 'arc':
        r=obj.get('size',90); draw.ellipse((x-r,y-r,x+r,y+r),fill=255)
    elif geometric:
        a,b,c,d=shape_bbox_center(x,y,obj.get('width',100),obj.get('height',60))
        if kind=='ellipse': draw.ellipse((a,b,c,d),fill=255)
        elif kind=='rect': draw.rectangle((a,b,c,d),fill=255)
        else: draw.polygon([((a+c)//2,b),(c,d),(a,d)],fill=255)
    else:
        region=alpha
    # Expand the source before blurring to make thin strokes visibly luminous.
    source=ImageChops.subtract(region,region.filter(ImageFilter.MinFilter(3))) if geometric and kind != "arc" and obj.get("fill") not in ("",None,"transparent","#00000000") else alpha
    spread=source.filter(ImageFilter.MaxFilter(2*max(1,radius//2)+1))
    halo=spread.filter(ImageFilter.GaussianBlur(radius/2))
    def composite(mask):
        tint=Image.new('RGBA',canvas.size,color)
        tint.putalpha(mask.point(lambda v: round(v*strength)))
        canvas.alpha_composite(tint)
    if mode in ('Externo','Ambos'):
        composite(ImageChops.multiply(halo,ImageChops.invert(region)))
    canvas.alpha_composite(layer)
    if mode in ('Interno','Ambos'):
        if geometric:
            # The halo follows the drawn stroke, but is clipped to the inside.
            # Do not recolor the stroke itself; retain the chosen object color.
            inner=ImageChops.multiply(halo,region)
            if kind=='arc' or obj.get('fill') in ('',None,'transparent','#00000000'):
                inner=ImageChops.multiply(inner,ImageChops.invert(alpha))
        else:
            inner=ImageChops.multiply(alpha,ImageChops.invert(alpha.filter(ImageFilter.GaussianBlur(radius/2))))
        composite(inner)


def render(theme, metrics=None, elapsed=None):
    """Renderiza o tema; dados externos opcionais substituem a simulação."""
    metrics = METRICS if metrics is None else metrics
    embedded = theme.get(EMBEDDED)
    im=Image.new('RGBA',(240,240),theme.get('background','#101820'))
    bounds=[]
    for o in theme.get('objects',[]):
        box=(0,0,0,0)
        if not o.get('visible',True):
            bounds.append(None)
            continue
        o = styled(o, metrics)
        if o.get('glow_enabled',False) and o.get('glow_dynamic',False):
            o = dict(o, glow_intensity=intensity(o,metrics))
        # Render invisible blink phases to a scratch surface: retain the bounds
        # for selection and suppress the whole layer, including track and halo.
        surface = Image.new('RGBA',im.size) if blink_off(o,metrics,elapsed) else im
        active = o.get('glow_enabled',False) and o.get('glow_intensity',80)>0
        target = Image.new('RGBA',im.size) if active else surface
        d=ImageDraw.Draw(target)
        x,y=o['x'],o['y']
        kind=o['type']
        if kind=='image':
            p=Image.open(io.BytesIO(base64.b64decode(o['data']))).convert('RGBA')
            p=ImageOps.fit(p,(o['width'],o['height']))
            p.putalpha(p.getchannel('A').point(lambda a:int(a*o.get('opacity',100)/100)))
            box=(x-p.width//2,y-p.height//2,x-p.width//2+p.width,y-p.height//2+p.height)
            target.alpha_composite(p,(box[0],box[1]))
        elif kind=='arc':
            r=o.get('size',90)
            box=(x-r,y-r,x+r,y+r)
            if o.get('gauge_enabled',False):
                draw_gauge(ImageDraw.Draw(surface),d,o,box,metrics)
            else:
                d.arc(box,o.get('start',0),o.get('end',359),fill=o['color'],width=o.get('width',3))
        elif kind=='bar':
            w=o.get('width',100); h=o.get('height',8)
            box=shape_bbox_center(x,y,w,h)
            if o.get('gauge_enabled',False):
                draw_gauge(ImageDraw.Draw(surface),d,o,box,metrics)
            else:
                d.rounded_rectangle(box,radius=max(1,h//2),fill=o.get('track','#444444'))
                d.rounded_rectangle((box[0],box[1],box[0]+int(w*o.get('value',50)/100),box[3]),radius=max(1,h//2),fill=o['color'])
        elif kind=='rect':
            w=o.get('width',100); h=o.get('height',60)
            box=shape_bbox_center(x,y,w,h)
            fill=o.get('fill','#00000000')
            fill=None if fill in ('',None,'transparent','#00000000') else fill
            d.rectangle(box,fill=fill,outline=o.get('outline',o.get('color','#ffffff')),width=o.get('stroke',2))
        elif kind=='ellipse':
            w=o.get('width',100); h=o.get('height',60)
            box=shape_bbox_center(x,y,w,h)
            fill=o.get('fill','#00000000')
            fill=None if fill in ('',None,'transparent','#00000000') else fill
            d.ellipse(box,fill=fill,outline=o.get('outline',o.get('color','#ffffff')),width=o.get('stroke',2))
        elif kind=='triangle':
            box=shape_bbox_center(x,y,o.get('width',100),o.get('height',60))
            a,b,c,e=box
            pts=[((a+c)//2,b),(c,e),(a,e)]
            fill=o.get('fill','#00000000')
            d.polygon(pts,fill=None if fill in ('',None,'transparent','#00000000') else fill)
            d.line(pts+[pts[0]],fill=o.get('outline','#25d6af'),width=o.get('stroke',2),joint='curve')
        elif kind=='line':
            box=line_bbox(o)
            d.line((o['x'],o['y'],o.get('x2',180),o.get('y2',180)),fill=o.get('color','#ffffff'),width=o.get('width',3))
        else:
            s=format_metric(metrics.get(o.get('metric'),'—'),o) if kind=='metric' else o.get('text','')
            f=font(o, embedded)
            box=d.textbbox((x,y),s,font=f,anchor='mm')
            d.text((x,y),s,font=f,fill=o['color'],anchor='mm')
        if active:
            apply_glow(surface,target,o)
        bounds.append(box)
    mask=Image.new('L',(240,240))
    ImageDraw.Draw(mask).ellipse((0,0,239,239),fill=255)
    im.putalpha(mask)
    return im,bounds


def atomic_save(path,data):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        from datetime import datetime
        import shutil
        shutil.copy2(path,path.with_name(path.name+'.'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.bak'))
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=f.name
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
