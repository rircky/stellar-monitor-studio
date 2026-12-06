"""Dynamic glow and blinking; evaluation never mutates the saved theme."""
import math
from conditional import numeric

DEFAULTS = {
    'glow_dynamic':False, 'glow_metric':'CPU temperatura',
    'glow_min':'35', 'glow_max':'55', 'glow_at_min':20, 'glow_at_max':100,
    'blink_enabled':False, 'blink_metric':'CPU temperatura',
    'blink_condition':'Maior ou igual', 'blink_threshold':'55', 'blink_hz':'1',
}
CONDITIONS=['Maior ou igual','Menor ou igual','Maior que','Menor que']


def intensity(obj, metrics):
    cfg=DEFAULTS|obj
    fallback=obj.get('glow_intensity',80)
    if not cfg['glow_dynamic']: return fallback
    v=numeric(metrics.get(cfg['glow_metric']))
    a,b,lo,hi=(numeric(cfg[k]) for k in ('glow_min','glow_max','glow_at_min','glow_at_max'))
    if None in (v,a,b,lo,hi) or b<=a or not math.isfinite(b-a):return fallback
    f=max(0,min(1,(v-a)/(b-a)))
    return round(max(0,min(100,lo+(hi-lo)*f)))


def blink_rate(obj, metrics):
    cfg=DEFAULTS|obj
    if not cfg['blink_enabled']:return None
    v=numeric(metrics.get(cfg['blink_metric']))
    limit=numeric(cfg['blink_threshold']); hz=numeric(cfg['blink_hz'])
    if v is None or limit is None or hz is None or not .2<=hz<=2:return None
    hit={'Maior ou igual':v>=limit,'Menor ou igual':v<=limit,'Maior que':v>limit,'Menor que':v<limit}
    return hz if hit.get(cfg['blink_condition'],False) else None


def blink_off(obj,metrics,elapsed):
    # Without a clock (PNG export, validation), render the visible phase.
    if elapsed is None:return False
    hz=blink_rate(obj,metrics)
    return hz is not None and (elapsed*hz)%1>=.5
