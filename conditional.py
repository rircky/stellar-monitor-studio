"""Pure conditional color evaluation; never modifies saved objects or readings."""
import math,re
from PIL import ImageColor
DEFAULTS={'conditional_enabled':False,'conditional_metric':'CPU temperatura','conditional_mode':'Degradê','conditional_target':'Cor e brilho','conditional_low':'35','conditional_mid':'45','conditional_high':'55','conditional_color_low':'#22c55e','conditional_color_mid':'#facc15','conditional_color_high':'#ef4444'}

def numeric(value):
    value=getattr(value,'value',value)
    if isinstance(value,str):
        match=re.fullmatch(r'([+-]?\d+(?:\.\d+)?)(?:\s+[^\d]+|[°%][^\d]*)?',value.strip())
        if not match:return None
        value=match.group(1)
    try:
        n=float(value)
        return n if math.isfinite(n) else None
    except (ValueError,TypeError,OverflowError):return None

def conditional_color(obj,metrics):
    cfg=DEFAULTS|obj
    if not cfg['conditional_enabled']:return None
    n=numeric(metrics.get(cfg['conditional_metric']))
    try:
        a,b,c=(float(cfg['conditional_'+k]) for k in ('low','mid','high'))
        if n is None or not all(map(math.isfinite,(a,b,c))) or not a<b<c:return None
        colors=[ImageColor.getrgb(cfg['conditional_color_'+k])[:3] for k in ('low','mid','high')]
        if cfg['conditional_mode']=='Faixas': rgb=colors[0 if n<b else 1 if n<c else 2]
        elif n<=a:rgb=colors[0]
        elif n>=c:rgb=colors[2]
        else:
            i=0 if n<b else 1; t=(n-(a,b)[i])/((b,c)[i]-(a,b)[i]); rgb=tuple(round(x+(y-x)*t) for x,y in zip(colors[i],colors[i+1]))
        return '#%02x%02x%02x'%rgb
    except (ValueError,TypeError,OverflowError):return None

def styled(obj,metrics):
    color=conditional_color(obj,metrics)
    if color is None:return obj
    result=dict(obj); target=obj.get('conditional_target',DEFAULTS['conditional_target'])
    if target in ('Cor','Cor e brilho') and obj['type']!='image':
        result['outline' if obj['type'] in ('rect','ellipse','triangle') else 'color']=color
    if target in ('Preenchimento',) and obj['type'] in ('rect','ellipse','triangle'):result['fill']=color
    if target in ('Brilho','Cor e brilho'):result['glow_color']=color
    return result
